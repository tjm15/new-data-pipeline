from typing import Dict, Any, List
from .models import Document, DocumentSection, DocumentBlock

def normalize_to_canonical(
    doc_record: Document, 
    marker_data: Dict[str, Any], 
    fallback_blocks: List[Dict[str, Any]],
    tables: List[Dict[str, Any]],
    images: List[Dict[str, Any]]
) -> None:
    """
    Consolidates extractor outputs into the canonical database schema.
    - Builds section tree
    - Associates blocks
    - Links tables/images
    """
    # 1. Build Section Tree
    # 2. Block Association
    pass
