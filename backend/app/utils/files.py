from pathlib import Path
from typing import Any, Union
import json

def read_json(filename:str) -> Any:
    """Read JSON file and return parsed data."""
    script_dir = Path(__file__).parent
    json_path = script_dir / filename
    p = Path(json_path)
    if not p.exists():
        raise FileNotFoundError(f"JSON file not found: {p}")
    try:
        with p.open("r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in {p}: {e}") from e
