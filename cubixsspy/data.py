"""Utilities for data handling."""
import typing as t
from enum import StrEnum, auto
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from astropy.io import fits
from astropy.wcs import WCS
from ndcube import NDCube


class Instrument(StrEnum):
    """Enumerated class for CubIXSS instruments."""

    MOXSI = auto()
    SASS = auto()
    SPS = auto()

_ROOT = Path(__file__).parent.resolve()

def determine_instrument(product_code: str) -> Instrument:
    """Determine the instrument from a product code.

    Parameters
    ----------
    product_code: str
        valid product code

    Returns
    -------
    Instrument
        the enumerated instrument associated with this product code
    """
    match product_code[0]:
        case "M":
            return Instrument.MOXSI
        case "S":
            return Instrument.SASS
        case "V":
            return Instrument.SPS
        case _:
            raise RuntimeError(f"Product code '{product_code}' does not correspond to a known instrument type.")

def determine_level(product_code: str) -> str:
    """Determine level of product from code.

    Parameters
    ----------
    product_code : str
        valid product code

    Returns
    -------
    str
        the level of the product
    """
    return "0" if product_code[0]=="V" else product_code[1]

def load_omniheader(path: str | Path | None = None) -> pd.DataFrame:
    """Load full metadata specifications."""
    if path is None:
        path = Path(_ROOT) / "omniheader.csv"
    return pd.read_csv(path, na_filter=False)

def load_instrument_spec(product_code: str) -> dict[str, t.Any]:
    """Load data product metadata specifications."""
    instrument = determine_instrument(product_code)
    path = Path(_ROOT) / instrument.lower() / "data" / "header_spec.yaml"
    with Path.open(path) as f:
        return yaml.safe_load(f)

def _determine_omits_and_overrides( # noqa: PLR0912, C901
    instrument_spec: dict,
    product_def: dict,
) -> tuple[list[str], dict[str, str]]:
    """Determine the specific product omits and overrides.

    Parameters
    ----------
    instrument_spec : dict
        the full instrument specification
    product_def : dict
        the detailed product definition

    Returns
    -------
    tuple[list[str], dict[str, str]]
        the first element is a list of keywords to omit,
        the second element is a mapping of keywords to new values to override
    """
    this_kinds = product_def["kinds"]
    omits, overrides = [], {}
    for section in instrument_spec["Base"]:
        if instrument_spec["Base"][section] is not None:
            if "omits" in instrument_spec["Base"][section]:
                omits += instrument_spec["Base"][section]["omits"]
            if "overrides" in instrument_spec["Base"][section]:
                for key, value in instrument_spec["Base"][section]["overrides"].items():
                    overrides[key] = value

    for kind in this_kinds:
        if kind not in instrument_spec["Kinds"]:
            msg = f"{kind} not found in level_spec."
            raise RuntimeError(msg)
        kind_spec = instrument_spec["Kinds"][kind]
        if kind_spec and "omits" in kind_spec:
            omits += instrument_spec["Kinds"][kind]["omits"]
        if kind_spec and "overrides" in kind_spec:
            for key, value in instrument_spec["Kinds"][kind]["overrides"].items():
                overrides[key] = value

    if "omits" in product_def:
        omits += product_def["omits"]

    if "overrides" in product_def:
        for key, value in product_def["overrides"].items():
            overrides[key] = value

    return omits, overrides

def _filter_product_from_instrument_spec(instrument_spec: dict, product_code: str) -> dict:
    """Get the specific product definition from the full instrument specification.

    Parameters
    ----------
    instrument_spec : dict
        full instrument specification
    product_code : str
        a valid product code

    Returns
    -------
    dict
        the product definition for this code
    """
    if product_code not in instrument_spec["Products"]:
        raise RuntimeError(f"Product code {product_code} not found in instrument specification.")
    return instrument_spec["Products"][product_code]

def load_template_header(
    product_code: str,
    omniheader_path: str | None = None,
) -> fits.Header:
    """Get a template header for a specific product code.

    Parameters
    ----------
    product_code : str
        valid product code
    omniheader_path : str | None
        the path to the omniheader, if None then defaults to standard location

    Returns
    -------
    Header
        a header to use for this product code
    """
    hdr = fits.Header()

    omniheader = load_omniheader(omniheader_path)
    instrument_spec = load_instrument_spec(product_code)

    product_def = _filter_product_from_instrument_spec(instrument_spec, product_code)
    omits, overrides = _determine_omits_and_overrides(instrument_spec, product_def)

    # figure out the sections
    section_titles = instrument_spec["Base"].keys()
    section_ids = [omniheader[omniheader["VALUE"] == title].iloc[0]["SECTION"] for title in section_titles]

    # parse each section
    for section_id, section_title in zip(section_ids, section_titles, strict=True):
        if section_title in instrument_spec["Base"] and section_title not in omits:
            hdr.append(
                ("COMMENT", ("----- " + section_title + " ").ljust(72, "-")),
                end=True,
            )
            for i in np.where(omniheader["SECTION"] == section_id)[0][1:]:
                e = omniheader.iloc[i]
                if e["KEYWORD"] in overrides:
                    hdr.append((e["KEYWORD"], overrides[e["KEYWORD"]], e["COMMENT"]), end=True)
                else:
                    hdr.append((e["KEYWORD"], e["VALUE"], e["COMMENT"]), end=True)
    return hdr

def add_wcs_to_header(header: fits.Header, wcs: WCS, section: str = "World Coordinate System") -> fits.Header:
    """Update the header with the world coordinate system.

    Parameters
    ----------
    header : Header
        a FITS header
    wcs : WCS
        a world coordinate system
    section : str
        section to play the world coordinate system info in

    Returns
    -------
    Header
        the update header
    """
    section_cards = header["COMMENT"]

    # find the section we want to add in
    index = None
    for i, this_card in enumerate(section_cards):
        if section in this_card:
            index = i
    if index is None:
        raise RuntimeError(f"Cannot add WCS because the requested section '{section}' does not exist.")

    # add the header in reverse so it shows up in the correct order
    wcs_header = wcs.to_header()
    for key in wcs_header[::-1]:
        header.insert(("COMMENT", index), (key, wcs_header[key]), after=True)
    return header

def write_ndcube_to_fits(cube: NDCube,
                         filename: str,
                         overwrite: bool = False) -> None:
    """Write an NDCube as a FITS file."""
    if not filename.endswith(".fits"):
        msg = (
            "Filename must have a valid file extension `.fits`"
            f"Found: {Path(filename).suffix[1]}"
        )
        raise ValueError(msg)
    hdul = fits.HDUList([fits.PrimaryHDU(data=cube.data, header=add_wcs_to_header(cube.meta, cube.wcs))])
    hdul.writeto(filename, overwrite=overwrite, checksum=True)
    hdul.close()
