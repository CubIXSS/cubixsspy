from pytest_mock_resources import create_mysql_fixture

import cubixsspy.db

db_empty = create_mysql_fixture(cubixsspy.db.Base, session=True)


def test_empty_db_tables(db_empty):
    """verify we can create and access an empty database with all tables"""
    flows = db_empty.query(cubixsspy.db.Flow).all()
    assert len(flows) == 0

    files = db_empty.query(cubixsspy.db.File).all()
    assert len(files) == 0

    relationships = db_empty.query(cubixsspy.db.FileRelationship).all()
    assert len(relationships) == 0
