"""Utilities for data handling."""
import csv
from enum import StrEnum, auto
from pathlib import Path
from typing import Any

from astropy.io import fits
from astropy.wcs import WCS


class Instrument(StrEnum):
    MOXSI = auto()
    SASS = auto()
    SPS = auto()

def _get_header_csv_path(instrument: Instrument, level: int) -> Path:
    directory = Path(__file__).parent.resolve()
    this_path = directory / "headers" / f"{instrument.lower()}_L{level}.csv"

    if not this_path.exists():
        raise RuntimeError(f"Header {this_path} does not exist")

    return this_path

def _append_wcs(hdr, wcs):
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
                     values: dict[str, Any] | None = None,
                     wcs_position: str = "start") -> fits.Header:
    if wcs_position not in ["start", "end"]:
        raise ValueError("wcs_position must be 'start' or 'end'")

    hdr = fits.Header()

    if wcs_position == "start":
        _append_wcs(hdr, wcs)

    with open(_get_header_csv_path(instrument, level)) as file:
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
