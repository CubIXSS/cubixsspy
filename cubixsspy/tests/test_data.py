from astropy.io import fits
from astropy.wcs import WCS

from cubixsspy.data import load_template_header, add_wcs_to_header


def test_adding_wcs_to_header():
    example_wcs = WCS(naxis=2)
    example_wcs.wcs.cdelt = (0.1, 0.2)

    original_header = load_template_header("S1S1")

    new_header = add_wcs_to_header(original_header.copy(), example_wcs)

    assert "CDELT1" in new_header
    assert new_header["CDELT1"] == 0.1
    assert "CDELT2" in new_header
    assert new_header["CDELT2"] == 0.2
    assert "World Coordinate System" in new_header["COMMENT"][1]


