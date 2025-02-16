import os

import xarray as xr
from astropy.io import fits
from tqdm import tqdm
from dateutil.parser import parse as parse_datetime_str

def create_metadata():
    pass

if __name__ == "__main__":
    N = 10
    source_path = "/home/marcus/data/swri/minxss/minxss1_solarSXR_level0D_2016-05-16-mission_v4.0.0.ncdf"
    out_path = "/home/marcus/data/swri/minxss/fits/"
    os.makedirs(out_path, exist_ok=True)

    dataset = xr.open_dataset(source_path)

    # Accessing variables
    print("Variables in the file:", list(dataset.data_vars))

    num_records = dataset['X123_SPECTRUM'].values.shape[0]

    for i in tqdm(range(min(num_records, N))):
        dt = parse_datetime_str(dataset['TIME.ISO'][i].values.item())
        out_filename = f"MINXSS1_L0d_{dt.strftime('%Y%m%dT%H%M%S')}_v1.fits"
        this_out_dir= os.path.join(out_path, f"{dt.year:04d}/{dt.month:02d}/{dt.day:02d}")
        os.makedirs(this_out_dir, exist_ok=True)

        hdul = fits.HDUList([fits.PrimaryHDU(data=dataset['X123_SPECTRUM'][i].values)])
        hdul.writeto(os.path.join(this_out_dir, out_filename), overwrite=True, checksum=True)
        hdul.close()

    dataset.close()
