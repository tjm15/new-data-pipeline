from pathlib import Path
from typing import Dict, Any, Optional

def extract_with_marker(pdf_path: Path, output_dir: Path) -> Optional[Dict[str, Any]]:
    """
    Calls the Marker API or CLI to transform PDF -> JSON/Markdown.
    Returns the parsed JSON payload or None on failure.
    """
    # 1. Call marker
    # 2. Capture output
    # 3. Handle errors
    pass
