import datetime

from pytest_mock_resources import create_mysql_fixture

from cubixsspy.db import Base, File



"""
"""

def session_fn(session):
    sass_l0_file = File(
        file_id = 1,
        level = 0,
        file_type = "AA",
        file_version = "0",
        software_version = "0",
#        date_created = ,
        date_obs = datetime(2026, 7, 15, 0, 0, 1),
#        date_beg = ,
#        date_end = ,
#        processing_flow = ,
    )
    session.add(sass_l0_file)

db = create_mysql_fixture(Base, session_fn, session=True)
