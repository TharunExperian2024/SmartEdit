"""Tests for the deterministic arranger core.

Runnable two ways:
  * ``pytest backend/tests`` (once deps are installed), or
  * ``PYTHONHASHSEED=0 python3 backend/tests/test_arranger.py`` (pure stdlib, no deps).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.arranger import arrange  # noqa: E402
from app.core.models import (  # noqa: E402
    AudioSelection,
    BeatGrid,
    Media,
    PaceSetting,
    FLOW_RANDOM,
    FLOW_STEADY,
    FLOW_SURPRISE,
    KIND_IMAGE,
    KIND_VIDEO,
)

EPS = 1e-6


# --- fixtures ---------------------------------------------------------------

def make_grid(n_beats=32, bpm=120.0, start=0.0):
    interval = 60.0 / bpm
    beats = [start + i * interval for i in range(n_beats)]
    downbeats = list(range(0, n_beats, 4))
    return BeatGrid(
        audio_id="song",
        sample_rate=44100,
        tempo_bpm=bpm,
        region_start=start,
        region_end=beats[-1] + interval,
        beats=beats,
        downbeat_indices=downbeats,
        beats_per_bar=4,
        confidence=0.9,
    )


def make_video(mid, duration, color=None):
    return Media(
        id=mid, kind=KIND_VIDEO, filename=f"{mid}.mp4", url=f"/files/{mid}",
        thumb_url=f"/files/{mid}/thumb", duration=duration, width=1920, height=1080,
        rotation=0, has_audio=True, color_tag=color,
    )


def make_image(mid, color=None):
    return Media(
        id=mid, kind=KIND_IMAGE, filename=f"{mid}.jpg", url=f"/files/{mid}",
        thumb_url=f"/files/{mid}/thumb", duration=None, width=3000, height=4000,
        rotation=0, has_audio=False, color_tag=color,
    )


def audio_for(grid):
    return AudioSelection(media_id="song", start=grid.region_start, end=grid.region_end)


def run(grid, media, seed=42, pace=None, flow=FLOW_RANDOM):
    return arrange(
        grid, media, pace or PaceSetting("everyNBeats", n=1), flow, seed,
        "proj-1", audio_for(grid),
    )


# --- tests ------------------------------------------------------------------

def test_determinism_same_seed():
    grid = make_grid()
    media = [make_video("a", 3.0), make_video("b", 10.0), make_image("c")]
    e1 = run(grid, media, seed=7)
    e2 = run(grid, media, seed=7)
    assert e1.to_json() == e2.to_json(), "same seed must produce identical EDL"


def test_different_seed_changes_order():
    grid = make_grid()
    media = [make_video("a", 4.0), make_video("b", 4.0), make_video("c", 4.0), make_video("d", 4.0)]
    order1 = [s.media_id for s in run(grid, media, seed=1).segments]
    order2 = [s.media_id for s in run(grid, media, seed=999).segments]
    assert order1 != order2, "different seeds should (very likely) reorder"


def test_contiguity_and_coverage():
    grid = make_grid()
    media = [make_video("a", 2.0), make_video("b", 6.0)]
    edl = run(grid, media)
    segs = edl.segments
    assert segs, "expected segments"
    assert abs(segs[0].timeline_start) < EPS, "first segment starts at 0"
    assert abs(segs[-1].timeline_end - edl.total_duration) < 1e-4, "last ends at total"
    for i in range(len(segs) - 1):
        assert abs(segs[i].timeline_end - segs[i + 1].timeline_start) < EPS, "contiguous"
        assert segs[i].duration > 0, "positive duration"


def test_no_back_to_back_repeats():
    grid = make_grid(n_beats=48)
    media = [make_video("a", 4.0), make_video("b", 4.0), make_video("c", 4.0)]
    segs = run(grid, media).segments
    for i in range(len(segs) - 1):
        assert segs[i].media_id != segs[i + 1].media_id, "no adjacent repeats with >1 media"


def test_single_media_pool_degrades_gracefully():
    grid = make_grid()
    media = [make_video("solo", 30.0)]
    edl = run(grid, media)  # must not raise or loop forever
    assert all(s.media_id == "solo" for s in edl.segments)


def test_long_clip_sliced_and_scattered():
    grid = make_grid(n_beats=32)
    # 'long' is far longer than any single span; expect multiple, non-overlapping slices
    media = [make_video("long", 60.0), make_video("short", 4.0)]
    segs = [s for s in run(grid, media).segments if s.media_id == "long"]
    assert len(segs) >= 2, "long clip should appear multiple times"
    ins = [s.source_in for s in segs]
    # source cursor advances -> progressive, distinct in-points (until it wraps)
    assert len(set(round(x, 3) for x in ins)) >= 2, "slices should use different source offsets"


def test_short_clip_gap_filled():
    grid = make_grid(bpm=60.0)  # 1s spans; 'tiny' is far shorter than a span
    media = [make_video("tiny", 0.2), make_video("big", 20.0)]
    tiny_segs = [s for s in run(grid, media).segments if s.media_id == "tiny"]
    assert tiny_segs, "tiny clip should be used"
    assert all(s.gap_fill in ("stretch", "hold") for s in tiny_segs), "short clip must gap-fill"


def test_images_have_no_source_times():
    grid = make_grid()
    media = [make_image("img1"), make_video("v", 8.0)]
    img_segs = [s for s in run(grid, media).segments if s.media_id == "img1"]
    assert img_segs, "image should be placed"
    for s in img_segs:
        assert s.source_kind == KIND_IMAGE
        assert s.source_in is None and s.source_out is None


def test_pace_every_bar_uses_fewer_cuts():
    grid = make_grid(n_beats=32)
    media = [make_video("a", 20.0), make_video("b", 20.0)]
    every_beat = run(grid, media, pace=PaceSetting("everyNBeats", n=1)).segments
    every_bar = run(grid, media, pace=PaceSetting("everyBar")).segments
    assert len(every_bar) < len(every_beat), "bars produce fewer, longer segments"


def test_flow_roles_valid_with_colors():
    grid = make_grid(n_beats=48)
    media = [
        make_video("a", 4.0, color="#f00"), make_video("b", 4.0, color="#f00"),
        make_video("c", 4.0, color="#00f"), make_video("d", 4.0, color="#00f"),
    ]
    for flow in (FLOW_STEADY, FLOW_SURPRISE):
        segs = run(grid, media, flow=flow).segments
        assert all(s.flow_role in ("regular", "surprise", "neutral") for s in segs)
    # surprise flow should switch colors more often than steady
    steady = run(grid, media, flow=FLOW_STEADY).segments
    surprise = run(grid, media, flow=FLOW_SURPRISE).segments

    def switches(segs):
        return sum(1 for i in range(len(segs) - 1) if segs[i].color_tag != segs[i + 1].color_tag)

    assert switches(surprise) >= switches(steady), "surprise flow switches at least as often"


def test_empty_media_returns_empty_edl():
    grid = make_grid()
    edl = run(grid, [])
    assert edl.segments == []


# --- lightweight runner (no pytest needed) ---------------------------------

def _main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"  FAIL  {t.__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  ERROR {t.__name__}: {type(e).__name__}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
