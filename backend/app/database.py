
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings


# Load the database URL from application settings.
database_url = make_url(settings.DATABASE_URL)

# Explicitly use Psycopg 3 as the PostgreSQL driver.
if database_url.drivername == "postgresql":
    database_url = database_url.set(
        drivername="postgresql+psycopg"
    )


# Create the SQLAlchemy database engine.
engine = create_engine(
    database_url,
    pool_pre_ping=True,
)


# Configure database sessions.
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


def get_db() -> Generator[Session, None, None]:
    """
    Provide a database session to application endpoints.

    The session is automatically closed after use.
    """

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
