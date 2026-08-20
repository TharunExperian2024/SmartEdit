"""Runtime configuration and on-disk layout for the BeatCut backend."""

from __future__ import annotations

import os
from pathlib import Path

# --- output format ----------------------------------------------------------
OUTPUT_WIDTH = 1080
OUTPUT_HEIGHT = 1920
OUTPUT_FPS = 30

# --- external tools (override via env if not on PATH) -----------------------
FFMPEG = os.environ.get("BEATCUT_FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("BEATCUT_FFPROBE", "ffprobe")

# --- storage layout ---------------------------------------------------------
DATA_DIR = Path(os.environ.get("BEATCUT_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
MEDIA_DIR = DATA_DIR / "media"
THUMB_DIR = DATA_DIR / "thumbs"
RENDER_DIR = DATA_DIR / "renders"
PROJECT_DIR = DATA_DIR / "projects"
TMP_DIR = DATA_DIR / "tmp"

# --- accepted uploads -------------------------------------------------------
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".bmp"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}

# --- misc -------------------------------------------------------------------
CORS_ORIGINS = os.environ.get("BEATCUT_CORS", "http://localhost:5173").split(",")


def ensure_dirs() -> None:
    for d in (MEDIA_DIR, THUMB_DIR, RENDER_DIR, PROJECT_DIR, TMP_DIR):
        d.mkdir(parents=True, exist_ok=True)


def kind_for_ext(ext: str) -> str | None:
    ext = ext.lower()
    if ext in VIDEO_EXTS:
        return "video"
    if ext in IMAGE_EXTS:
        return "image"
    if ext in AUDIO_EXTS:
        return "audio"
    return None
