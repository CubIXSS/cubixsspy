"""Handles database interactions."""
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from functools import lru_cache

from prefect_sqlalchemy import SqlAlchemyConnector
from sqlalchemy import TEXT, Column, DateTime, Integer, String
from sqlalchemy.orm import Session, declarative_base

Base = declarative_base()

""" def get_database_session() -> Session:
#    Create a session to connect to the MariaDB database.
    credentials = SqlAlchemyConnector.load("cubixsspy-mariadb-creds")
    engine = credentials.get_engine()
    return Session(engine)
 """

@lru_cache
def get_engine() -> Engine:
    """Create an SQLAlchemy databse engine."""
    credentials = SqlAlchemyConnector.load("cubixsspy-mariadb-creds")
    return credentials.get_engine()

@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Create a session factory."""
    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        expire_on_commit=False,
    )

@contextmanager
def get_database_session() -> Generator[Session]:
    """Create a sessions to connect to the MariaDB database."""
    session = get_session_factory()()

    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

class File(Base):
    """File database entry."""

    __tablename__ = "files"
    file_id = Column(Integer, primary_key=True, autoincrement=True)
    instrument = Column(String(1), nullable=False)
    level = Column(Integer, nullable=False)
    file_type = Column(String(2), nullable=False)
    file_version = Column(String(16), nullable=False)
    software_version = Column(String(16), nullable=False)
    date_created = Column(DateTime, nullable=True)
    date_obs = Column(DateTime, nullable=False)
    date_beg = Column(DateTime, nullable=True)
    date_end = Column(DateTime, nullable=True)
    processing_flow = Column(Integer, nullable=True)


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

class TLMFile(Base):
    """Telemetry file database entry."""

    __tablename__ = "tlm_files"
    file_id = Column(Integer, primary_key=True)
    file_name = Column(String(128), nullable=False)
    file_type = Column(String(8), nullable=False)
    file_version = Column(Integer, nullable=False)
    instrument = Column(String(8), nullable=False)
# not sure whether we need this or how we'll get it    time_downlinked = Column(DateTime, nullable=False)
    is_used = Column(Integer, nullable=True)
    last_attempt = Column(DateTime, nullable=True)
    last_error_msg = Column(String, nullable=True)
