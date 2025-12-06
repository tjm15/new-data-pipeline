from typing import Optional, List, Dict, Any
from uuid import UUID, uuid4
from datetime import datetime
from sqlmodel import Field, SQLModel, Relationship
from sqlalchemy import Column, JSON
from pgvector.sqlalchemy import Vector

class Document(SQLModel, table=True):
    __tablename__ = "documents"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    slug: str = Field(index=True, unique=True)
    lpa_code: str = Field(index=True)
    title: str
    document_type: str = Field(index=True) # local_plan, evidence_base, etc.
    source_path: str
    status: str = Field(default="registered") # registered, parsed, failed
    metadata: Dict[str, Any] = Field(default={}, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)

    sections: List["DocumentSection"] = Relationship(back_populates="document")
    blocks: List["DocumentBlock"] = Relationship(back_populates="document")
    tables: List["DocumentTable"] = Relationship(back_populates="document")
    figures: List["DocumentFigure"] = Relationship(back_populates="document")
    chunks: List["DocumentChunk"] = Relationship(back_populates="document")


class DocumentSection(SQLModel, table=True):
    __tablename__ = "document_sections"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    document_id: UUID = Field(foreign_key="documents.id")
    parent_id: Optional[UUID] = Field(default=None, foreign_key="document_sections.id")
    level: int 
    label: Optional[str] = None
    title: Optional[str] = None
    page_start: Optional[int] = None
    page_end: Optional[int] = None
    order_index: int
    layout_metadata: Dict[str, Any] = Field(default={}, sa_column=Column(JSON))

    document: Document = Relationship(back_populates="sections")
    # parent: Optional["DocumentSection"] = Relationship(back_populates="children", sa_relationship_kwargs=dict(remote_side="DocumentSection.id"))
    # children: List["DocumentSection"] = Relationship(back_populates="parent")


class DocumentTable(SQLModel, table=True):
    __tablename__ = "document_tables"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    document_id: UUID = Field(foreign_key="documents.id")
    section_id: Optional[UUID] = Field(default=None, foreign_key="document_sections.id")
    caption: Optional[str] = None
    page: int
    bbox: Dict[str, Any] = Field(default={}, sa_column=Column(JSON))
    n_rows: int
    n_cols: int
    data: Dict[str, Any] = Field(default={}, sa_column=Column(JSON))
    source: str # marker, camelot, tabula

    document: Document = Relationship(back_populates="tables")


class DocumentFigure(SQLModel, table=True):
    __tablename__ = "document_figures"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    document_id: UUID = Field(foreign_key="documents.id")
    section_id: Optional[UUID] = Field(default=None, foreign_key="document_sections.id")
    page: int
    bbox: Dict[str, Any] = Field(default={}, sa_column=Column(JSON))
    image_path: str
    caption: Optional[str] = None
    figure_type: str # map, diagram, photo, unknown

    document: Document = Relationship(back_populates="figures")


class DocumentBlock(SQLModel, table=True):
    __tablename__ = "document_blocks"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    document_id: UUID = Field(foreign_key="documents.id")
    section_id: Optional[UUID] = Field(default=None, foreign_key="document_sections.id")
    
    block_type: str # paragraph, list, table, figure, caption, header, footer, footnote
    page: int
    bbox: Dict[str, Any] = Field(default={}, sa_column=Column(JSON))
    text: Optional[str] = None
    
    table_id: Optional[UUID] = Field(default=None, foreign_key="document_tables.id")
    figure_id: Optional[UUID] = Field(default=None, foreign_key="document_figures.id")
    
    raw_extractor_payload: Dict[str, Any] = Field(default={}, sa_column=Column(JSON))

    document: Document = Relationship(back_populates="blocks")


class DocumentChunk(SQLModel, table=True):
    __tablename__ = "document_chunks"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    document_id: UUID = Field(foreign_key="documents.id")
    section_id: Optional[UUID] = Field(default=None, foreign_key="document_sections.id")
    
    chunk_type: str # text, table, caption, hybrid
    text: str
    token_count: int
    order_index: int
    source_block_ids: List[UUID] = Field(default=[], sa_column=Column(JSON)) # Storing as JSON list of UUIDs
    metadata: Dict[str, Any] = Field(default={}, sa_column=Column(JSON))

    document: Document = Relationship(back_populates="chunks")
    embeddings: List["ChunkEmbedding"] = Relationship(back_populates="chunk")


class ChunkEmbedding(SQLModel, table=True):
    __tablename__ = "chunk_embeddings"
    
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    chunk_id: UUID = Field(foreign_key="document_chunks.id")
    embedding: List[float] = Field(sa_column=Column(Vector(1536))) # Assuming 1536 dim for now
    model: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

    chunk: DocumentChunk = Relationship(back_populates="embeddings")
