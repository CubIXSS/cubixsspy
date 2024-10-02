"""Utilities for data handling."""
from ndcube import NDCube
from astropy.io import fits

def write_fits(cube: NDCube, filename: str, overwrite: bool = True) -> None:
    hdu_data = fits.CompImageHDU(data=cube.data,
                                 header=cube.meta,
                                 name="Primary data array")

    hdul = cube.wcs.to_fits()
    hdul[0] = fits.PrimaryHDU()
    hdul.insert(1, hdu_data)
    hdul.writeto(filename, overwrite=overwrite, checksum=True)
    hdul.close()

def load_ndcube_from_fits(path: str, key: str = " ") -> NDCube:
    """Load an NDCube from a FITS file."""
    with fits.open(path) as hdul:
        primary_hdu = hdul[1]
        data = primary_hdu.data
        header = primary_hdu.header
        wcs = WCS(header, hdul, key=key)
       
    return NDCube(
        data.newbyteorder().byteswap(inplace=False).astype(float),
        wcs=wcs,
        meta=header,
    )
