"""Utilities for data handling."""
import csv
from enum import StrEnum, auto
from pathlib import Path

from astropy.io import fits
from astropy.wcs import WCS


class Instrument(StrEnum):
    """Enumerated class for CubIXSS instruments."""

    MOXSI = auto()
    SASS = auto()
    SPS = auto()

def _get_header_csv_path(instrument: Instrument, level: int) -> Path:
    directory = Path(__file__).parent.resolve()
    this_path = directory / "headers" / f"{instrument.lower()}_L{level}.csv"

    if not this_path.exists():
        raise RuntimeError(f"Header {this_path} does not exist")

    return this_path

def _append_wcs(hdr: fits.Header, wcs: WCS) -> None:
    hdr.append(
        ("COMMENT", "----- World Coordinate System ".ljust(72, "-")),
        end=True,
    )
    wcs_header = wcs.to_header()
    for card in wcs_header.cards:
        hdr.append(card, end=True)

def construct_header(instrument: Instrument,
                     level: int,
                     wcs: WCS,
                     wcs_position: str = "start") -> fits.Header:
    """Construct the header for a specific product.

    Parameters
    ----------
    instrument : Instrument
        which instrument this product corresponds to
    level : int
        level of the product
    wcs : WCS
        world coordinate system information to put in header
    wcs_position : str
        "start" or "end" corresponding to where the WCS information should be inserted

    Returns
    -------
    fits.Header
        a constructed header for this product
    """
    if wcs_position not in ["start", "end"]:
        raise ValueError("wcs_position must be 'start' or 'end'")

    hdr = fits.Header()

    if wcs_position == "start":
        _append_wcs(hdr, wcs)

    with Path.open(_get_header_csv_path(instrument, level)) as file:
        csv_reader = csv.reader(file)
        next(csv_reader) # skip the first row since it's a header
        for key, value, comment in csv_reader:
            if key == "COMMENT":
                hdr.append(
                    (key, ("----- " + value + " ").ljust(72, "-")),
                    end=True,
                )
            else:
                hdr.append( (key, value, comment), end=True)

    if wcs_position == "end":
        _append_wcs(hdr, wcs)

    return hdr
