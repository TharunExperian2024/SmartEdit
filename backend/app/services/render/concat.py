"""Concatenate normalized segment clips and mux the selected music region."""

from __future__ import annotations

from pathlib import Path
from typing import List

from ...config import FFMPEG
from ...core.models import AudioSelection


def write_concat_list(segment_files: List[Path], list_path: Path) -> Path:
    lines = []
    for f in segment_files:
        # single-quote escaping per ffmpeg concat demuxer rules
        safe = str(f).replace("'", "'\\''")
        lines.append(f"file '{safe}'")
    list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return list_path


def build_concat_cmd(
    list_path: Path, music_src: Path, audio: AudioSelection, out: Path
) -> List[str]:
    dur = max(audio.end - audio.start, 0.0)
    return [
        FFMPEG, "-y",
        "-f", "concat", "-safe", "0", "-i", str(list_path),
        "-ss", f"{audio.start:.4f}", "-t", f"{dur:.4f}", "-i", str(music_src),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", str(out),
    ]
