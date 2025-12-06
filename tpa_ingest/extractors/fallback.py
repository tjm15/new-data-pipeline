from pathlib import Path
from typing import Dict, Any, List

def extract_with_fallback(pdf_path: Path) -> List[Dict[str, Any]]:
    """
    Runs the fallback pipeline:
    1. pdfplumber for text/geometry
    2. layoutparser for region segmentation
    3. OCR if needed
    
    Returns a list of block dicts (rough schema).
    """
    # per page loop
    # layoutparser model inference
    # pdfplumber text extraction
    # block association
    pass
