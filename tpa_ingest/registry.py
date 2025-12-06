from pathlib import Path
from sqlmodel import Session, select
from .models import Document

def register_document(source_path: Path, lpa_code: str, document_type: str, slug: str, session: Session) -> Document:
    """
    Registers a new document in the database.
    """
    # Check if exists
    statement = select(Document).where(Document.slug == slug)
    existing_doc = session.exec(statement).first()
    
    if existing_doc:
        print(f"Document with slug '{slug}' already exists. Updating path.")
        existing_doc.source_path = str(source_path)
        existing_doc.lpa_code = lpa_code
        existing_doc.document_type = document_type
        session.add(existing_doc)
        session.commit()
        session.refresh(existing_doc)
        return existing_doc

    # Create new Document record
    new_doc = Document(
        slug=slug,
        lpa_code=lpa_code,
        title=source_path.name, # Use filename as tentative title
        document_type=document_type,
        source_path=str(source_path),
        status="registered"
    )
    
    session.add(new_doc)
    session.commit()
    session.refresh(new_doc)
    
    return new_doc
