import astropy.wcs
from astropy.io import fits
from ndcube import NDCube


def process_level0(input_data: list[str] | list[NDCube],
                   ) -> list[NDCube]:
    """Process SASS level 0 into level 1 data."""
    output_data = []
    for _i, this_data in enumerate(input_data):
        #TODO: capture a FileNotFoundError
        data = _load_image(this_data) if isinstance(this_data, str) else this_data

        data = _apply_gain(data)
        data = _apply_livetime(data)
        sps_data = _get_sps_data(data)
        data = _apply_fov(data, sps_data)

        output_data.append(data)
        #maybe set this up so that it could just write the file(s) out
        #also need to put the WCS into the correct spot in the header
    return output_data

def _load_image(input_filename: str) -> NDCube:
    with fits.open(input_filename) as hdul:
        data = hdul[0].data
        header = hdul[0].header
        wcs = astropy.wcs.WCS(header)

    return NDCube(
        data,
        meta = header,
        wcs = wcs,
        )

def _apply_gain(cube: NDCube) -> NDCube:
    """
    1024 channels are indexed by channel.
    Gain calibration converts from channel number to energy.
    In theory it’s a static measurement done pre-launch.
    But could be updated due to gain drift (temperature or on-orbit degradation) so leave it open to that possibility. 
    
    Apply the gain to a SASS Level 0 spectum.
    This just sets up a spectral WCS.
    S1
        NAXIS1 = 1024
        CDELT 0.02 keV
        Range 0.5 -- 20 keV
    S2
        NAXIS1 = 1024
        CDELT 0.02 keV
        Range 0.5 -- 20 keV
    S3
        NAXIS1 = 1024
        CDELT 0.02 keV
        Range 0.5 -- 20 keV
    C1
        NAXIS1 = 512
        CDELT 0.1 keV
        Range 5 -- 50 keV
    """
    w_ener = astropy.wcs.WCS(naxis=1)#, preserve_units=True) #needs Astropy >= 8.0.0
    w_ener.wcs.ctype = ["ENER"]
    w_ener.wcs.cunit = ["keV"]
    w_ener.wcs.crpix = [1]
    w_ener.array_shape = cube.data.shape
    if cube.meta["PRODCODE"][2:4] in ("S1", "S2", "S3"):
        w_ener.wcs.crval = [0.5]
        w_ener.wcs.cdelt = [0.02]

    elif cube.meta["PRODCODE"][2:4] == "C1":
        w_ener.wcs.crval = [5]
        w_ener.wcs.cdelt = [0.1]

    else:
        w_ener.wcs.crval = ["NaN"]
        w_ener.wcs.cdelt = ["NaN"]

    old_wcs_fields = ["MJDREF","LATPOLE","CRVAL1","CDELT1","CRPIX1"] #WCSAXES?
    [cube.meta.pop(_) for _ in old_wcs_fields]

    return NDCube(
        cube.data,
        wcs = w_ener,
        meta = cube.meta
    )

def _apply_livetime(cube: NDCube) -> NDCube:
    """
    Example: 1 second since last spectrum commanded (real time).
    But in reality the Linux kernel handles this.
    Accumulation time is slightly less e.g. 950 ms.
    So divide by live time and report counts/sec.
    But it's more complicated because we don't trust onboard live time counter.
    Either 1) use lab data to determine deadtime curve or 2) use equation from tech note.
    Result is count rate. 
    """
    accumulation_time = cube.meta['X123TACC']
    live_time = cube.meta['X123TALV']
    if live_time != '':
        cube.data[...] = cube.data / live_time
    return cube

def _get_sps_data(cube: NDCube) -> None:
    return None

def _apply_fov(cube: NDCube, sps_data: None) -> NDCube:
    """
    Tube has two apertures but there’s a vignetting function (Sun isn’t point source hooray).
    For flares the vignetting function doesn’t matter but glint or other effects need correction.
    Make a vignetting/detector QE/glint kind of map to apply. Historically at the level of a percent or two.
    May find it’s difficult to measure properly.
    Could be omitted or use a unity correction factor.
    Take coordinates of Sun and 2D multiplicative factor map and then multiply by it.
    """
    return cube
