import pytest

from cubixsspy.sass.level0 import sass_level0_ingest_tlm


def test_sass_level0_ingest_tlm():
    with pytest.raises(FileNotFoundError):
        sass_level0_ingest_tlm("no_file")
