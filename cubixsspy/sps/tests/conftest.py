import pytest
from pytest_mock_resources import MysqlConfig, create_mysql_fixture
from sqlalchemy.orm import Session

from cubixsspy import db
from cubixsspy.sps import level0

mysql_database = create_mysql_fixture()

"""
pytest_mock_resources looks for the fixture named pmr_mysql_config
and uses it when creating the mysql_database fixture. We change 
the default image from mysql:5.6 (at the time of writing) to mariadb:latest.
"""

@pytest.fixture(scope="session")
def pmr_mysql_config():
    return MysqlConfig(image="mariadb:latest")

@pytest.fixture(autouse=True)
def use_test_database(monkeypatch, mysql_database) -> None:
    """Make db.get_database_session use the temporary test database."""
    db.Base.metadata.create_all(mysql_database)

    monkeypatch.setattr(
        level0,
        "get_database_session",
        lambda: Session(mysql_database),
    )

@pytest.fixture
def test_session(mysql_database):
    return Session(mysql_database)
