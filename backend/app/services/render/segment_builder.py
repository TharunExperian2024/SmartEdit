"""Build the FFmpeg command for a single normalized 9:16 segment clip.

Every segment is encoded to identical codec / fps / pixel-format / resolution so
the concat demuxer can stream-copy them together (mismatch is the classic concat
failure). Video source audio is dropped (``-an``); the music is muxed later.
"""

from __future__ import annotations

from pathlib import Path
from typing import List

from ...config import FFMPEG, OUTPUT_FPS, OUTPUT_HEIGHT, OUTPUT_WIDTH
from ...core.models import GAP_HOLD, KIND_IMAGE, Segment
from .kenburns import zoompan_expressions

# shared encode params -> guarantees concat-copy compatibility
_ENCODE = [
    "-an", "-r", str(OUTPUT_FPS),
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
    "-pix_fmt", "yuv420p", "-vsync", "cfr",
]


def _crop_or_fit(crop: str) -> str:
    w, h = OUTPUT_WIDTH, OUTPUT_HEIGHT
    if crop == "fit":
        return (
            f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black"
        )
    return f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"


def _video_cmd(seg: Segment, src: Path, out: Path) -> List[str]:
    span_dur = seg.duration
    src_in = seg.source_in or 0.0
    src_out = seg.source_out if seg.source_out is not None else src_in + span_dur
    available = max(src_out - src_in, 1.0 / OUTPUT_FPS)
    speed_mult = 1.0 / seg.playback_rate if seg.playback_rate else 1.0

    filters = [
        _crop_or_fit(seg.crop),
        f"setpts={speed_mult:.6f}*(PTS-STARTPTS)",
        f"fps={OUTPUT_FPS}",
    ]
    if seg.gap_fill == GAP_HOLD:
        deficit = max(span_dur - available, 0.0)
        if deficit > 1e-3:
            filters.append(f"tpad=stop_mode=clone:stop_duration={deficit:.4f}")

    return [
        FFMPEG, "-y",
        "-ss", f"{src_in:.4f}", "-i", str(src), "-t", f"{available:.4f}",
        "-vf", ",".join(filters), *_ENCODE, str(out),
    ]


def _image_cmd(seg: Segment, src: Path, out: Path) -> List[str]:
    dur = seg.duration
    frames = max(1, round(dur * OUTPUT_FPS))

    if seg.ken_burns is not None:
        ss_w, ss_h = OUTPUT_WIDTH * 2, OUTPUT_HEIGHT * 2  # supersample for crisp zoom
        z, x, y = zoompan_expressions(seg.ken_burns, frames)
        vf = (
            f"scale={ss_w}:{ss_h}:force_original_aspect_ratio=increase,crop={ss_w}:{ss_h},"
            f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={OUTPUT_WIDTH}x{OUTPUT_HEIGHT}:fps={OUTPUT_FPS}"
        )
        return [
            FFMPEG, "-y", "-loop", "1", "-i", str(src),
            "-vf", vf, "-frames:v", str(frames), *_ENCODE, str(out),
        ]

    vf = f"{_crop_or_fit(seg.crop)},fps={OUTPUT_FPS}"
    return [
        FFMPEG, "-y", "-loop", "1", "-t", f"{dur:.4f}", "-i", str(src),
        "-vf", vf, *_ENCODE, str(out),
    ]


def build_segment_cmd(seg: Segment, src: Path, out: Path) -> List[str]:
    if seg.source_kind == KIND_IMAGE:
        return _image_cmd(seg, src, out)
    return _video_cmd(seg, src, out)
