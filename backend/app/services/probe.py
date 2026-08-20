"""ffprobe wrapper: extract duration / resolution / rotation / audio presence."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

from ..config import FFPROBE


class ProbeError(RuntimeError):
    pass


def _run_ffprobe(path: Path) -> Dict[str, Any]:
    cmd = [
        FFPROBE, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True)
    except FileNotFoundError as e:
        raise ProbeError(f"ffprobe not found ({FFPROBE}); install FFmpeg") from e
    except subprocess.CalledProcessError as e:
        raise ProbeError(f"ffprobe failed: {e.stderr.strip()}") from e
    return json.loads(out.stdout or "{}")


def _rotation(video_stream: Dict[str, Any]) -> int:
    """Normalise rotation (0/90/180/270) from tags or displaymatrix side data."""
    tags = video_stream.get("tags", {}) or {}
    if "rotate" in tags:
        try:
            return int(tags["rotate"]) % 360
        except (TypeError, ValueError):
            pass
    for sd in video_stream.get("side_data_list", []) or []:
        if "rotation" in sd:
            try:
                return int(round(float(sd["rotation"]))) % 360
            except (TypeError, ValueError):
                pass
    return 0


def probe_media(path: Path, kind: str) -> Dict[str, Any]:
    """Return {duration, width, height, rotation, has_audio} for a media file.

    ``kind`` is 'video' | 'image' | 'audio' (from the file extension).
    """
    info = _run_ffprobe(path)
    streams = info.get("streams", [])
    fmt = info.get("format", {})

    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)

    width = int(video["width"]) if video and video.get("width") else 0
    height = int(video["height"]) if video and video.get("height") else 0
    rotation = _rotation(video) if video else 0
    # a 90/270 rotation swaps the effective display dimensions
    if rotation in (90, 270):
        width, height = height, width

    duration: Optional[float] = None
    if kind != "image":
        raw = fmt.get("duration") or (video or {}).get("duration") or (audio or {}).get("duration")
        try:
            duration = float(raw) if raw is not None else None
        except (TypeError, ValueError):
            duration = None

    return {
        "duration": duration,
        "width": width,
        "height": height,
        "rotation": rotation,
        "has_audio": audio is not None,
    }


def audio_duration(path: Path) -> float:
    """Convenience: duration in seconds for an audio (or any) file."""
    info = _run_ffprobe(path)
    raw = (info.get("format", {}) or {}).get("duration")
    try:
        return float(raw)
    except (TypeError, ValueError):
        return 0.0
