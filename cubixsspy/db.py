"""Handles database interactions."""
from datetime import datetime

from prefect_sqlalchemy import SqlAlchemyConnector
from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Session
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    """Declarative base class."""


def get_database_session() -> Session:
    """Create a session to connect to the MariaDB database."""
    credentials = SqlAlchemyConnector.load("cubixsspy-mariadb-creds")
    engine = credentials.get_engine()
    return Session(engine)


class File(Base):
    """File database entry."""

    __tablename__ = "files"

    file_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    file_type: Mapped[str] = mapped_column(String(2), nullable=False)
    file_version: Mapped[str] = mapped_column(String(16), nullable=False)
    software_version: Mapped[str] = mapped_column(String(16), nullable=False)

    date_created: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    date_obs: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    date_beg: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    date_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    processing_flow: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )


class FileRelationship(Base):
    """File relationship entry."""

    __tablename__ = "relationships"

    relationship_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent: Mapped[int] = mapped_column(Integer, nullable=False)
    child: Mapped[int] = mapped_column(Integer, nullable=False)


class Flow(Base):
    """Flow database entry."""

    __tablename__ = "flows"

    flow_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    flow_level: Mapped[int] = mapped_column(Integer, nullable=False)
    flow_type: Mapped[str] = mapped_column(String(64), nullable=False)
    flow_run_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    flow_run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    creation_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    start_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    call_data: Mapped[str | None] = mapped_column(Text, nullable=True)

class TLMFile(Base):
    """Telemetry file database entry."""

    __tablename__ = "tlm_files"

    file_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_name: Mapped[str] = mapped_column(String(128), nullable=False)
    file_type: Mapped[str] = mapped_column(String(8), nullable=False)
    file_version: Mapped[int] = mapped_column(Integer, nullable=False)
    instrument: Mapped[str] = mapped_column(String(8), nullable=False)
# until we know we'll need it    time_downlinked: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    is_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_attempt: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error_msg: Mapped[str | None] = mapped_column(String, nullable=True)
