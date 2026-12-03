"""Database engine, session factory and FastAPI dependency.

Pattern taken from the furniture e-commerce reference project, with a smaller
connection pool (5 + 10 overflow) that is enough for a student project.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

engine = create_engine(
    settings.SQLALCHEMY_DATABASE_URL,
    pool_size=50,             # connections kept open
    max_overflow=10,         # extra connections allowed during busy moments
    pool_recycle=1800,      # replace connections older than 30 minutes
    pool_pre_ping=True,     # tests a connection before using it (avoids "server closed connection")
    connect_args={
        "keepalives": 1,
        "keepalives_idle": 60,
        "keepalives_interval": 10,
        "keepalives_count": 5,
    },
)

# Session factory = creates one database "conversation" per request
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

# Base class that all table models inherit from
Base = declarative_base()


def db_connection():

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
