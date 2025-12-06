from pathlib import Path
from typing import List, Dict, Any

def extract_tables(pdf_path: Path, page_numbers: List[int]) -> List[Dict[str, Any]]:
    """
    Extracts tables using Camelot or Tabula.
    Can accept hints from previous stages (e.g. bounding boxes).
    """
    # Loop pages
    # Camelot call
    # Validation (row count, empty cells)
    pass
