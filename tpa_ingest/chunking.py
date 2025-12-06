from typing import List
from .models import Document, DocumentChunk

def chunk_document(document: Document) -> List[DocumentChunk]:
    """
    Creates LLM-facing chunks from a normalized Document.
    - Respects section boundaries
    - Handles tables specifically
    - Updates DocumentChunk table
    """
    # 1. Iterate sections
    # 2. Accumulate blocks into text chunks
    # 3. Handle tables as separate chunks
    pass
