import os, sys, argparse

import xarray as xr
import numpy as np
from astropy.io import fits
from tqdm import tqdm
from dateutil.parser import parse as parse_datetime_str

def append_section_label(header: fits.Header = None, secTitle: str = '')->fits.Header:
    header.append(
        ("COMMENT",(f"----- {secTitle} ").ljust(72,'-')),
        end=True
        )
    return header

def add_wcs_to_header(header: fits.Header = None)->fits.Header:
    header = append_section_label(header, "WORLD COORDINATE SYSTEM")

    header.append(('WCSNAME', 'Detector Channel'), end=True)

    header.append(('CTYPE1', 'ENER'), end=True)
    header.append(('CDELT1', 1), end=True)
    header.append(('CUNIT1', 'chan', 'detector channel'), end=True)
    header.append(('CRVAL1', 1), end=True)
    header.append(('CRPIX1', 1), end=True)

    header.append(('WCSNAMEE', 'Calibrated Energy'), end=True)
    header.append(('CTYPE1E', 'ENER'), end=True)
    header.append(('CUNIT1E', 'keV', 'kiloelectron-volts'), end=True)

    if header['TELESCOP'] == 1:
        header.append(('CRVAL1E', -0.17, 'Reference value'), end=True)
        header.append(('CDELT1E', 0.02975), end=True)

    elif header['TELESCOP'] == 2:
        header.append(('CRVAL1E', -0.2406, 'Reference value'), end=True)
        header.append(('CDELT1E', 0.02975), end=True)

    elif header['TELESCOP'] == 3):
        header.append(('CRVAL1E',-0.0094, 'Reference value'), end=True)
        header.append(('CDELT1E', 0.01997), end=True)
    else:
        print("Did not find valid MinXSS flight model!")

    header.append(('CRPIX1E', 1, 'Reference pixel'), end=True)
    return header

def fixup_header(dataset: xr.Dataset = None, header: fits.Header = None)->fits.Header:
    header['TELESCOP'] = 'MinXSS-'+str(header['TELESCOP'])

    #the '[:-1]' removes the illegal-for-FITS 'Z' at the end of the timestamp
    header['DATE-OBS'] = dataset['TIME.ISO'].values[i].decode('utf-8')[:-1]

    try:
        header['SPS_X'] = (dataset['SPS_X_HK'].values[i]/10000*3, '[deg] Measured relative sun position')
        header['SPS_Y'] = (dataset['SPS_Y_HK'].values[i]/10000*3, '[deg] Measured relative sun position')
    except ValueError:
        header['SPS_X'] = ("NaN", '[deg] Measured relative sun position')
        header['SPS_Y'] = ("NaN", '[deg] Measured relative sun position')

    header['SPS_DAT1'] = (int(dataset['SPS_DATA_SCI'][i].values[0]), '[DN] total signal in SPS diode 1')
    header['SPS_DAT2'] = (int(dataset['SPS_DATA_SCI'][i].values[1]), '[DN] total signal in SPS diode 2')
    header['SPS_DAT3'] = (int(dataset['SPS_DATA_SCI'][i].values[2]), '[DN] total signal in SPS diode 3')
    header['SPS_DAT4'] = (int(dataset['SPS_DATA_SCI'][i].values[3]), '[DN] total signal in SPS diode 4')

    return header

#CONVERSION DICTIONARY
# "ncdf_to_fits" is a dictionary
#the keys are the fields of the NetCDF file
#if a value is None, skip it, otherwise:
#the values contain a 2- or 3-tuple:
#the first tuple value is the FITS header keyword
#the second tuple value is the comment for that FITS keyword
#the third tuple value, if any value is present, causes the value to
# be written as an int

#For FITS keywords that are calculated from other quantities and don't
#correspond directly to NetCDF fields:
#If the FITS keyword is "COMMENT", it creates a  comment field that sets a keyword section header
#Otherwise, it adds a placeholder FITS value and comment.
#the placeholders should be taken care of in fixup_header() above.


ncdf_to_fits = {
    'FLIGHT_MODEL': ('TELESCOP', 'MinXSS Flight Model','int'),
    'DATE': ('DATE-OBS', 'Placeholder'),
    'COMMENT': ('COMMENT', 'SPACECRAFT HOUSEKEEPING'),
    'SPACECRAFT_MODE': ('SCMODE', 'Spacecraft Mode','int'),
    'ADCS_MODE': ('ADCSMODE', 'ADCS_MODE','int'),
    'ECLIPSE': ('ECLIPSE', 'Spacecraft in eclipse','int'),
    'RADIO_TRANSMITTED': ('RDO_TX', 'Number of bytes transmitted by flight radio','int'),
    'RADIO_RECEIVED': ('RDO_RX', 'Number of bytes received by flight radio','int'),
    'EPS_5V_CUR': ('EPS_CUR', '[mA] Current draw on the X123 5V line'),
    'EPS_5V_VOLT': ('EPS_VOLT', '[V] Voltage of the X123 5V line'),
    'SPS_XPS_PWR_3V': ('PWR_3V', '[V] Measured on 3V line into SPS/XP'),
    'SPS_XPS_PWR_A5V': ('PWR_A5V', '[V] Measured (analog) on 5V line into SPS/XP'),
    'SPS_XPS_PWR_D5V': ('PWR_D5V', '[V] Measured (digital) on 5V line into SPS/XP'),
    'SWITCH_SPS': ('SW_SPS', 'SPS/XP is powered off (0) or on (1)','int'),
    'SWITCH_ADCS': ('SW_ADCS', 'ADCS is powered off (0) or on (1)','int'),
    'SWITCH_BATTERY_HEATER': ('SW_BHTR', 'Battery heater is powered off (0) or on (1)','int'),
    'COMMENTa': ('COMMENT', 'ATTITUDE-EPHEMERIS'),
    'MEASURED_ATTITUDE_VALID': ('ATT_GOOD', 'ADCS attitude knowledge flag','int'),
    'XACT_WHEEL1_MEASURED_SPEED': ('XACTRRS1', '[rad/s] Speed of the reaction wheels'),
    'XACT_WHEEL2_MEASURED_SPEED': ('XACTRRS2', '[rad/s] Speed of the reaction wheels'),
    'XACT_WHEEL3_MEASURED_SPEED': ('XACTRRS3', '[rad/s] Speed of the reaction wheels'),
    'ATTITUDE_QUATERNION1': ('ATTQUAT1', 'Attitude Quaternion 1'),
    'ATTITUDE_QUATERNION2': ('ATTQUAT2', 'Attitude Quaternion 2'),
    'ATTITUDE_QUATERNION3': ('ATTQUAT3', 'Attitude Quaternion 3'),
    'ATTITUDE_QUATERNION4': ('ATTQUAT4', 'Attitude Quaternion 4'),
    'XACT_MEASURED_SUN_BODY_VECTOR_X': ('XACTSBVX', 'ADCS measured relative vector to the sun'),
    'XACT_MEASURED_SUN_BODY_VECTOR_Y': ('XACTSBVY', 'ADCS measured relative vector to the sun'),
    'XACT_MEASURED_SUN_BODY_VECTOR_Z': ('XACTSBVZ', 'ADCS measured relative vector to the sun'),
    'XACT_SUN_POINT_ANGLE_ERROR': ('XACTSPAE', 'ADCS computed relative angle to sun'),
    'ORBIT_POSITION_ECI1': ('ECI1', 'Earth Centered Inertial position in space'),
    'ORBIT_POSITION_ECI2': ('ECI2', 'Earth Centered Inertial position in space'),
    'ORBIT_POSITION_ECI3': ('ECI3', 'Earth Centered Inertial position in space'),
    'ORBIT_POSITION_ECEF1': ('ECEF1', 'Earth Centered Earth Fixed position in space'),
    'ORBIT_POSITION_ECEF2': ('ECEF2', 'Earth Centered Earth Fixed position in space'),
    'ORBIT_POSITION_ECEF3': ('ECEF3', 'Earth Centered Earth Fixed position in space'),
    'LONGITUDE': ('OBS_LON', '[deg] Observatory Longitude'),
    'LATITUDE':  ('OBS_LAT', '[deg] Observatory Latitude'),
    'ALTITUDE':  ('OBS_ALT', '[km] Observatory Altitude'),
    'SUN_RIGHT_ASCENSION': ('SUN_RA', '[deg] Relative Angle to Sun'),
    'SUN_DECLINATION': ('SUN_DEC', '[deg] Relative Angle to Sun'),
    'EARTH_SUN_DISTANCE': ('DSUN_OBS', '[au] Distance from satellite to Sun center'),#DAL check: to center? is DSUN_OBS supposed to be in AU?
    'SPACECRAFT_IN_SAA': ('IN_SAA', 'Spacecraft in the South Atlantic Anomaly?','int'),

    'COMMENTb': ('COMMENT', 'SUN POSITION SENSOR (SPS)'),
    'SPS_XPS_TEMPERATURE': ('SPS_TEMP', '[degC] Temperature measured on SPS power board'),
    'SPS_DARK_DATA_HK': ('SPS_DKHK', '[DN/s] SPS dark diode reading via housekeeping'),
    'SPS_DARK_DATA_SCI': ('SPS_DKSC', '[DN] SPS dark diode total signal','int'),
    'SPS_SUM_HK': ('SPS_SMHK', '[fC/s] Sum of the four fine sun sensor diodes','int'),
    'SPS_XP_INTEGRATION_TIME': ('SPS_INT', '[s] SPS Commanded integration time', 'int'),
    'SPS_X_HK': ('SPS_XHK', 'Measured relative sun position (dimensionless)'),
    'SPS_Y_HK': ('SPS_YHK', 'Measured relative sun position (dimensionless)'),
    'SPS_X_DEG': ('SPS_X', 'Placeholder'),
    'SPS_Y_DEG': ('SPS_Y', 'Placeholder'),
    'SPSD1': ('SPS_DAT1', 'Placeholder'),
    'SPSD2': ('SPS_DAT2', 'Placeholder'),
    'SPSD3': ('SPS_DAT3', 'Placeholder'),
    'SPSD4': ('SPS_DAT4', 'Placeholder'),

    'COMMENTc': ('COMMENT', 'X-RAY PHOTOMETER (XP)'),
    'XPS_DATA_HK': ('XPS_HK', '[DN/s] XP measurement via housekeeping'),
    'XPS_DATA_SCI': ('XPS_SCI', '[DN] XP measurement over its integration time','int'),

    'COMMENTd': ('COMMENT', 'X-RAY SPECTROMETER (X123)'),
    'X123_BOARD_TEMPERATURE': ('X123BTMP', '[degC] Temperature of the X123 electronics box'),
    'X123_DETECTOR_TEMPERATURE': ('X123DTMP', '[degC] Temperature of the X123 detector'),
    'X123_ACCUM_TIME': ('X123TACC', '[ms] Integration period for the X123','int'),
    'X123_LIVE_TIME': ('X123TALV', '[ms] Measured slow counter live time','int'),
    'X123_REAL_TIME': ('X123TRL', '[ms] Measured slow counter real time','int'),
    'X123_CMP_INFO': ('X123COMP', 'Information from the X123 processor'),
    'X123_FLAGS': ('X123FLGS', 'Flags set by the X123 processor'),
    'X123_READ_ERRORS': ('X123RERR', 'Read errors detected by the X123 processor'),
    'X123_WRITE_ERRORS': ('X123WERR', 'Write errors detected by the X123 processor'),
    'X123_GP_COUNT': ('X123GPCT', 'X123 General Purpose Counter','int'),
    'X123_HIGH_VOLTAGE': ('X123HV', 'High Voltage applied across the X123 SDD'),
    'X123_RADIO_FLAG': ('X123RDO', 'Flight radio transmitting during integration?','int'),
    'X123_SPECT_LEN': ('X123SLEN', 'Length of the spectrum (in bytes) from the X123','int'),
    'X123_FAST_COUNT': ('X123FAST', 'Total counts in X123 fast counter','int'),
    'X123_SLOW_COUNT': ('X123SLOW', 'Total counts in X123 slow counter','int'),
    'X123_SPECTRUM': None, #This is the FITS array data
    'TIME.ISO': None, #this requires some extra work to pull it from the byte string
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

    parser = argparse.ArgumentParser(
        description='Create FITS files from MinXSS NetCDF dataset',
    )
    parser.add_argument('dataset',type=str,help='Path to input NetCDF dataset')
    parser.add_argument('output',type=str,help='Directory for output FITS files')
    args = parser.parse_args()

    source_path = args.dataset
    out_path = args.output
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

        #this populates the FITS header using the conversion
        #dictionary specified at the top of the file, skipping any
        #that have values of None.  It will do it in the order
        #specified above because dictionaries in Python maintain
        #insertion order starting from Python 3.7.

        for ncdf_label,fits_label in ncdf_to_fits.items():
            if fits_label==None:
                continue
            try:
                if len(fits_label)==2:
                    minxss_header.append( (fits_label[0], dataset[ncdf_label][i].values.item(), fits_label[1]), end=True)
                if len(fits_label)==3:
                    minxss_header.append( (fits_label[0], int(dataset[ncdf_label][i].values.item()), fits_label[1]), end=True)
            except ValueError: #FITS headers can't have floating-point NaNs, they generate a ValueError. Make a string.
                minxss_header.append( (fits_label[0], "NaN", fits_label[1]), end=True)
            except KeyError: #If the asked-for FITS header is not in the NetCDF file
                if fits_label[0] == 'COMMENT':
                    minxss_header = append_section_label(minxss_header,fits_label[1])
                else: #this should be the Placeholder values
                    minxss_header.append(
                        (fits_label[0],("----- " + fits_label[1] + " ").ljust(72,'-')),
                        end=True
                        )

        minxss_header = add_wcs_to_header(minxss_header)

        minxss_header = fixup_header(dataset, minxss_header)

#        fits.CompImageHDU(dataset['X123_SPECTRUM'][i].values,minxss_header,compression_type='RICE_1').writeto(os.path.join(this_out_dir, out_filename), overwrite=True, checksum=False)

#        hdul = fits.HDUList([fits.PrimaryHDU(data=dataset['X123_SPECTRUM'][i].values.astype(np.uint16),header=minxss_header)])
        hdul = fits.HDUList([fits.PrimaryHDU(data=None,header=minxss_header)])
        hdul.writeto(os.path.join(this_out_dir, out_filename), overwrite=True, checksum=False)
        #don't need a HDU CHECKSUM, and already have X123SLOW which is the DATASUM.
        hdul.close()

    dataset.close()
