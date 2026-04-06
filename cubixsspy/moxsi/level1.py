import yaml
from yaml.loader import FullLoader #there might be a better option, this just copies from punchpipe
import astropy.wcs
from astropy.io import fits
from ndcube import NDCube


def process_level0(input_data: list[str] | list[NDCube],
                   ) -> list[NDCube]:
    """Process MOXSI level 0 into level 1 data."""
    output_data = []
    for _i, this_data in enumerate(input_data):
        #TODO: capture a FileNotFoundError
        data = _load_image(this_data) if isinstance(this_data, str) else this_data

        data = _coalign(data)
        cutouts = _crop(data)
        sps_data = _stack(data)
        data = _update_wcs(cutouts, sps_data)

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

def _coalign(cube: NDCube) -> NDCube:
    """
    """
    return cube

def _crop(cube: NDCube) -> dict:
    """
    Crop MOXSI L0 into individual sectors
    """
    #start by reading in the config file
    path = "cubixsspy/moxsi/data/moxsi_config.yaml"
    with open(path) as f:
        config = yaml.load(f, Loader=FullLoader)
    
    cutouts = {}
    for subimage in ('thin','med','thick','al','pinhole','slot'):
        these_coords = config.get(f"{subimage}_coords")
        cutouts[subimage] = cube[int(these_coords['lly']):int(these_coords['ury']),int(these_coords['llx']):int(these_coords['urx'])]

    return cutouts
#    return cube

def _stack(cube: NDCube) -> None:
    return None

def _update_wcs(cutouts: dict, sps_data: None) -> dict:
    """
    """
    return cutouts
