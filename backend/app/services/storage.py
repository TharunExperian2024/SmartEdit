"""On-disk helpers for locating stored media by id."""

from __future__ import annotations

import glob
import uuid
from pathlib import Path
from typing import Optional

from ..config import MEDIA_DIR


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def media_path(media_id: str) -> Optional[Path]:
    """Resolve the original file for a media id (stored as ``{id}{ext}``)."""
    matches = glob.glob(str(MEDIA_DIR / f"{media_id}.*"))
    if not matches:
        return None
    return Path(matches[0])
