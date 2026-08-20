"""The arranger: turns a beat grid + media + settings into an EDL.

Pure and deterministic — identical ``(media, grid, pace, flow, seed)`` inputs
always produce a byte-identical EDL. No third-party dependencies so it can be
unit-tested without the rest of the stack (see ``backend/tests/test_arranger.py``).

Pipeline:
  1. Derive *spans* from the beat grid and the pace. Each span is one gap between
     two cut points; every internal cut lands exactly on a beat.
  2. Order the media pool according to the flow setting (using optional color
     groups as hints, never hard rules).
  3. Walk the spans, filling each with the next media from the (cycling) pool.
     Long video clips advance a per-clip source cursor, so successive appearances
     continue where they left off — naturally scattering a clip's slices across
     the timeline. Clips shorter than their span are gap-filled.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .models import (
    EDL,
    AudioSelection,
    BeatGrid,
    KenBurns,
    Media,
    PaceSetting,
    Segment,
    CROP_CENTER,
    FLOW_RANDOM,
    FLOW_STEADY,
    FLOW_SURPRISE,
    GAP_HOLD,
    GAP_STRETCH,
    KIND_IMAGE,
    KIND_VIDEO,
    NEUTRAL_GROUP,
    ROLE_NEUTRAL,
    ROLE_REGULAR,
    ROLE_SURPRISE,
)
from .rng import Rng

EPS = 1e-6
MIN_SPAN = 0.08          # seconds; avoids sub-frame sliver segments
STRETCH_MAX_DEFICIT = 0.15   # up to 15% short -> slow-mo stretch (least noticeable)
HOLD_MAX_DEFICIT = 0.40      # up to 40% short -> freeze last frame; beyond -> also hold
KENBURNS_PROB = 0.8
STEADY_SWITCH_PROB = 0.15
SURPRISE_SWITCH_PROB = 0.7


# ---------------------------------------------------------------------------
# Spans
# ---------------------------------------------------------------------------

@dataclass
class _Span:
    start_out: float   # output-relative seconds (0 == region start)
    end_out: float
    beat_index: int
    span_beats: int


def _selected_cuts(grid: BeatGrid, pace: PaceSetting) -> List[Tuple[float, int, int]]:
    """Return (absolute_time, beat_index, span_beats) for each chosen cut point."""
    beats = grid.beats
    if not beats:
        return []
    if pace.mode == "everyBar":
        idxs = list(grid.downbeat_indices) or list(range(0, len(beats), grid.beats_per_bar))
        return [(beats[i], i, grid.beats_per_bar) for i in idxs]
    if pace.mode == "subdivide":
        div = max(1, pace.div)
        out: List[Tuple[float, int, int]] = []
        for i in range(len(beats) - 1):
            gap = beats[i + 1] - beats[i]
            for k in range(div):
                out.append((beats[i] + gap * (k / div), i, 1))
        out.append((beats[-1], len(beats) - 1, 1))
        return out
    # everyNBeats (default)
    n = max(1, pace.n)
    idxs = list(range(0, len(beats), n))
    return [(beats[i], i, n) for i in idxs]


def _build_spans(grid: BeatGrid, pace: PaceSetting) -> List[_Span]:
    """Cut points -> contiguous spans covering the whole region.

    Leading/trailing partial spans (region edge to first/last beat) are merged
    into their neighbour when shorter than ``MIN_SPAN`` so we never emit slivers.
    """
    rs, re = grid.region_start, grid.region_end
    cuts = [(t, bi, sb) for (t, bi, sb) in _selected_cuts(grid, pace) if rs + MIN_SPAN < t < re]

    spans: List[_Span] = []
    cur_t = rs
    cur_idx = 0
    cur_sb = pace.n if pace.mode == "everyNBeats" else 1
    for (t, bi, sb) in cuts:
        if t - cur_t >= MIN_SPAN:
            spans.append(_Span(cur_t - rs, t - rs, cur_idx, cur_sb))
            cur_t, cur_idx, cur_sb = t, bi, sb
    # tail
    if not spans or re - cur_t >= MIN_SPAN:
        spans.append(_Span(cur_t - rs, re - rs, cur_idx, cur_sb))
    else:
        last = spans[-1]
        spans[-1] = _Span(last.start_out, re - rs, last.beat_index, last.span_beats)
    return spans


# ---------------------------------------------------------------------------
# Flow / pool ordering
# ---------------------------------------------------------------------------

def _order_pool(media: List[Media], flow: str, rng: Rng) -> List[Tuple[Media, str]]:
    """Return media in play order, each tagged with a flow role."""
    has_colors = any(m.color_tag for m in media)
    if flow == FLOW_RANDOM or not has_colors:
        return [(m, ROLE_NEUTRAL) for m in rng.shuffle(media)]

    groups: Dict[str, List[Media]] = {}
    for m in media:
        groups.setdefault(m.color_tag or NEUTRAL_GROUP, []).append(m)
    # deterministic group iteration + shuffle within group
    queues: Dict[str, List[Media]] = {k: rng.shuffle(groups[k]) for k in sorted(groups.keys())}

    switch_prob = STEADY_SWITCH_PROB if flow == FLOW_STEADY else SURPRISE_SWITCH_PROB
    mark_surprise = flow == FLOW_SURPRISE

    order: List[Tuple[Media, str]] = []
    keys = list(queues.keys())
    available = [k for k in keys if queues[k]]
    current = rng.pick(available)
    prev_key: Optional[str] = None
    while any(queues.values()):
        available = [k for k in keys if queues[k]]
        switched = False
        if current not in available:
            current = rng.pick(available)
            switched = True
        elif len(available) > 1 and rng.chance(switch_prob):
            current = rng.pick([k for k in available if k != current])
            switched = True
        m = queues[current].pop(0)
        if current == NEUTRAL_GROUP:
            role = ROLE_NEUTRAL
        elif mark_surprise and switched and prev_key is not None and current != prev_key:
            role = ROLE_SURPRISE
        else:
            role = ROLE_REGULAR
        order.append((m, role))
        prev_key = current
    return order


def _pick_next(
    pool: List[Tuple[Media, str]], pi: int, avoid_id: Optional[str]
) -> Tuple[Media, str, int]:
    """Take the next pool item (cycling), skipping ``avoid_id`` to prevent
    back-to-back repeats. Falls back to the item if every candidate matches
    (i.e. a single-media pool)."""
    n = len(pool)
    for step in range(n):
        idx = (pi + step) % n
        media, role = pool[idx]
        if media.id != avoid_id:
            return media, role, (idx + 1) % n
    media, role = pool[pi % n]
    return media, role, (pi + 1) % n


# ---------------------------------------------------------------------------
# Segment construction
# ---------------------------------------------------------------------------

def _maybe_ken_burns(rng: Rng) -> Optional[KenBurns]:
    if not rng.chance(KENBURNS_PROB):
        return None
    zoom = 1.12 + rng.next_float() * 0.13   # 1.12 .. 1.25
    frac = 1.0 / zoom                       # rect keeps the (already 9:16) frame aspect
    max_off = 1.0 - frac
    fx = rng.next_float() * max_off
    fy = rng.next_float() * max_off
    zoomed = (fx, fy, frac, frac)
    full = (0.0, 0.0, 1.0, 1.0)
    if rng.chance(0.5):
        return KenBurns(from_rect=full, to_rect=zoomed)      # zoom in
    return KenBurns(from_rect=zoomed, to_rect=full)          # zoom out


def _fill_short(
    m: Media, start_src: float, available: float, span_dur: float,
    role: str, crop: str, seg_id: str, span: _Span,
) -> Segment:
    """Video clip shorter than its span -> choose a gap-fill strategy."""
    if available <= EPS:
        start_src = 0.0
        available = min(m.duration or span_dur, span_dur)
    deficit_ratio = (span_dur - available) / span_dur if span_dur > 0 else 0.0

    if deficit_ratio <= STRETCH_MAX_DEFICIT:
        rate = max(available / span_dur, EPS)   # <1 -> slower playback fills the span
        gap = GAP_STRETCH
    else:
        # hold/freeze last frame for the remainder (covers medium and large deficits;
        # 'pullNext' is intentionally avoided in the MVP to preserve strict beat-lock)
        rate = 1.0
        gap = GAP_HOLD
    return Segment(
        id=seg_id, media_id=m.id, source_kind=KIND_VIDEO,
        source_in=start_src, source_out=start_src + available,
        timeline_start=span.start_out, timeline_end=span.end_out,
        beat_index=span.beat_index, span_beats=span.span_beats,
        gap_fill=gap, playback_rate=rate, crop=crop,
        ken_burns=None, color_tag=m.color_tag, flow_role=role,
    )


def _make_segment(
    m: Media, role: str, span: _Span, cursors: Dict[str, float],
    rng: Rng, crop: str, seg_id: str,
) -> Segment:
    span_dur = span.end_out - span.start_out
    if m.kind == KIND_IMAGE:
        return Segment(
            id=seg_id, media_id=m.id, source_kind=KIND_IMAGE,
            source_in=None, source_out=None,
            timeline_start=span.start_out, timeline_end=span.end_out,
            beat_index=span.beat_index, span_beats=span.span_beats,
            gap_fill=None, playback_rate=1.0, crop=crop,
            ken_burns=_maybe_ken_burns(rng), color_tag=m.color_tag, flow_role=role,
        )

    # video
    start_src = cursors.get(m.id, 0.0)
    total = m.duration if m.duration is not None else span_dur
    available = total - start_src
    if available >= span_dur - EPS:
        out_src = start_src + span_dur
        new_cursor = out_src
        if new_cursor >= total - EPS:
            new_cursor = 0.0   # exhausted -> wrap/reuse from the top
        cursors[m.id] = new_cursor
        return Segment(
            id=seg_id, media_id=m.id, source_kind=KIND_VIDEO,
            source_in=start_src, source_out=out_src,
            timeline_start=span.start_out, timeline_end=span.end_out,
            beat_index=span.beat_index, span_beats=span.span_beats,
            gap_fill=None, playback_rate=1.0, crop=crop,
            ken_burns=None, color_tag=m.color_tag, flow_role=role,
        )
    seg = _fill_short(m, start_src, available, span_dur, role, crop, seg_id, span)
    cursors[m.id] = 0.0
    return seg


# ---------------------------------------------------------------------------
# Normalisation + public entrypoint
# ---------------------------------------------------------------------------

def normalize_edl(edl: EDL) -> EDL:
    """Sort segments by start and snap them contiguous, repairing float drift.

    Mirrors the frontend ``normalizeEdl`` so auto-arrange and manual edits share
    one invariant: segments are sorted and ``segments[i].end == segments[i+1].start``.
    """
    segs = sorted(edl.segments, key=lambda s: s.timeline_start)
    for i in range(len(segs) - 1):
        segs[i].timeline_end = segs[i + 1].timeline_start
    if segs:
        segs[-1].timeline_end = edl.total_duration
    edl.segments = segs
    return edl


def arrange(
    grid: BeatGrid,
    media: List[Media],
    pace: PaceSetting,
    flow: str,
    seed: int,
    project_id: str,
    audio: AudioSelection,
    crop: str = CROP_CENTER,
) -> EDL:
    rng = Rng(seed)
    spans = _build_spans(grid, pace)
    pool = _order_pool(list(media), flow, rng)

    edl = EDL(project_id=project_id, seed=seed, pace=pace, flow=flow, audio=audio, segments=[])
    if not spans or not pool:
        return edl

    cursors: Dict[str, float] = {}
    last_media_id: Optional[str] = None
    pi = 0
    for i, span in enumerate(spans):
        media_item, role, pi = _pick_next(pool, pi, last_media_id)
        seg = _make_segment(media_item, role, span, cursors, rng, crop, f"seg-{i}")
        edl.segments.append(seg)
        last_media_id = media_item.id

    return normalize_edl(edl)
