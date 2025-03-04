import os

import xarray as xr
from astropy.io import fits
from tqdm import tqdm
from dateutil.parser import parse as parse_datetime_str

def create_metadata():
    pass

ncdf_to_fits = {
'FLIGHT_MODEL': ('TELESCOP', 'MinXSS Flight Model'),
'SPACECRAFT_MODE': None,
'ADCS_MODE': None,
'ECLIPSE': None,
'RADIO_TRANSMITTED': None,
'RADIO_RECEIVED': None,
'EPS_5V_CUR': None,
'EPS_5V_VOLT': None,
'SPS_XPS_PWR_3V': None,
'SPS_XPS_PWR_A5V': None,
'SPS_XPS_PWR_D5V': None,
'SWITCH_SPS': None,
'SWITCH_ADCS': None,
'SWITCH_BATTERY_HEATER': None,
'MEASURED_ATTITUDE_VALID': None,
    'XACT_WHEEL1_MEASURED_SPEED': ('XACTRRS1', '[rad/s] Speed of the reaction wheels'),
    'XACT_WHEEL2_MEASURED_SPEED': ('XACTRRS2', '[rad/s] Speed of the reaction wheels'),
    'XACT_WHEEL3_MEASURED_SPEED': ('XACTRRS2', '[rad/s] Speed of the reaction wheels'),
    'ATTITUDE_QUATERNION1': ('ATTQUAT1', 'Attitude Quaternion 1'),
    'ATTITUDE_QUATERNION2': ('ATTQUAT2', 'Attitude Quaternion 2'),
    'ATTITUDE_QUATERNION3': ('ATTQUAT3', 'Attitude Quaternion 3'),
    'ATTITUDE_QUATERNION4': ('ATTQUAT4', 'Attitude Quaternion 4'),
    'XACT_MEASURED_SUN_BODY_VECTOR_X': ('XACTSBVX', 'ADCS measured relative vector to the sun'),
    'XACT_MEASURED_SUN_BODY_VECTOR_Y': ('XACTSBVY', 'ADCS measured relative vector to the sun'),
    'XACT_MEASURED_SUN_BODY_VECTOR_Z': ('XACTSBVZ', 'ADCS measured relative vector to the sun'),
    'XACT_SUN_POINT_ANGLE_ERROR': ('XACTSPAE', 'ADCS computed relative angle to sun'),
'ORBIT_POSITION_ECI1': None,
'ORBIT_POSITION_ECI2': None,
'ORBIT_POSITION_ECI3': None,
'ORBIT_POSITION_ECEF1': None,
'ORBIT_POSITION_ECEF2': None,
'ORBIT_POSITION_ECEF3': None,
    'LONGITUDE': ('OBS_LON','[deg] Observatory Longitude'),
    'LATITUDE':  ('OBS_LAT','[deg] Observatory Latitude'),
    'ALTITUDE':  ('OBS_ALT','[km] Observatory Altitude'),
    'SUN_RIGHT_ASCENSION': ('SUN_RA', '[deg] Relative Angle to Sun'),
    'SUN_DECLINATION': ('SUN_DEC', '[deg] Relative Angle to Sun'),
    'EARTH_SUN_DISTANCE': ('DSUN_OBS', '[au] Distance from satellite to Sun center'),#DAL check: to center? is DSUN_OBS supposed to be in AU?
    'SPACECRAFT_IN_SAA': ('IN_SAA', 'Spacecraft in the South Atlantic Anomaly?'),
'SPS_XPS_TEMPERATURE': None,
'SPS_DARK_DATA_HK': None,
'SPS_DARK_DATA_SCI': None,
'SPS_SUM_HK': None,
'SPS_XP_INTEGRATION_TIME': None,
'SPS_X_HK': None,
'SPS_Y_HK': None,
'SPS_DATA_SCI': None,
'XPS_DATA_HK': None,
'XPS_DATA_SCI': None,
    'X123_BOARD_TEMPERATURE': ('X123BTMP','[deg C] Temperature of the X123 electronics box'),
    'X123_DETECTOR_TEMPERATURE': ('X123DTMP', '[deg C] Temperature of the X123 detector'),
    'X123_ACCUM_TIME': ('X123TACC', '[ms] Integration period for the X123'),
    'X123_LIVE_TIME': ('X123TALV', '[ms] Measured slow counter live time'),
    'X123_REAL_TIME': ('X123TRL', '[ms] Measured slow counter real time'),
    'X123_CMP_INFO': ('X123COMP', 'Information from the X123 processor'),
    'X123_FLAGS': ('X123FLGS', 'Flags set by the X123 processor'),
    'X123_READ_ERRORS': ('X123RERR', 'Read errors detected by the X123 processor'),
    'X123_WRITE_ERRORS': ('X123WERR', 'Write errors detected by the X123 processor'),
    'X123_GP_COUNT': ('X123GPCT', 'X123 General Purpose Counter'),
    'X123_HIGH_VOLTAGE': ('X123HV', 'High Voltage applied across the X123 SDD'),
    'X123_RADIO_FLAG': ('X123RDO', 'Was flight radio transmitting during integration?'),
'X123_SPECT_LEN': None,
    'X123_FAST_COUNT': ('X123FAST', 'Total counts in X123 fast counter'),
    'X123_SLOW_COUNT': ('X123SLOW', 'Total counts in X123 slow counter'),
'X123_SPECTRUM': None, #DAL leave as None--don't put the data in the header!
'TIME.ISO': None,
'TIME.HUMAN': None,
'TIME.YYYYMMDD': None,
'TIME.YYYYDOY': None,
'TIME.HHMMSS': None,
'TIME.SOD': None,
'TIME.FOD': None,
'TIME.JD': None,
'TIME.TAI': None,
'TIME.SPACECRAFTGPSFORMAT': None,
}

if __name__ == "__main__":
    N = 10
    source_path = "/Users/derek/Documents/CubIXSS/MinXSS/minxss1_solarSXR_level0D_2016-05-16-mission_v4.0.0.ncdf"
    out_path = "/Users/derek/Documents/CubIXSS/MinXSS/fits/"
    os.makedirs(out_path, exist_ok=True)

    dataset = xr.open_dataset(source_path)

    # Accessing variables
    print("Variables in the file:", list(dataset.data_vars))

    num_records = dataset['X123_SPECTRUM'].values.shape[0]
    print(f"There are {num_records} records")

    for i in tqdm(range(min(num_records, N))):
        dt = parse_datetime_str(dataset['TIME.ISO'][i].values.item())
        out_filename = f"MINXSS1_L0d_{dt.strftime('%Y%m%dT%H%M%S')}_v1.fits"
        this_out_dir= os.path.join(out_path, f"{dt.year:04d}/{dt.month:02d}/{dt.day:02d}")
        os.makedirs(this_out_dir, exist_ok=True)

        minxss_header = fits.Header()

        #"It's tingling!" "That means it's working."
        print("The spacecraft longitude is: ",dataset['LONGITUDE'][i].values.item())

        for ncdf_label,fits_label in ncdf_to_fits.items():
            if fits_label==None:
                continue
            try:
                minxss_header[fits_label[0]] = (dataset[ncdf_label][i].values.item(),fits_label[1])
            except ValueError:
                minxss_header[fits_label[0]] = ("NaN", fits_label[1])

        minxss_header['TELESCOP'] = 'MinXSS-'+str(int(minxss_header['TELESCOP']))
        minxss_header['CTYPE1'] = ('ENER','')
        minxss_header['CDELT1'] = (0.03, '[keV]')

#        header['OBS_LON'] = (dataset['LONGITUDE'][i].values.item(),'Observatory Longitude')

        hdul = fits.HDUList([fits.PrimaryHDU(data=dataset['X123_SPECTRUM'][i].values,header=minxss_header)])
        hdul.writeto(os.path.join(this_out_dir, out_filename), overwrite=True, checksum=True)
        hdul.close()

    dataset.close()
