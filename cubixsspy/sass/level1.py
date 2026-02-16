from ndcube import NDCube
from astropy.io import fits
from astropy.wcs import WCS

def process_level0(input_data: list[str] | list[NDCube],
                   ) -> list[NDCube]:
    """Main processing for level1."""
    output_data = []
    for i, this_data in enumerate(input_data):
        data = load_image(this_data) if isinstance(this_data, str) else this_data

        data = apply_gain(data)
        data = apply_livetime(data)
        sps_data = get_sps_data(data)
        data = apply_fov(data, sps_data)

        output_data.append(data)
    return output_data

def load_image(input_filename: str) -> NDCube:
    with fits.open(input_filename) as hdul:
        data = hdul[0].data
        header = hdul[0].header
        wcs = WCS(header)
        n = NDCube(
            data,
            meta = header,
            wcs = wcs,
        )

    return n

def apply_gain(data: NDCube) -> NDCube:
    return data

def apply_livetime(data: NDCube) -> NDCube:
    return data

def get_sps_data(data: NDCube) -> None:
    return None

def apply_fov(data: NDCube, sps_data: None) -> NDCube:
    return data