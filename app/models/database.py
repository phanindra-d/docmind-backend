# Database configuration and session management

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database URL from environment
DATABASE_URL = os.getenv("DATABASE_URL")

# Create SQLAlchemy engine
# pool_pre_ping=True: Verify connections before using (handle disconnects)
# pool_size=5: Connection pool size (5 connections)
# max_overflow=10: Max connections beyond pool_size (total 15)
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    echo=False  # Set True for SQL query logging (development)
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    Dependency for FastAPI endpoints.

    Provides database session with automatic cleanup.

    Usage:
        @app.get("/items")
        def get_items(db: Session = Depends(get_db)):
            return db.query(Item).all()
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    """
    Create all tables in database.

    Called on application startup.
    """
    Base.metadata.create_all(bind=engine)


def drop_tables():
    """
    Drop all tables (careful - deletes all data!).

    Used for testing or database reset.
    """
    Base.metadata.drop_all(bind=engine)
