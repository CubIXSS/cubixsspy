import datetime

from pytest_mock_resources import create_mysql_fixture

from cubixsspy.db import Base, File


def test_dummy():
    assert 2/2==1

"""
    file_id = Column(Integer, primary_key=True, autoincrement=True)
    level = Column(Integer, nullable=False)
    file_type = Column(String(2), nullable=False)
    file_version = Column(String(16), nullable=False)
    software_version = Column(String(16), nullable=False)
    date_created = Column(DateTime, nullable=True)
    date_obs = Column(DateTime, nullable=False)
    date_beg = Column(DateTime, nullable=True)
    date_end = Column(DateTime, nullable=True)
    processing_flow = Column(Integer, nullable=True)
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

#db_empty = create_mysql_fixture(Base, session=True) # noqa: ERA001
db = create_mysql_fixture(Base, session_fn, session=True)
#db_out_exists = create_mysql_fixture(Base, session_fn_out_file_already_exists, session=True) # noqa: ERA001
