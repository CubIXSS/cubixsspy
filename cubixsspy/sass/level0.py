from datetime import UTC, datetime

import ccsdspy
from astropy.wcs import WCS
from ccsdspy import PacketArray, PacketField, converters
from ndcube import NDCube

from cubixsspy.data import load_template_header

sass_packet_definition = ccsdspy.FixedLength([
    PacketField(name="TIME_SEC", data_type="uint", bit_length=32, byte_order="big"),
    PacketField(name="TIME_SUBSEC",   data_type="uint", bit_length=16, byte_order="big"),
    PacketField(name="SECHDR_SPARE",   data_type="uint", bit_length=32,byte_order="little"),
    PacketField(name="DEVICE_ID",   data_type="uint", bit_length=8,byte_order="little"),
    PacketField(name="SASS_SCI_SPARE1",  data_type="uint",  bit_length=8,byte_order="little"),
    PacketField(name="SASS_SCI_SPARE2", data_type="uint", bit_length=16,byte_order="little"),
    PacketField(name="X123_Cmp_Info", data_type="uint", bit_length=16,byte_order="little"),
    PacketField(name="X123_Group_Num", data_type="uint", bit_length=32,byte_order="little"),
    PacketField(name="X123_Group_Len", data_type="uint", bit_length=16,byte_order="little"),
    PacketField(name="X123_Group_Count", data_type="uint", bit_length=16,byte_order="little"),
    PacketArray(
        name="X123_DATA",
        data_type="uint",
        bit_length=8,
        array_shape=(234,),
        array_order="C",
        byte_order="little",
    ),
    PacketField(name="Checksum", data_type="uint", bit_length=32,byte_order="little"),
])

#check if this is correct or if we need a TAI converter
sass_packet_definition.add_converted_field(
    ("TIME_SEC", "TIME_SUBSEC"),
    "Time_Converted",
    converters.DatetimeConverter(
       since=datetime(1970, 1, 1,tzinfo=UTC),
       units=("seconds", "microseconds"),
    ),
)

ALL_ZEROES_FLAG = 0xFFFF
X123_NUM_ENERGY_BINS = 1024
X123_BINS_PER_BYTE = 4
X123_BYTES_PER_MAP = 256

class ChunkError(Exception):
    """Raised when the X123_Group_Count is larger than the X123_Group_Len."""

class DecompressError(Exception):
    """Raised when there is an error in the decompression of SASS data."""


class ReassembleSpectrum:
    """Class to parse SASS' X123 data packets into an energy-bin spectrum."""

    def __init__(self) -> None:
        self._buffers = {}
        self.results = []

    def call(self, packets: list) -> None: # noqa: C901,PLR0912,PLR0915
        """Given a list of SASS X123 data packets, produce spectra.

        Parameters
        ----------
        packets: list
            A list of X123 data packets.

        Returns
        -------
        Nothing. Instead the results are placed into the calling object's 'results' instance variable.
        """
        for packet in packets:
            try:
                group_id = packet["X123_Group_Num"]
                total_chunks = packet["X123_Group_Len"]
                chunk_index = packet["X123_Group_Count"] - 1
                cmp_flag = packet["X123_Cmp_Info"]
                chunk_data = packet["X123_DATA"]

            except KeyError:
                self.results.append([])

            if group_id not in self._buffers:
                self._buffers[group_id] = {
                    "chunks": [None] * total_chunks,
                    "received_count": 0,
                    "cmp_flag": cmp_flag,  # Store flag from first packet
                }

            entry = self._buffers[group_id]

            if 0 <= chunk_index < total_chunks:
                if entry["chunks"][chunk_index] is None:
                    entry["chunks"][chunk_index] = chunk_data
                    entry["received_count"] += 1
                    # Update flag just in case (usually consistent across packets)
                    entry["cmp_flag"] = cmp_flag
            else:
                raise ChunkError(f"Index {chunk_index} out of bounds for total {total_chunks}")

            if entry["received_count"] >= total_chunks:

                # Flatten chunks into one bytes stream
                raw_bytes = []
                for chunk in entry["chunks"]:
                    if chunk is not None:
                        raw_bytes.extend(chunk)

                # Retrieve the flag we stored
                final_flag = entry["cmp_flag"]

                # Clean up memory
                del self._buffers[group_id]

                # --- STEP 3: DECODE / DECOMPRESS ---
                spectrum = []

                # CASE A: ALL ZEROS (Special Flag)
                if final_flag == ALL_ZEROES_FLAG:
                    self.results.append([0] * X123_NUM_ENERGY_BINS)

                # CASE B: RAW DATA (Flag is 0)
                elif final_flag == 0:
                    limit = len(raw_bytes) - (len(raw_bytes) % 3)
                    for i in range(0, limit, 3):
                        b0 = raw_bytes[i]
                        b1 = raw_bytes[i + 1]
                        b2 = raw_bytes[i + 2]
                        val = b0 | (b1 << 8) | (b2 << 16)
                        spectrum.append(val)

                    # Trim padding (force X123_NUM_ENERGY_BINS bins)
                    self.results.append(spectrum[:X123_NUM_ENERGY_BINS])

                # CASE C: COMPRESSED DATA
                else:
                    try:
                        # 1. Parse indices from Flag
                        start_idx = final_flag & 0xFF
                        end_idx = (final_flag >> 8) & 0xFF
                        header_len = end_idx - start_idx + 1

                        # 2. Split Payload into Header Slice and Data Stream
                        if len(raw_bytes) < header_len:
                            self.results.append([])

                        header_slice = raw_bytes[0: header_len]
                        data_stream = raw_bytes[header_len:]

                        # 3. Reconstruct the Full 256-Byte Map
                        # Initialize full map with zeros
                        full_map = [0] * X123_BYTES_PER_MAP
                        # Copy the slice into the correct position
                        for i in range(header_len):
                            if (start_idx + i) < X123_BYTES_PER_MAP:
                                full_map[start_idx + i] = header_slice[i]

                        # 4. Variable Byte Decoding
                        data_ptr = 0
                        stream_len = len(data_stream)

                        # Loop through the map (256 bytes * 4 bins = 1024 bins)
                        for map_byte in full_map:
                            # Process 4 bins per map byte (2 bits each)
                            # Order: LSB first (Bits 0-1, then 2-3, 4-5, 6-7)
                            for i in range(X123_BINS_PER_BYTE):
                                code = (map_byte >> (i * 2)) & 0x03

                                val = 0
                                if code == 0:
                                    val = 0  # 0 Bytes
                                elif code == 1 and data_ptr < stream_len: #what if the AND fails?
                                    val = data_stream[data_ptr]
                                    data_ptr += 1
                                elif code == 2 and data_ptr + 1 < stream_len: #noqa: PLR2004
                                    val = data_stream[data_ptr] | (data_stream[data_ptr + 1] << 8)
                                    data_ptr += 2
                                elif code == 3 and data_ptr + 2 < stream_len: #noqa: PLR2004
                                    val = data_stream[data_ptr] | (data_stream[data_ptr + 1] << 8) | (
                                        data_stream[data_ptr + 2] << 16)
                                    data_ptr += 3

                                spectrum.append(val)

                                # Stop exactly at X123_NUM_ENERGY_BINS to ignore any padding
                                if len(spectrum) >= X123_NUM_ENERGY_BINS:
                                    break

                            if len(spectrum) >= X123_NUM_ENERGY_BINS:
                                break

                        self.results.append(spectrum)

                    except Exception as err:
                        raise DecompressError("Decompression Logic Failed") from err

def sass_level0_ingest_tlm(input_file: str) -> list[NDCube]:
    """Produce a list of SASS spectra from a binary telemetry file.

    Parameters
    ----------
    input_file: str
        Path to file on the local file system, or file-like object

    Returns
    -------
    cubes: list[NDCube]
        A list of NDCubes containing spectra, metadata, and a wcs.
    """
    packets = sass_packet_definition.load(input_file)

    packets = [{k: v[i] for k, v in packets.items()} for i in range(len(packets["X123_Group_Num"]))]

    converter = ReassembleSpectrum()
    converter.call(packets)

    cubes = []
    for i, result in enumerate(converter.results):
#"results" only contains the numeric data for the spectrum, we still need "packets" to get the metadata
        if len(result)!=0:
            product_code = get_sass_prodcode_from_device_id(packets[i]["DEVICE_ID"])
            hdr = load_template_header(product_code=product_code[0])
            hdr["DATE-OBS"] = packets[i]["Time_Converted"].strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]
            hdr["PRODCODE"] = (product_code[0], product_code[1])
            cube = NDCube(data=result, meta=hdr, wcs=get_level0_wcs())
            cubes.append(cube)
    return cubes

def get_level0_wcs()->WCS:
    """Get a SASS Level-0 WCS."""
    wcs_dict = {
        "WCSNAME": "Detector Channel",
# possibly need to def_physical_type() below to make this work: "CTYPE1": "ENER",
# otherwise get errors from wcs that "chan" is a unit of mass (?) not energy
        "NAXIS1": 1024,
        "CDELT1": 1,
        "CUNIT1": ("chan", "detector channel"),
        "CRVAL1": 1,
        "CRPIX1": 1,
    }

    return WCS(wcs_dict, key=" ")

def get_sass_prodcode_from_device_id(device_id: int)->tuple:
    """Given a SASS telemetry device ID, return the product code.

    Parameters
    ----------
    device_id: int
        The device id for a given packet. Must be 0, 1, 2, or 3.

    Returns
    -------
    prodcode: tuple
        The first element of the tuple is the 4-character product code,
        the second element is the comment for the FITS header.
    """
    match device_id:
        case 0:
            return ("S0S1", "Raw spectrum, Polyimide-thin filter")
        case 1:
            return ("S0S2", "Raw spectrum, Polyimide-med filter")
        case 2:
            return ("S0S3", "Raw spectrum, Polyimide-thick filter")
        case 3:
            return ("S0C1", "Raw spectrum, Al filter")
        case _:
            raise ValueError("device_id should be 0, 1, 2 or 3.")
