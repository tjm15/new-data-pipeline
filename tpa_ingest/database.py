from sqlmodel import create_engine, SQLModel, Session
from .config import config

# Create the database engine
# echo=True enables logging of SQL statements
engine = create_engine(config.database_url, echo=False)

def create_db_and_tables():
    """Create the database tables based on SQLModel metadata."""
    SQLModel.metadata.create_all(engine)

def get_session():
    """Dependency to get a database session."""
    with Session(engine) as session:
        yield session
