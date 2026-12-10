from pathlib import Path

import ccsdspy

from cubixsspy.sps.level0 import sps_level0_ingest_tlm, sps_packet_definition

TEST_DIR = Path(__file__).parent
packet_file = TEST_DIR / "test_data" / "SPS_DATA.bin"

def test_validate_file():
    packet_count, missing_bytes = ccsdspy.utils.count_packets(packet_file,return_missing_bytes=True)
    assert(missing_bytes==0)
    validate_results = ccsdspy.utils.validate(packet_file,valid_apids=[0x74])

    # validation on large files currently fails due to https://github.com/CCSDSPy/ccsdspy/issues/170 but this one is OK
    assert(len(validate_results)==0)
    # now read the file using the packet definition
    result = sps_packet_definition.load(packet_file, include_primary_header=True)

    assert(len(result["TIME_SEC"])==packet_count)


def test_sps_level0_ingest_tlm():
    sps_level0_ingest_tlm(packet_file, outformat=None)
    sps_level0_ingest_tlm(packet_file, outformat="fits")
