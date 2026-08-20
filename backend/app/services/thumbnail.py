"""Generate poster thumbnails for uploaded media via FFmpeg."""

from __future__ import annotations

import subprocess
from pathlib import Path

from ..config import FFMPEG, THUMB_DIR

THUMB_WIDTH = 320  # height scales to keep aspect


def generate_thumbnail(src: Path, media_id: str, kind: str) -> Path:
    """Write a jpg poster for ``src`` and return its path.

    For video we grab a frame ~1s in (fallback to first frame); for images we
    just downscale. Never raises fatally — on failure returns the (missing) path
    and the caller degrades to no thumbnail.
    """
    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    out = THUMB_DIR / f"{media_id}.jpg"
    vf = f"scale={THUMB_WIDTH}:-2:force_original_aspect_ratio=decrease"

    if kind == "video":
        cmd = [FFMPEG, "-y", "-ss", "1", "-i", str(src), "-frames:v", "1", "-vf", vf, str(out)]
    else:
        cmd = [FFMPEG, "-y", "-i", str(src), "-frames:v", "1", "-vf", vf, str(out)]

    try:
        subprocess.run(cmd, capture_output=True, text=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        # video seek past end (very short clip) -> retry at t=0
        if kind == "video":
            try:
                subprocess.run(
                    [FFMPEG, "-y", "-i", str(src), "-frames:v", "1", "-vf", vf, str(out)],
                    capture_output=True, text=True, check=True,
                )
            except (subprocess.CalledProcessError, FileNotFoundError):
                pass
    return out
