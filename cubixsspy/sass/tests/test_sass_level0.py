from pathlib import Path

import pytest

from cubixsspy.sass.level0 import sass_level0_ingest_tlm

TEST_DIR = Path(__file__).parent

def test_sass_level0_ingest_tlm():
    with pytest.raises(FileNotFoundError):
        sass_level0_ingest_tlm("no_file")

    sample_file = Path(TEST_DIR) / "test_data" / "sass_compressed_fake_data_2026_02_12.bin"
    assert sample_file.is_file()
    cubes = sass_level0_ingest_tlm(sample_file)
    assert len(cubes)>0

    spectra_max_length = max([len(_.data) for _ in cubes])
    assert spectra_max_length == 1024

    hdr = cubes[100].meta
    assert (hdr["PRODCODE"],hdr.cards["PRODCODE"].comment) == ("S0S1", "Raw spectrum, Polyimide-thin filter")
