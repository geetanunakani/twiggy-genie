import json
from pathlib import Path


def read_records(path: Path) -> list:
    """Read a JSON array. A broken file aborts the run before any write."""
    with path.open(encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError(f"{path.name} must contain a JSON array")
    return data
