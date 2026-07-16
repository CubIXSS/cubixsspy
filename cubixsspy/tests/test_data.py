import pytest
from pathlib import Path
import numpy as np
from astropy.wcs import WCS
from ndcube import NDCube
from cubixsspy.data import add_wcs_to_header, load_template_header, determine_level, write_ndcube_to_fits


def test_adding_wcs_to_header():
    example_wcs = WCS(naxis=2)
    example_wcs.wcs.cdelt = (0.1, 0.2)

    sass_header = load_template_header("S1S1")

    new_header = add_wcs_to_header(sass_header.copy(), example_wcs)

    assert new_header["PRODCODE"] == "S1S1"
    assert determine_level(new_header["PRODCODE"]) == "1"
    assert "CDELT1" in new_header
    assert new_header["CDELT1"] == 0.1
    assert "CDELT2" in new_header
    assert new_header["CDELT2"] == 0.2
    assert "World Coordinate System" in new_header["COMMENT"][1]
    assert sass_header["INSTRMNT"]=="SASS"

    cube = NDCube(np.zeros(1024),wcs=example_wcs,meta=new_header)
    write_ndcube_to_fits(cube,"test_data.fits")
    Path("test_data.fits").unlink()

    with pytest.raises(ValueError):
        write_ndcube_to_fits(cube,"test_data.stif")

    with pytest.raises(RuntimeError):
        add_wcs_to_header(sass_header.copy(), example_wcs, "WORLD COORDINATE SYSTEM") #should not be all caps

    with pytest.raises(RuntimeError):
        load_template_header("ABCD")

    with pytest.raises(RuntimeError):
        load_template_header("S1XX")

#    moxsi_header = load_template_header("M0IM") uncomment this once MOXSI branch is merged in
#    assert moxsi_header["INSTRMNT"] == "MOXSI"

#   sps_header = load_template_header("VQD1") uncomment this once SPS branch is merged in
#   assert sps_header["INSTRMNT"] == "SPS"
