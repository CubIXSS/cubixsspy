import numpy as np
import pytest
from astropy.wcs import WCS
from ndcube import NDCube

from cubixsspy.data import add_wcs_to_header, determine_level, load_template_header, write_ndcube_to_fits

#this test essentially looks for typos in the various header_spec.yaml files
sass_prodcodes = ["S0S1","S0S2","S0S3","S0C1","S1S1","S1S2","S1S3","S1C1","S2HD"]
#TODO @d-lamb: uncomment these lines once the moxsi and sps branches are merged in # noqa: TD003,FIX002
"""moxsi_prodcodes = ["M0IM","M0FF","M5IF","M1F1","M1F2","M1F3","M1F4","M1D1","M1D2", \
                   "M2F1","M2F2","M2F3","M2F4","M2D1","M2D2","M3I1","M3I2"] """
"""sps_prodcodes = ["P0D1","P0D2"] """
params = [(p, "SASS") for p in sass_prodcodes]
"""       + [(p, "MOXSI") for p in moxsi_prodcodes]
       + [(p, "SPS") for p in sps_prodcodes] """
@pytest.mark.parametrize(("product_code","instrument"), params)
def test_load_template_header(product_code, instrument):
    header = load_template_header(product_code)
    assert header["PRODCODE"] == product_code
    assert header["INSTRMNT"] == instrument

def test_load_template_header_failures():
    with pytest.raises(RuntimeError, match="Product code \\'ABCD\\' does not correspond to a known instrument type\\."):
        load_template_header("ABCD")

    with pytest.raises(RuntimeError, match="Product code S1XX not found in instrument specification\\."):
        load_template_header("S1XX")

@pytest.mark.parametrize(("product_code","level"), [("S1S1","1"),("M0IM","0"),("P0D1","0")])
def test_determine_level(product_code,level):
    assert determine_level(product_code) == level

def test_adding_wcs_to_header():
    (cdelt1,cdelt2)=(0.1,0.2)
    example_wcs = WCS(naxis=2)
    example_wcs.wcs.cdelt = (cdelt1, cdelt2)

    sass_header = load_template_header("S1S1")

    new_header = add_wcs_to_header(sass_header.copy(), example_wcs)

    assert "CDELT1" in new_header
    assert new_header["CDELT1"] == cdelt1
    assert "CDELT2" in new_header
    assert new_header["CDELT2"] == cdelt2
    assert "World Coordinate System" in new_header["COMMENT"][1]

    with pytest.raises(RuntimeError, match=r".*Cannot add WCS because the requested section.*"):
        add_wcs_to_header(sass_header.copy(), example_wcs, "WORLD COORDINATE SYSTEM") #should not be all caps

def test_write_data(tmp_path):
    example_wcs = WCS(naxis=2)
    example_wcs.wcs.cdelt = (0.1, 0.2)

    sass_header = load_template_header("S1S1")
    new_header = add_wcs_to_header(sass_header.copy(), example_wcs)

    cube = NDCube(np.zeros(1024),wcs=example_wcs,meta=new_header)
    with pytest.raises(ValueError, match=r"Filename must have a valid file extension.*"):
        write_ndcube_to_fits(cube, str(tmp_path / "test_data.stif"))

    outfile = tmp_path / "test_data.fits"
    write_ndcube_to_fits(cube, str(outfile))
    assert outfile.exists()
    outfile.unlink()
