import argparse
from pathlib import Path

import numpy as np
from astropy.io import fits
from dateutil.parser import parse as parse_datetime_str
from scipy.io import readsav
from tqdm import tqdm


def append_section_label(header: fits.Header, sectitle: str = "")->fits.Header:
    """Append a section label to a FITS header as a COMMENT card.

    Parameters
    ----------
    header : fits.Header
        the FITS header object to which to append the section label COMMENT card
    sectitle : str
        The section title to write

    Returns
    -------
    fits.Header
        the input header with the section label appeneded at the end
    """
    header.append(
        ("COMMENT",(f"----- {sectitle} ").ljust(72,"-")),
        end=True,
        )
    return header

def add_wcs_to_header(header: fits.Header)->fits.Header:
    """Add WCS information to the end of the FITS header.

    Parameters
    ----------
    header : fits.Header
        the FITS header object to which to append the WCS information

    Returns
    -------
    fits.Header
        the input header with the WCS information appended
    """
    header = append_section_label(header, "WORLD COORDINATE SYSTEM")

    header.append(("WCSNAME", "Detector Channel"), end=True)

    header.append(("CTYPE1", "ENER"), end=True)
    header.append(("CDELT1", 1), end=True)
    header.append(("CUNIT1", "chan", "detector channel"), end=True)
    header.append(("CRVAL1", 1), end=True)
    header.append(("CRPIX1", 1), end=True)

    header.append(("WCSNAMEE", "Calibrated Energy"), end=True)
    header.append(("CTYPE1E", "ENER"), end=True)
    header.append(("CUNIT1E", "keV", "kiloelectron-volts"), end=True)

    match header["TELESCOP"]:
        case 1:
            header.append(("CRVAL1E", -0.17, "Reference value"), end=True)
            header.append(("CDELT1E", 0.02975), end=True)
        case 2:
            header.append(("CRVAL1E", -0.2406, "Reference value"), end=True)
            header.append(("CDELT1E", 0.02975), end=True)
        case 3:
            header.append(("CRVAL1E",-0.0094, "Reference value"), end=True)
            header.append(("CDELT1E", 0.01997), end=True)
        case _:
            raise ValueError("Expected MinXSS flight model = 1, 2, or 3, got " + str(header["TELESCOP"]))

    header.append(("CRPIX1E", 1, "Reference pixel"), end=True)
    return header

def fixup_header(dataset: np.record, ind: int, header: fits.Header)->fits.Header:
    """Fix up the MinXSS/DAXSS header with info that can not be directly translated from the input file.

    In particular, this sets the TELESCOP field, mnakes the DATE-OBS FITS-compliant, calculates the
    SPS_X and SPS_Y fields from the housekeeping data, writes out the raw SPS data values into SPS_DATn,
    converts temperatures into Kelvin, computes a DSUN_OBS in meters from the DSUN in AU.

    Parameters
    ----------
    dataset : np.record
        the input dataset (from the IDL .sav file) from which to pull information
    ind : int
        the index of the specific observation to use
    header : fits.Header
        The input FITS header that that is mostly-translated

    Returns
    -------
    fits.Header
        the input header with some values changed or added
    """
    sps_deg_string = "[deg] Measured relative sun position"
    sps_dat_string = "[adu] total signal in SPS diode"
    meters_per_au = 149597870700
    celsius_kelvin_offset = 273.15

    match header["TELESCOP"]:
        case 1 | 2:
            header["TELESCOP"] = "MinXSS-"+str(header["TELESCOP"])
            #the "[:-1]" removes the illegal-for-FITS "Z" at the end of the timestamp
            header["DATE-OBS"] = dataset["TIME"][ind]["ISO"].item().decode("utf-8")[:-1]
            try:
                header.set("SPS_X", dataset["SPS_X_HK"][ind].item()/10000*3, sps_deg_string, after="SPS_YHK")
                header.set("SPS_Y", dataset["SPS_Y_HK"][ind].item()/10000*3, sps_deg_string, after="SPS_X")
            except ValueError:
                header.set("SPS_X", "NaN", sps_deg_string, after="SPS_YHK")
                header.set("SPS_Y", "NaN", sps_deg_string, after="SPS_X")

            header.set("SPS_DAT1", int(dataset["SPS_DATA_SCI"][ind][0].item()), f"{sps_dat_string} 1", after="SPS_Y")
            header.set("SPS_DAT2", int(dataset["SPS_DATA_SCI"][ind][1].item()), f"{sps_dat_string} 2", after="SPS_DAT1")
            header.set("SPS_DAT3", int(dataset["SPS_DATA_SCI"][ind][2].item()), f"{sps_dat_string} 3", after="SPS_DAT2")
            header.set("SPS_DAT4", int(dataset["SPS_DATA_SCI"][ind][3].item()), f"{sps_dat_string} 4", after="SPS_DAT3")

        case 3:
            header.set("TELESCOP", "DAXSS")
            #the "[:-1]" removes the illegal-for-FITS "Z" at the end of the timestamp
            header.set("DATE-OBS",header["DATE-OBS"][:-1],"")
            try:
                header.set("SPS_X", dataset["SCI_SPS_X"][ind].item()/10000*3, sps_deg_string, after="SPS_YHK")
                header.set("SPS_Y", dataset["SCI_SPS_Y"][ind].item()/10000*3, sps_deg_string, after="SPS_X")
            except ValueError:
                header.set("SPS_X", "NaN", "[deg] Measured relative sun position", after="SPS_YHK")
                header.set("SPS_Y", "NaN", "[deg] Measured relative sun position", after="SPS_X")
            header.set("SPS_DAT1", int(dataset["SPS_DATA"][ind][0].item()), f"{sps_dat_string} 1", after="SPS_Y")
            header.set("SPS_DAT2", int(dataset["SPS_DATA"][ind][1].item()), f"{sps_dat_string} 2", after="SPS_DAT1")
            header.set("SPS_DAT3", int(dataset["SPS_DATA"][ind][2].item()), f"{sps_dat_string} 3", after="SPS_DAT2")
            header.set("SPS_DAT4", int(dataset["SPS_DATA"][ind][3].item()), f"{sps_dat_string} 4", after="SPS_DAT3")

        case _:
            raise ValueError("Expected MinXSS flight model = 1, 2, or 3, got " + str(header["TELESCOP"]))

    #find any keys that are in units of "[degC]" (not FITS compliant) and convert them to Kelvin
    for card in header.cards:
        if "[degC]" in card.comment:
            card.value = card.value + ("" if (card.value == "NaN") else celsius_kelvin_offset)
            card.comment = "[K]" + card.comment[6:]

    header.set("DSUN_OBS", header["DSUN"] * meters_per_au, "[m] Distance from satellite to Sun center", after="DSUN")

    return header

#CONVERSION DICTIONARY
# Two dictionaries, one for Minxss 1 and 2, another for Minxss 3 (DAXSS)
#the keys are the fields of the IDL sav file
#if a value is None, skip it, otherwise:
#the values contain a 2- or 3-tuple:
#the first tuple value is the FITS header keyword
#the second tuple value is the comment for that FITS keyword
#the third tuple value, if any value is present, causes the value to
# be written as an int

#For FITS keywords that are calculated from other quantities and don't
#correspond directly to sav file fields:
#If the FITS keyword is "COMMENT", it creates a  comment field that sets a keyword section header
#Otherwise, it adds a placeholder FITS value and comment.
#the placeholders should be taken care of in fixup_header() above.

TUPLE_SIZE_NOT_INT = 2
TUPLE_SIZE_WITH_INT = 3

minxss12_dict = {
    "FLIGHT_MODEL": ("TELESCOP", "MinXSS Flight Model","int"),
    "DATE": ("DATE-OBS", "Placeholder"),
    "COMMENT": ("COMMENT", "SPACECRAFT HOUSEKEEPING"),
    "SPACECRAFT_MODE": ("SCMODE", "Spacecraft Mode","int"),
    "ADCS_MODE": ("ADCSMODE", "ADCS_MODE","int"),
    "ECLIPSE": ("ECLIPSE", "Spacecraft in eclipse","int"),
    "RADIO_TRANSMITTED": ("RDO_TX", "Number of bytes transmitted by flight radio","int"),
    "RADIO_RECEIVED": ("RDO_RX", "Number of bytes received by flight radio","int"),
    "EPS_5V_CUR": ("EPS_CUR", "[mA] Current draw on the X123 5V line"),
    "EPS_5V_VOLT": ("EPS_VOLT", "[V] Voltage of the X123 5V line"),
    "SPS_XPS_PWR_3V": ("PWR_3V", "[V] Measured on 3V line into SPS/XP"),
    "SPS_XPS_PWR_A5V": ("PWR_A5V", "[V] Measured (analog) on 5V line into SPS/XP"),
    "SPS_XPS_PWR_D5V": ("PWR_D5V", "[V] Measured (digital) on 5V line into SPS/XP"),
    "SWITCH_SPS": ("SW_SPS", "SPS/XP is powered off (0) or on (1)","int"),
    "SWITCH_ADCS": ("SW_ADCS", "ADCS is powered off (0) or on (1)","int"),
    "SWITCH_BATTERY_HEATER": ("SW_BHTR", "Battery heater is powered off (0) or on (1)","int"),
    "COMMENTa": ("COMMENT", "ATTITUDE-EPHEMERIS"),
    "MEASURED_ATTITUDE_VALID": ("ATT_GOOD", "ADCS attitude knowledge flag","int"),
    "XACT_WHEEL1_MEASURED_SPEED": ("XACTRRS1", "[rad/s] Speed of the reaction wheels"),
    "XACT_WHEEL2_MEASURED_SPEED": ("XACTRRS2", "[rad/s] Speed of the reaction wheels"),
    "XACT_WHEEL3_MEASURED_SPEED": ("XACTRRS3", "[rad/s] Speed of the reaction wheels"),
    "ATTITUDE_QUATERNION1": ("ATTQUAT1", "Attitude Quaternion 1"),
    "ATTITUDE_QUATERNION2": ("ATTQUAT2", "Attitude Quaternion 2"),
    "ATTITUDE_QUATERNION3": ("ATTQUAT3", "Attitude Quaternion 3"),
    "ATTITUDE_QUATERNION4": ("ATTQUAT4", "Attitude Quaternion 4"),
    "XACT_MEASURED_SUN_BODY_VECTOR_X": ("XACTSBVX", "ADCS measured relative vector to the sun"),
    "XACT_MEASURED_SUN_BODY_VECTOR_Y": ("XACTSBVY", "ADCS measured relative vector to the sun"),
    "XACT_MEASURED_SUN_BODY_VECTOR_Z": ("XACTSBVZ", "ADCS measured relative vector to the sun"),
    "XACT_SUN_POINT_ANGLE_ERROR": ("XACTSPAE", "ADCS computed relative angle to sun"),
    "ORBIT_POSITION_ECI1": ("ECI1", "Earth Centered Inertial position in space"),
    "ORBIT_POSITION_ECI2": ("ECI2", "Earth Centered Inertial position in space"),
    "ORBIT_POSITION_ECI3": ("ECI3", "Earth Centered Inertial position in space"),
    "ORBIT_POSITION_ECEF1": ("ECEF1", "Earth Centered Earth Fixed position in space"),
    "ORBIT_POSITION_ECEF2": ("ECEF2", "Earth Centered Earth Fixed position in space"),
    "ORBIT_POSITION_ECEF3": ("ECEF3", "Earth Centered Earth Fixed position in space"),
    "LONGITUDE": ("OBS_LON", "[deg] Observatory Longitude"),
    "LATITUDE":  ("OBS_LAT", "[deg] Observatory Latitude"),
    "ALTITUDE":  ("OBS_ALT", "[km] Observatory Altitude"),
    "SUN_RIGHT_ASCENSION": ("SUN_RA", "[deg] Relative Angle to Sun"),
    "SUN_DECLINATION": ("SUN_DEC", "[deg] Relative Angle to Sun"),
    "EARTH_SUN_DISTANCE": ("DSUN", "[AU] Distance from satellite to Sun center"),
    "SPACECRAFT_IN_SAA": ("IN_SAA", "Spacecraft in the South Atlantic Anomaly?","int"),

    "COMMENTb": ("COMMENT", "SUN POSITION SENSOR (SPS)"),
    "SPS_XPS_TEMPERATURE": ("SPS_TEMP", "[degC] Temperature measured on SPS power board"),
    "SPS_DARK_DATA_HK": ("SPS_DKHK", "[adu/s] SPS dark diode reading via housekeeping"),
    "SPS_DARK_DATA_SCI": ("SPS_DKSC", "[adu] SPS dark diode total signal","int"),
    "SPS_SUM_HK": ("SPS_SMHK", "[fC/s] Sum of the four fine sun sensor diodes","int"),
    "SPS_XP_INTEGRATION_TIME": ("SPS_INT", "[s] SPS Commanded integration time", "int"),
    "SPS_X_HK": ("SPS_XHK", "Measured relative sun position (dimensionless)"),
    "SPS_Y_HK": ("SPS_YHK", "Measured relative sun position (dimensionless)"),
    "SPS_X_DEG": ("SPS_X", "Placeholder"),
    "SPS_Y_DEG": ("SPS_Y", "Placeholder"),
    #SPS_DATA_SCI: () replace with below
    "SPSD1": ("SPS_DAT1", "Placeholder"),
    "SPSD2": ("SPS_DAT2", "Placeholder"),
    "SPSD3": ("SPS_DAT3", "Placeholder"),
    "SPSD4": ("SPS_DAT4", "Placeholder"),

    "COMMENTc": ("COMMENT", "X-RAY PHOTOMETER (XP)"),
    "XPS_DATA_HK": ("XPS_HK", "[adu/s] XP measurement via housekeeping"),
    "XPS_DATA_SCI": ("XPS_SCI", "[adu] XP measurement over its integration time","int"),

    "COMMENTd": ("COMMENT", "X-RAY SPECTROMETER (X123)"),
    "X123_BOARD_TEMPERATURE": ("X123BTMP", "[degC] Temperature of the X123 electronics box"),
    "X123_DETECTOR_TEMPERATURE": ("X123DTMP", "[degC] Temperature of the X123 detector"),
    "X123_ACCUM_TIME": ("X123TACC", "[ms] Integration period for the X123","int"),
    "X123_LIVE_TIME": ("X123TALV", "[ms] Measured slow counter live time","int"),
    "X123_REAL_TIME": ("X123TRL", "[ms] Measured slow counter real time","int"),
    "X123_CMP_INFO": ("X123COMP", "Information from the X123 processor"),
    "X123_FLAGS": ("X123FLGS", "Flags set by the X123 processor"),
    "X123_READ_ERRORS": ("X123RERR", "Read errors detected by the X123 processor"),
    "X123_WRITE_ERRORS": ("X123WERR", "Write errors detected by the X123 processor"),
    "X123_GP_COUNT": ("X123GPCT", "X123 General Purpose Counter","int"),
    "X123_HIGH_VOLTAGE": ("X123HV", "High Voltage applied across the X123 SDD"),
    "X123_RADIO_FLAG": ("X123RDO", "Flight radio transmitting during integration?","int"),
    "X123_SPECT_LEN": ("X123SLEN", "Length of the spectrum (in bytes) from the X123","int"),
    "X123_FAST_COUNT": ("X123FAST", "Total counts in X123 fast counter","int"),
    "X123_SLOW_COUNT": ("X123SLOW", "Total counts in X123 slow counter","int"),
    "X123_SPECTRUM": None, #This is the FITS array data
    "TIME": None, #this requires some extra work to pull it from the byte string
}

minxss3_dict = {
    "FLIGHT_MODEL": ("TELESCOP", "MinXSS Flight Model","int"),
    "TIME_ISO": ("DATE-OBS", "Placeholder"),
    "TIME_HUMAN": ("TIMEHUMN", "Same as DATE-OBS, T removed"),
    "TIME_JD": ("TIME_JD", "Julian date"),
    "TIME_GPS": ("TIME_GPS", "GPS Time of Observation"),
    "TIME_YD": ("TIME_YD", "Time year-day"),

    "COMMENT": ("COMMENT", "SPACECRAFT HOUSEKEEPING"),
    "TIME": ("HKTIME", "[s] Uncorrected GPS time of HK packet creation"),
    "SPACECRAFT_MODE": ("SCMODE", "Spacecraft Mode","int"),
    "APID": ("APID", "11-bit Application Process Identifier","int"),
    "ADCS_MODE": ("ADCSMODE", "ADCS_MODE","int"),
    "ECLIPSE_STATE": ("ECLPS_ST", "onboard determination of spacecraft in eclipse","int"),
    "CDH_BATT_V": ("CDHBATV", "[V] CDH measured battery voltage monitor"),
    "CDH_BATT_V2": ("CDHBATV2", "[V] CDH measured battery voltage monitor 2"),
    "CDH_5V": ("CDH_5V", "[V] CDH 5.0V Monitor"),
    "CDH_3V": ("CDH_3V", "[V] CDH 3.5V Monitor"),
    "CDH_TEMP": ("CDH_TEMP", "[degC] CDH Temperature Monitor"),
    "CDH_I2C_ERR": ("CDHI2CER", "CDH I2C Bus Error Code","int"),
    "CDH_RTC_ERR": ("CDHRTCER", "CDH RTC Bus Error Code","int"),
    "CDH_SPI_SD_ERR": ("CDHSPIER", "CDH SPI SD Bus Error Code","int"),
    "CDH_UART1_ERR": ("CDHUA1ER", "CDH UART1 Bus Error Code","int"),
    "CDH_UART2_ERR": ("CDHUA2ER", "CDH UART2 Bus Error Code","int"),
    "CDH_UART3_ERR": ("CDHUA3ER", "CDH UART3 Bus Error Code","int"),
    "CDH_UART4_ERR": ("CDHUA4ER", "CDH UART4 Bus Error Code","int"),
    "MB_TEMP1": ("MBTMP1", "[degC] MotherBoard Temperature Monitor (top)"),
    "MB_TEMP2": ("MBTMP2", "[degC] MotherBoard Temperature Monitor (bottom)"),
    "EPS_TEMP1": ("EPSTMP1", "[degC] EPS Board Temperature Monitor (top)"),
    "EPS_TEMP2": ("EPSTMP2", "[degC] EPS Board Temperature Monitor (bottom)"),
    "EPS_BATT_CUR": ("EPSBATTC", "[mA] EPS Battery Load Current"),
    "EPS_BATT_VOLT": ("EPSBATTV", "[V] EPS Battery Load Voltage"),
    "EPS_3V_CUR": ("EPS3VC", "[mA] EPS 3.5V Load Current"),
    "EPS_3V_VOLT": ("EPS3VV", "[V] EPS 3.5V Load Voltage"),
    "EPS_5V_CUR": ("EPS5VC", "[mA] EPS 5.0V Load Current"),
    "EPS_5V_VOLT": ("EPS5VV", "[V] EPS 5.0V Load Voltage"),
    "CDH_INFO": ("CDH_INFO", "Full bitfield for CDH_STAT & SCMODE keywords","int"),
    "CDH_STATE": ("CDH_STAT", "CDH State Bitfield, decoded in later keywords","int"),
    "CMD_LAST_OPCODE": ("CMDOPCOD", "Opcode Value of Last Command Received","int"),
    "CMD_LAST_STATUS": ("CMDSTAT", "Status of Last Command Executed", "int"),
    "CMD_ACCEPT_COUNT": ("CMDACCCT", "Number of commands accepted since boot","int"),
    "CMD_REJECT_COUNT": ("CMDREJCT", "Number of commands rejected since boot","int"),
    "PARAM_SET_HEADER": ("PARMSETH", "Parameter Set Header","int"),
    "CDH_ENABLES": ("CDHENABL", "CDH Bit Flags for Power Switch Enables","int"),
    "ENABLE_SPS": ("ENABLSPS", "Enable SPS and XPS","int"),
    "ENABLE_X123": ("ENABL123", "Enable X123 primary science instrument","int"),
    "ENABLE_INST_HEATER": ("ENABLHTR", "Enable instrument heater","int"),
    "ENABLE_SDCARD": ("ENABLSD", "Enable SD Card. 0=enabled, 1=disabled (sic)","int"),
    "FSW_MAJOR_MINOR": ("FSWVERMM", "Flight Software Major and Minor Version Numbers","int"),
    "FSW_PATCH_VERSION": ("FSWVERP", "Flight Software Patch Version Number","int"),
    "SEQ_FLAG": ("SEQ_FLAG", "Sequence flag"),
    "SEQ_COUNT": ("SEQCOUNT", "14-bit Source Sequence Counter","int"),
    "DATA_LENGTH": ("DATALEN", "Packet Data Length","int"),
    "LOCKOUT_TIMEOUTCOUNTER": ("LOCKOUT", "[s] Lockout Timeout Countdown","int"),
    "INSTRUMENT_HEATERSETPOINT": None, # it is always -128=OFF, so just skip
    "TIME_OFFSET": ("T_OFFSET", "[ms] Time Offset during last RTC sync","int"),
    "CHECKBYTES": ("CHCKBYTE", "Housekeeping Packet Checkbytes","int"),
    "CHECKBYTES_CALCULATED": ("CHCKCALC", "Checkbytes Calculated","int"),
    "CHECKBYTES_VALID": ("CHCKVALD", "Checkbytes Valid","int"),
    "SYNCWORD": None,#this is a level 0c data product, and not consistent for DAXSS


    "COMMENTa": ("COMMENT", "ATTITUDE-EPHEMERIS"),
    "ECLIPSE": ("ECLIPSE", "Spacecraft in eclipse","int"),
    "LONGITUDE": ("OBS_LON", "[deg] Observatory Longitude"),
    "LATITUDE":  ("OBS_LAT", "[deg] Observatory Latitude"),
    "ALTITUDE":  ("OBS_ALT", "[km] Observatory Altitude"),
    "SUN_RIGHT_ASCENSION": ("SUN_RA", "[deg] Relative Angle to Sun"),
    "SUN_DECLINATION": ("SUN_DEC", "[deg] Relative Angle to Sun"),
    "EARTH_SUN_DISTANCE": ("DSUN", "[AU] Distance from satellite to Sun center"),
    "SPACECRAFT_IN_SAA": ("IN_SAA", "Spacecraft in the South Atlantic Anomaly?","int"),
    "SOLAR_ZENITH_ANGLE": ("SUN_ZNTH", "[deg] Solar zenith angle at time of measurement"),
    "TANGENT_RAY_HEIGHT": ("TANRAYHT", "[km] Tangent ray height in Earth's atmosphere"),
    "TRH_LONGITUDE": ("TRH_LONG", "[deg] Earth longitude at tangent ray low point"),
    "TRH_LATITUDE": ("TRH_LAT", "[deg] Earth latitude at tangent ray low point"),

    "COMMENTb": ("COMMENT", "SUN POSITION SENSOR (SPS)"),
    "SPS_BOARD_TEMP": ("SPS_TEMP", "[degC] Temperature measured on SPS power board"),
    "SCI_SPS_SUM": ("SPS_SUM", "[fC/s] Sum of the four fine sun sensor diodes"),
    "SCI_SPS_X": ("SPS_XHK", "Measured relative sun position (dimensionless)","int"),
    "SCI_SPS_Y": ("SPS_YHK", "Measured relative sun position (dimensionless)","int"),
    "SPS_X_DEG": ("SPS_X", "Placeholder"),
    "SPS_Y_DEG": ("SPS_Y", "Placeholder"),
#    "SPS_DATA": (), replace with below
    "SPSD1": ("SPS_DAT1", "Placeholder"),
    "SPSD2": ("SPS_DAT2", "Placeholder"),
    "SPSD3": ("SPS_DAT3", "Placeholder"),
    "SPSD4": ("SPS_DAT4", "Placeholder"),
    "SPS_NUM_SAMPLES": ("SPS_NSMP", "Number of samples taken by the SPS", "int"),

    "COMMENTd": ("COMMENT", "X-RAY SPECTROMETER (X123)"),
    "X123_FAST_COUNT": ("X123FAST", "Total counts in X123 fast counter","int"),
    "X123_SLOW_COUNT": ("X123SLOW", "Total counts in X123 slow counter","int"),
    "X123_GP_COUNT": ("X123GPCT", "X123 General Purpose Counter","int"),
    "X123_ACCUM_TIME": ("X123TACC", "[ms] Integration period for the X123","int"),
    "X123_LIVE_TIME": ("X123TALV", "[ms] Measured slow counter live time","int"),
    "X123_REAL_TIME": ("X123TRL", "[ms] Measured slow counter real time","int"),
    "X123_HV": ("X123HV", "High Voltage applied across the X123 SDD"),
    "X123_DET_TEMP": ("X123DTMP", "[degC] Temperature of the X123 detector"),
    "X123_BRD_TEMP": ("X123BTMP", "[degC] Temperature of the X123 electronics box"),
    "X123_FLAGS": ("X123FLGS", "Flags set by the X123 processor","int"),
    "X123_READ_ERRORS": ("X123RERR", "Read errors detected by the X123 processor","int"),
    "X123_RADIO_FLAG": ("X123RDO", "Flight radio transmitting during integration?","int"),
    "X123_WRITE_ERRORS": ("X123WERR", "Write errors detected by the X123 processor","int"),
    "X123_CMP_INFO": ("X123COMP", "Information from the X123 processor","int"),
    "X123_SPECT_LEN": ("X123SLEN", "Length of the spectrum (in bytes) from the X123","int"),
    "X123_GROUP_COUNT": None, #This is always 0 so just skip it
    "X123_SPECTRUM": None, #This is the FITS array data
}
"""
    #Skip the PicoSIM for now. Probably should go in a 2nd HDU as an ASCII or binary table
    "COMMENTe": ("COMMENT", "small Solar Irradiance Measurement (PicoSIM)"),
    "PICOSIM_TEMP": ("PS_TEMP", "[degC] Temperature of the picoSIM", "int"),
    "SCI_SPARES": None, #This is always 0 so just skip it
    "PICOSIM_INTEG_TIME": ("PS_INTEG", "[?] Integration time of the picoSIM","int"),#check units
    "PICOSIM_DATA": None,#(),#this is a 6-element array (floating point in principle, but seems to be int)
    "PICOSIM_NUM_SAMPLES": None,#(),#this is a 6-element array, ints
    "SPARE_ERRORS": None, #This is always 0 so just skip it
"""


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Create FITS files from MinXSS/DAXSS IDL savfile dataset",
    )
    parser.add_argument("dataset",type=str,help="Path to input savfile dataset")
    parser.add_argument("output",type=str,help="Directory for output FITS files")
    parser.add_argument("-N",type=int,help="Only process the first N records")
    args = parser.parse_args()

    source_path = args.dataset
    out_path = args.output
    Path(out_path).mkdir(parents=True, exist_ok=True)

    savdata = readsav(source_path)
    dataset = savdata[next(iter(savdata))]

    # Accessing variables
    print("Variables in the file:", list(dataset.dtype.names))

    num_records = dataset["X123_SPECTRUM"].shape[0]
    print(f"There are {num_records} records")
    N = args.N or num_records

    match (int(dataset["FLIGHT_MODEL"][0])):
        case 1:
            mission="MinXSS1"
            conversion_dict = minxss12_dict
        case 2:
            mission="MinXSS2"
            conversion_dict = minxss12_dict
        case 3:
            mission="DAXSS"
            conversion_dict = minxss3_dict
        case _:
            raise ValueError("Expected MinXSS flight model = 1, 2, or 3, got " + str(dataset["FLIGHT_MODEL"][0]))

    for i in tqdm(range(min(num_records, N))):

        match (int(dataset["FLIGHT_MODEL"][0])):
            case 1 | 2:
                dt = parse_datetime_str(dataset["TIME"][i]["iso"][0])
            case 3:
                dt = parse_datetime_str(dataset["TIME_ISO"][i])
            case _:
                raise ValueError("Expected MinXSS flight model = 1, 2, or 3, got " + str(dataset["FLIGHT_MODEL"][i]))

        out_filename = f'{mission}_L0d_{dt.strftime("%Y%m%dT%H%M%S")}_v1.fits'
        this_out_dir= Path(out_path) / f"{dt.year:04d}/{dt.month:02d}/{dt.day:02d}"
        Path(this_out_dir).mkdir(parents=True, exist_ok=True)

        minxss_header = fits.Header()

        #this populates the FITS header using the conversion
        #dictionary specified at the top of the file, skipping any
        #that have values of None.  It will do it in the order
        #specified above because dictionaries in Python maintain
        #insertion order starting from Python 3.7.

        for sav_label,fits_label in conversion_dict.items():
            if fits_label is None:
                continue
            try:
                if isinstance(dataset[sav_label][i], bytes):
                    dataset[sav_label][i]=dataset[sav_label][i].decode()
                if len(fits_label)==TUPLE_SIZE_NOT_INT:
                    minxss_header.append( (fits_label[0], dataset[sav_label][i], fits_label[1]), end=True)
                if len(fits_label)==TUPLE_SIZE_WITH_INT:
                    minxss_header.append( (fits_label[0], int(dataset[sav_label][i]), fits_label[1]), end=True)
            except ValueError: #Handle COMMENTs, Placeholders, and NaNs
                if fits_label[0] == "COMMENT":
                    minxss_header = append_section_label(minxss_header,fits_label[1])
                elif fits_label[1] == "Placeholder":
                    minxss_header.append(
                        (fits_label[0],("----- " + fits_label[1] + " ").ljust(72,"-")),
                        end=True,
                        )
                elif np.isnan(dataset[sav_label][i]):
                    minxss_header.append( (fits_label[0], "NaN", fits_label[1]), end=True)
                else:
                    print(f"ValueError in {sav_label}, value is {dataset[sav_label][i]}")

        minxss_header = add_wcs_to_header(minxss_header)

        minxss_header = fixup_header(dataset, i, minxss_header)

        minxss_header["HISTORY"] = Path(source_path).name

        hdul = fits.HDUList([fits.PrimaryHDU(data=dataset["X123_SPECTRUM"][i].astype(np.uint16),header=minxss_header)])
        hdul.writeto(Path(this_out_dir) / out_filename, overwrite=True, checksum=False)
        #don't need a HDU CHECKSUM, and already have X123SLOW which is the DATASUM.
        hdul.close()
