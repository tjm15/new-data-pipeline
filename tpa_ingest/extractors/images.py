from pathlib import Path
from typing import List, Dict, Any

def extract_images(pdf_path: Path, output_dir: Path) -> List[Dict[str, Any]]:
    """
    Extracts images using pdfimages/pikepdf.
    Links them to layout regions if possible.
    """
    # 1. Extract raw images
    # 2. Tag metadta (page, bbox if known)
    # 3. Simple classification (map vs diagram)
    pass
