"""Minimal JSON-on-disk project persistence (MVP)."""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from ..config import PROJECT_DIR, ensure_dirs


def save_project(project_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    ensure_dirs()
    path = PROJECT_DIR / f"{project_id}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def load_project(project_id: str) -> Optional[Dict[str, Any]]:
    path = PROJECT_DIR / f"{project_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
