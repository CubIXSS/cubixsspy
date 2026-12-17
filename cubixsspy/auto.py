"""Processing database tracking files through the SwSCOR pipeline levels."""
import argparse
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from astropy.io import fits
from prefect import flow
from prefect.deployments import run_deployment
from sqlalchemy import create_engine, or_, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from cubixsspy.db import File, FileRelationship
from cubixsspy.level0.flow import level0_flow
from cubixsspy.logging import get_logger

DEFAULT_DB_URL = "sqlite:///cubixss_processing.db"
DB_URL_ENV_VAR = "CUBIXSS_PROCESSING_DB"
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_STALE_AFTER = timedelta(hours=1)
DEFAULT_INTERVAL_SECONDS = 600  # every 10 minutes

STATE_READY = "ready"
STATE_RUNNING = "running"
STATE_DONE = "done"
STATE_FAILED = "failed"

LEVEL1_DEPLOYMENT = "cubixss-level1/cubixss-level1-scheduled"

Base = declarative_base()

_engines: dict[str, Engine] = {}

def get_db_url() -> str:
    """Return the database URL, configurable via the CUBIXSS_PROCESSING_DB environment variable."""
    return os.environ.get(DB_URL_ENV_VAR, DEFAULT_DB_URL)


def get_engine(url: str | None = None) -> Engine:
    """Return a cached engine for the given (or configured) URL, creating tables if needed."""
    url = url or get_db_url()
    if url not in _engines:
        engine = create_engine(url)
        Base.metadata.create_all(engine)
        _engines[url] = engine
    return _engines[url]


def get_session(url: str | None = None) -> Session:
    """Open a new session on the processing database."""
    return sessionmaker(bind=get_engine(url))()

def register_file(session: Session,  # noqa: PLR0913
                  level: int,
                  product_code: str,
                  path: str | Path,
                  date_obs: datetime,
                  state: str = STATE_READY,
                  parent_ids: list[int] | None = None) -> File:
    """Register a file in the database; if the path already exists the existing row is returned."""
    path = str(Path(path).resolve())
    existing = session.scalars(select(File).where(File.path == path)).first()
    if existing is not None:
        return existing
    entry = File(level=level, path=path, date_obs=date_obs, state=state,
                           file_type=product_code, num_attempts=0, date_created=datetime.now(tz=UTC))
    session.add(entry)
    session.commit()

    if parent_ids is not None:
        all_relationships = []
        for parent_id in parent_ids:
            all_relationships.append(FileRelationship(parent=parent_id, child=entry.file_id))  # noqa: PERF401
        session.add_all(all_relationships)
        session.commit()

    return entry


def trigger_downstream(deployment_name: str, file_ids: list[int]) -> str | None:
    """
    Start a run of a downstream deployment for specific files without waiting for it.

    The downstream run uses its deployment's default parameters plus `file_ids`, so only these files are
    processed. If the deployment can't be triggered (e.g. it isn't being served), a warning is logged and
    the files stay ready for the downstream deployment's scheduled run to pick up.

    Parameters
    ----------
    deployment_name : str
        "<flow name>/<deployment name>" of the downstream deployment
    file_ids : list[int]
        processing database ids of the files the downstream run should process

    Returns
    -------
    str | None
        id of the triggered flow run, or None if nothing was triggered

    """
    logger = get_logger()
    if not file_ids:
        return None
    try:
        flow_run = run_deployment(deployment_name, parameters={"file_ids": file_ids}, timeout=0)
    except Exception as error:  # noqa: BLE001
        logger.warning(f"Could not trigger {deployment_name}, files will be picked up on its schedule: {error}")
        return None
    logger.info(f"Triggered {deployment_name} run {flow_run.id} for {len(file_ids)} file(s)")
    return str(flow_run.id)

def fail_stale_files(session: Session, level: str, stale_after: timedelta = DEFAULT_STALE_AFTER) -> list[int]:
    """
    Mark files that have been running for longer than `stale_after` as failed.

    A file is left running if the process working on it dies without a chance to record the outcome
    (for example, it is killed or the machine loses power). Such files are presumed crashed once their
    last attempt is older than `stale_after`, and become retryable like any other failure.

    Returns
    -------
    list[int]
        ids of the files marked failed

    """
    cutoff = datetime.now(tz=UTC) - stale_after
    stale = list(session.scalars(select(File)
                                 .where(File.level == level)
                                 .where(File.state == STATE_RUNNING)
                                 .where(File.last_attempt < cutoff)
                                 .with_for_update(skip_locked=True)))
    for entry in stale:
        entry.state = STATE_FAILED
        entry.error = (f"Presumed crashed: still running {stale_after} after its last attempt started at "
                       f"{entry.last_attempt.isoformat()}")
    session.commit()
    return [entry.file_id for entry in stale]


def fail_running_files(session: Session, file_ids: list[int], error: str) -> list[int]:
    """
    Mark the given files as failed if they are still running, leaving files in any other state unchanged.

    Returns
    -------
    list[int]
        ids of the files marked failed

    """
    if not file_ids:
        return []
    running = list(session.scalars(select(File)
                                   .where(File.file_id.in_(file_ids))
                                   .where(File.state == STATE_RUNNING)))
    for entry in running:
        entry.state = STATE_FAILED
        entry.error = error
    session.commit()
    return [entry.file_id for entry in running]


def claim_ready_files(session: Session,  # noqa: PLR0913
                      level: str,
                      limit: int | None,
                      max_attempts: int = DEFAULT_MAX_ATTEMPTS,
                      file_ids: list[int] | None = None,
                      stale_after: timedelta | None = DEFAULT_STALE_AFTER) -> list[File]:
    """
    Claim files ready for processing, marking them as running.

    Ready files and failed files with fewer than `max_attempts` attempts are claimable,
    oldest observation first. If `file_ids` is given, only those files are considered; any that
    are already running, done, or out of attempts are skipped. A `limit` of None claims all matches.

    Before claiming, files at this level that have been running for longer than `stale_after` are
    marked failed (see `fail_stale_files`), so work abandoned by a crashed process is retried.
    Pass None to skip this check.
    """
    if stale_after is not None:
        fail_stale_files(session, level, stale_after)
    query = (select(File)
             .where(File.level == level)
             .where(or_(File.state == STATE_READY,
                        (File.state == STATE_FAILED) & (File.num_attempts < max_attempts)))
             .order_by(File.date_obs, File.file_id))
    if file_ids is not None:
        query = query.where(File.file_id.in_(file_ids))
    if limit is not None:
        query = query.limit(limit)
    query = query.with_for_update(skip_locked=True)
    claimed = list(session.scalars(query))
    now = datetime.now(tz=UTC)
    for entry in claimed:
        entry.state = STATE_RUNNING
        entry.num_attempts += 1
        entry.last_attempt = now
    session.commit()
    return claimed


def mark_done(session: Session, file_id: int) -> None:
    """Mark a file as successfully processed."""
    entry = session.get(File, file_id)
    entry.state = STATE_DONE
    entry.error = None
    session.commit()


def mark_failed(session: Session, file_id: int, error: str) -> None:
    """Mark a file as failed with the given error message."""
    entry = session.get(File, file_id)
    entry.state = STATE_FAILED
    entry.error = error
    session.commit()

def _read_date_obs(path: Path) -> datetime | None:
    """Read DATE-OBS from a FITS file, returning None if it is missing or unparsable."""
    try:
        with fits.open(path) as hdul:
            for hdu in hdul:
                if "DATE-OBS" in hdu.header:
                    return datetime.fromisoformat(str(hdu.header["DATE-OBS"]))
    except (ValueError, OSError):
        return None
    return None


def register_level0_files(paths: list[Path]) -> list[int]:
    """Record newly written level 0 files as ready for level 1a processing, returning their database ids."""
    with get_session() as session:
        return [register_file(session, level="0", path=path, date_obs=_read_date_obs(path)).file_id
                for path in paths]


@flow(name="cubixss-level0", log_prints=True)
def level0_prefect_flow(telemetry_path: Path,
                        output_directory: Path,
                        num_workers: int = 1,
                        create_only_if_new_telemetry: bool = True,
                        trigger_level1: bool = True) -> list[Path]:
    """
    Run the level 0 flow as a Prefect flow.

    Parameters
    ----------
    telemetry_path : Path
        path to the directory containing telemetry files

    output_directory : Path
        directory to write the Level 0 FITS files into

    num_workers : int
        number of processes to spawn

    create_only_if_new_telemetry : bool
        if True, will only run if new telemetry paths are detected

    trigger_level1 : bool
        if True, start a level 1a run for the newly written images when this flow finishes

    Returns
    -------
    list[Path]
        list of image paths written out

    """
    logger = get_logger()
    written = level0_flow(Path(telemetry_path),
                          Path(output_directory),
                          num_workers=num_workers,
                          create_only_if_new_telemetry=create_only_if_new_telemetry,
                          logger=logger)
    file_ids = register_level0_files(written)
    logger.info(f"Level 0 wrote {len(written)} image(s) and registered them for level 1a")
    if trigger_level1:
        trigger_downstream(LEVEL1_DEPLOYMENT, file_ids)
    return written


def serve_level0(telemetry_path: Path,
                 output_directory: Path,
                 interval: int = DEFAULT_INTERVAL_SECONDS,
                 num_workers: int = 1) -> None:
    """
    Serve the level 0 flow on a fixed interval schedule.

    Parameters
    ----------
    telemetry_path : Path
        path to the directory containing telemetry files

    output_directory : Path
        directory to write the Level 0 FITS files into

    interval : int
        seconds between scheduled runs

    num_workers : int
        number of processes to spawn

    """
    level0_prefect_flow.serve(
        name="cubixss-level0-scheduled",
        interval=interval,
        parameters={"telemetry_path": str(telemetry_path),
                    "output_directory": str(output_directory),
                    "num_workers": num_workers},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Serve the     CubIXSS level 0 flow on a schedule.")
    parser.add_argument("telemetry_path", type=Path, help="directory containing telemetry files")
    parser.add_argument("--output-directory", type=Path, default=Path.cwd(),
                        help="directory to write Level 0 FITS files into (default: current directory)")
    parser.add_argument("--interval", type=int, default=DEFAULT_INTERVAL_SECONDS,
                        help="seconds between scheduled runs")
    parser.add_argument("--num-workers", type=int, default=1, help="number of processes to spawn")
    args = parser.parse_args()
    serve_level0(args.telemetry_path, args.output_directory, interval=args.interval, num_workers=args.num_workers)
