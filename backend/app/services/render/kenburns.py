"""Build FFmpeg ``zoompan`` expressions for a segment's Ken Burns pan/zoom.

The Segment's ``ken_burns`` rects are normalized (x, y, w, h) within the already
9:16-cropped frame, so ``zoom = 1/w`` and the top-left maps directly to input
pixels. We interpolate linearly from ``from_rect`` to ``to_rect`` over the clip's
frames using zoompan's ``on`` (output frame index).
"""

from __future__ import annotations

from typing import Tuple

from ...core.models import KenBurns


def zoompan_expressions(kb: KenBurns, frames: int) -> Tuple[str, str, str]:
    den = max(frames - 1, 1)
    fx, fy, fw, _ = kb.from_rect
    tx, ty, tw, _ = kb.to_rect

    def lerp(a: float, b: float) -> str:
        return f"({a:.6f}+({b - a:.6f})*on/{den})"

    z = f"1/{lerp(fw, tw)}"
    x = f"{lerp(fx, tx)}*iw"
    y = f"{lerp(fy, ty)}*ih"
    return z, x, y
