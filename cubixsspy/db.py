"""Handles database interactions."""
from prefect_sqlalchemy import SqlAlchemyConnector
from sqlalchemy import TEXT, Column, DateTime, Integer, String, Text
from sqlalchemy.orm import Session, declarative_base

Base = declarative_base()


def get_database_session() -> Session:
    """Create a session to connect to the MariaDB database."""
    credentials = SqlAlchemyConnector.load("cubixsspy-mariadb-creds")
    engine = credentials.get_engine()
    return Session(engine)


class File(Base):
    """File database entry."""

    __tablename__ = "files"
    file_id = Column(Integer, primary_key=True, autoincrement=True)
    level = Column(Integer, nullable=False)
    file_type = Column(String(4), nullable=False)
    file_version = Column(String(16), nullable=False)
    software_version = Column(String(16), nullable=False)
    date_created = Column(DateTime, nullable=True)
    date_obs = Column(DateTime, nullable=False)
    date_beg = Column(DateTime, nullable=True)
    date_end = Column(DateTime, nullable=True)
    processing_flow = Column(Integer, nullable=True)
    state = Column(String(16), nullable=False, index=True)
    num_attempts = Column(Integer, nullable=False, default=0)
    last_attempt = Column(DateTime, nullable=True)
    error = Column(Text, nullable=True)
    path = Column(String(512), nullable=False, unique=True)

class FileRelationship(Base):
    """File relationship entry."""

    __tablename__ = "relationships"
    relationship_id = Column(Integer, primary_key=True)
    parent = Column(Integer, nullable=False)
    child = Column(Integer, nullable=False)


class Flow(Base):
    """Flow database entry."""

    __tablename__ = "flows"
    flow_id = Column(Integer, primary_key=True)
    flow_level = Column(Integer, nullable=False)
    flow_type = Column(String(64), nullable=False)
    flow_run_name = Column(String(64), nullable=True)
    flow_run_id = Column(String(36), nullable=True)
    state = Column(String(16), nullable=False)
    creation_time = Column(DateTime, nullable=False)
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    priority = Column(Integer, nullable=False)
    call_data = Column(TEXT, nullable=True)
