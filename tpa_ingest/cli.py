import typer
from pathlib import Path
from typing import Optional

app = typer.Typer()

@app.command()
def register(
    path: Path,
    lpa: str = typer.Option(..., help="LPA code e.g. RCH"),
    type: str = typer.Option(..., help="Document type e.g. local_plan"),
    slug: str = typer.Option(..., help="Unique slug for the document")
):
    """
    Register a PDF file into the system.
    """
    from .database import engine, create_db_and_tables
    from .registry import register_document
    from sqlmodel import Session

    # Ensure tables exist
    create_db_and_tables()

    print(f"Registering {path} for LPA {lpa}")
    
    with Session(engine) as session:
        doc = register_document(path, lpa, type, slug, session)
        print(f"Successfully registered document: {doc.id} ({doc.slug})")

@app.command()
def ingest(
    path: Path,
    lpa: str = typer.Option(..., help="LPA code"),
    type: str = typer.Option(..., help="Document type"),
    slug: str = typer.Option(..., help="Unique slug")
):
    """
    One-shot ingest: Register -> Classify -> Extract -> Normalize -> Chunk
    """
    print(f"Ingesting {path}")
    # 1. Register
    # 2. Classify
    # 3. Extract (Primary/Fallback)
    # 4. Tables & Images
    # 5. Normalize
    # 6. Chunk

if __name__ == "__main__":
    app()
