import yaml
import os
from pathlib import Path
from typing import Dict, Any

class Config:
    def __init__(self, config_path: str = "pipeline_config.yaml"):
        self.config_path = config_path
        self._config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        path = Path(self.config_path)
        if not path.exists():
            # Fallback to looking in root if running from module
            root_path = Path(__file__).parent.parent / "pipeline_config.yaml"
            if root_path.exists():
                path = root_path
            else:
                return {} # Return empty or raise error?
        
        with open(path, "r") as f:
            return yaml.safe_load(f)

    @property
    def database_url(self) -> str:
        return os.getenv("DATABASE_URL", self._config.get("database", {}).get("url"))

    @property
    def images_dir(self) -> Path:
        return Path(self._config.get("paths", {}).get("images_dir", "images"))

    @property
    def marker_output_dir(self) -> Path:
        return Path(self._config.get("paths", {}).get("marker_output_dir", "marker_output"))

config = Config()
