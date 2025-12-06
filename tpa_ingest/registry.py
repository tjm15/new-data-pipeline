from pathlib import Path
from sqlmodel import Session
from .models import Document

def register_document(source_path: Path, lpa_code: str, document_type: str, slug: str, session: Session) -> Document:
    """
    Registers a new document in the database.
    """
    # Check if exists
    # Create new Document record
    # Return Document
    pass
