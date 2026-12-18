from pathlib import Path

import astropy.units as u
import ccsdspy
import numpy as np
from astropy.table import Table
from astropy.time import Time, TimeDelta
from ccsdspy import PacketArray, PacketField, converters, log

from cubixsspy.db import File, TLMFile, get_database_session
from cubixsspy.exceptions import TLMProcessingError

sps_packet_definition = ccsdspy.FixedLength([
    PacketField(name="TIME_SEC", data_type="uint", bit_length=32, byte_order="big"),
    PacketField(name="TIME_SUBSEC", data_type="uint", bit_length=16, byte_order="big"),
    PacketField(name="SECHDR_SPARE", data_type="uint", bit_length=32, byte_order="little"),
    PacketField(name="SPS_CCSDS_TIME_MILLISEC", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="SPS_CCSDS_TIME_GPS_SEC", data_type="uint", bit_length=32, byte_order="little"),
    PacketField(name="CDH_SW_VER_MAJOR", data_type="uint", bit_length=8, byte_order="little"),
    PacketField(name="CDH_SW_VER_MINOR", data_type="uint", bit_length=8, byte_order="little"),
    PacketField(name="CMD_LAST_OPCODE", data_type="uint", bit_length=8, byte_order="little"),
    PacketField(name="CMD_LAST_STATUS", data_type="uint", bit_length=8, byte_order="little"),
    PacketField(name="CMD_ACCEPT_COUNT", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="CMD_REJECT_COUNT", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="CDH_MODE_FLAGS", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="CDH_INSTRUMENT_FLAGS", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="POWER_3V3_MV", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="POWER_3V3_MA", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="POWER_5V_MV", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="POWER_5V_MA", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="POWER_VBAT_MV", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="POWER_VBAT_MA", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="CDH_DAC_1", data_type="uint", bit_length=16, byte_order="little"), # NOT USED
    PacketField(name="CDH_ANALOG_5V", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="CDH_ANALOG_3V3", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="CDH_ANALOG_2V5", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="CDH_ANALOG_1V8", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="TEMPERATURE_ARM", data_type="int", bit_length=16, byte_order="little"),
    PacketField(name="CDH_ANALOG_VBAT", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="TEMPERATURE_ADC", data_type="int", bit_length=16, byte_order="little"),
    PacketField(name="SENSOR_DIODE1_TEMPERATURE", data_type="int", bit_length=16, byte_order="little"),
    PacketField(name="SENSOR_DIODE2_TEMPERATURE", data_type="int", bit_length=16, byte_order="little"),
    PacketField(name="SENSOR_BOARD_TEMPERATURE", data_type="int", bit_length=16, byte_order="little"),
    PacketField(name="FLARE_MAGNITUDE", data_type="uint", bit_length=8, byte_order="little"), # NOT USED
    PacketField(name="FLARE_MODE", data_type="uint", bit_length=8, byte_order="little"), # NOT USED
    PacketField(name="SPS1_LOOP_COUNT", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="SPS1_ERROR_COUNT", data_type="uint", bit_length=16, byte_order="little"),
    PacketArray(
        name="SPS1_DIODES",
        data_type="uint",
        bit_length=32,
        byte_order="little",
        array_shape=(4),
        array_order="C",
        ),
    PacketField(name="SPS1_SUM", data_type="int", bit_length=32, byte_order="little"),
    PacketField(name="SPS1_X", data_type="int", bit_length=16, byte_order="little"),
    PacketField(name="SPS1_Y", data_type="int", bit_length=16, byte_order="little"),
    PacketField(name="SPS2_LOOP_COUNT", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="SPS2_ERROR_COUNT", data_type="uint", bit_length=16, byte_order="little"),
    PacketArray(
        name="SPS2_DIODES",
        data_type="uint",
        bit_length=32,
        byte_order="little",
        array_shape=(4),
        array_order="C",
        ),
    PacketField(name="SPS2_SUM", data_type="int", bit_length=32, byte_order="little"),
    PacketField(name="SPS2_X", data_type="int", bit_length=16, byte_order="little"),
    PacketField(name="SPS2_Y", data_type="int", bit_length=16, byte_order="little"),
    PacketField(name="TLM_INTEG_TIME", data_type="uint", bit_length=16, byte_order="little"),
    PacketField(name="Filler", data_type="fill", bit_length=16, byte_order="little"),
    PacketField(name="SPS_CCSDS_CHECKSUM", data_type="uint", bit_length=32, byte_order="little"),
])

# these need LINEAR converters:
linear_converting_fields = {
    "CDH_ANALOG_5V":  (0, 0.0016113),
    "CDH_ANALOG_3V3": (0, 0.0016113),
    "CDH_ANALOG_2V5": (0, 0.0016113),
    "CDH_ANALOG_1V8": (0, 0.00080566),
    "TEMPERATURE_ARM": (-50.0, 0.080566),
    "CDH_ANALOG_VBAT": (0, 0.0080566),
    "TEMPERATURE_ADC": (-50.0, 0.080566),
    "SENSOR_DIODE1_TEMPERATURE": (0, 0.01),
    "SENSOR_DIODE2_TEMPERATURE": (0, 0.01),
    "SENSOR_BOARD_TEMPERATURE":  (0, 0.01),
}

for field, rule in linear_converting_fields.items():
    sps_packet_definition.add_converted_field(
        field,
        field + "_CONV",
        converters.LinearConverter(slope=rule[1],intercept=rule[0]),
        )

FIELDS_TO_SKIP = ["SECHDR_SPARE", *linear_converting_fields.keys(),
                  "CDH_DAC_1", "FLARE_MAGNITUDE", "FLARE_MODE", "Filler"]

fields_to_units = {
    "SPS_CCSDS_TIME_MILLISEC": u.ms,
    "SPS_CCSDS_TIME_GPS_SEC": u.s,
    "POWER_3V3_MV": u.mV,
    "POWER_3V3_MA": u.mA,
    "POWER_5V_MV": u.mV,
    "POWER_5V_MA": u.mA,
    "POWER_VBAT_MV": u.mV,
    "POWER_VBAT_MA": u.mA,
    "CDH_ANALOG_5V": u.V,
    "CDH_ANALOG_3V3": u.V,
    "CDH_ANALOG_2V5": u.V,
    "CDH_ANALOG_1V8": u.V,
    "TEMPERATURE_ARM": u.deg_C,
    "CDH_ANALOG_VBAT": u.V,
    "TEMPERATURE_ADC": u.deg_C,
    "SENSOR_DIODE1_TEMPERATURE": u.deg_C,
    "SENSOR_DIODE2_TEMPERATURE": u.deg_C,
    "SENSOR_BOARD_TEMPERATURE": u.deg_C,
    "SPS1_X": u.arcsec,
    "SPS1_Y": u.arcsec,
    "SPS2_X": u.arcsec,
    "SPS2_Y": u.arcsec,
    "TLM_INTEG_TIME": u.ms,
}

def sps_level0_ingest_tlm(input_file: str, outformat: str="ecsv")->None:# -> list[NDCube]:
    """Ingest a SPS telemetry file.

    This function reads in a SPS telemetry file. For now, it writes output to the current directory.

    It does not verify the Fletcher-32 Checksum. If desired, that needs to happen before the input
    file is loaded because the LinearConverter changes the file.

    It should create a database entry for the telemetry file with relevant information.
    See the SOC Pipeline Interfaces document for a description of what goes in the tlm_files table.

    """
    if outformat not in ["ecsv", "fits"]:
        raise RuntimeError("if given, outformat must be 'ecsv' or 'fits'")

    # create a new entry in the tlm_files DB table, with what info we have for now
    with get_database_session() as session:
        tlm_db_entry = TLMFile(
            file_name = input_file,
            file_type = Path(input_file).suffix[1:],
            file_version = 0,
            instrument = "SPS",
            last_attempt = Time.now().tai,
        )
        session.add(tlm_db_entry)

        with log.log_to_list(filter_level="ERROR") as error_log_list:
            result = sps_packet_definition.load(input_file, include_primary_header=False)

        if len(error_log_list):
            tlm_db_entry.is_used = 0
            tlm_db_entry.last_error_msg = error_log_list[0] #just pick the first one
            session.commit()
            raise TLMProcessingError(f"Error processing TLM {input_file}. ccsdspy returned errors: {error_log_list}")

    filename_time = Time(result["TIME_SEC"][0] #+ result["TIME_SUBSEC"][0]/65536
                         , format="unix_tai")
    filename_timestamp = filename_time.strftime("%Y%m%d_%H%M%S") #add ".%f" if we want fractional seconds later
    output_filename = f"CubIXSS_P0QD_{filename_timestamp}.{outformat}"
    tai_epoch = Time("1970-01-01T00:00:00", scale="tai")
    time_offsets = TimeDelta(
        result["TIME_SEC"],
        result["TIME_SUBSEC"] / 65536.0,
        format="sec",
    )
    times: Time = tai_epoch + time_offsets

    fields_with_units = fields_to_units.keys()

    data = Table()
    data["TIME_TAI"] = times
    for key, value in result.items():
        key_to_use = key
        value_to_use = value
        if key in FIELDS_TO_SKIP:
            continue
        parts = key.split("_")
        if parts[-1] == "CONV": # we added a _CONV to the converted fields above. Remove it.
            key_to_use = "_".join(parts[:-1])
            value_to_use = np.round(value,6)
        data[key_to_use] = value_to_use

        #directly assign the unit to avoid automatic upcasting of int to float
        if key_to_use in fields_with_units:
            data[key_to_use].unit = fields_to_units[key_to_use]

    write_sps_table(data=data,
                    tlm_db_entry=tlm_db_entry,
                    output_filename=output_filename,
                    date_beg = times[0],
                    date_end = times[-1],
                    )

def write_sps_table(data: Table,
                    tlm_db_entry: TLMFile,
                    output_filename: str,
                    date_beg: Time,
                    date_end: Time,
                    ) -> None:
    """Write the SPS table to disk."""
    with get_database_session() as session:
        try:
            data.write(output_filename, overwrite=True)
            date_created = Time.now().tai
        except PermissionError as e:
            tlm_db_entry.is_used = 0 #since we do this twice, maybe restructure the code or have a function do this
            tlm_db_entry.last_error_msg = e
            session.commit()
            raise RuntimeError("Permission denied when trying to write SPS table to the destination") from e
        except (OSError, ValueError, TypeError) as e:
            tlm_db_entry.is_used = 0
            tlm_db_entry.last_error_msg = e
            session.commit()
            raise RuntimeError("Failed to write SPS L0 table") from e
        else:
            tlm_db_entry.is_used = 1
            date_obs = 0.5*(date_end - date_beg) + date_beg
            file_db_entry = File(
                instrument = "P",
                level = 0,
                file_type = "QD",
                file_version = 0,
                software_version = "0.0.1", # @d-lamb FIX
                date_created = date_created,
                date_obs = date_obs,
                date_beg = date_beg,
                date_end = date_end,
                processing_flow = 1, # @d-lamb FIX
            )
            session.add(file_db_entry)
            session.commit()

