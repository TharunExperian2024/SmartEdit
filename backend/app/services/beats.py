"""Beat / tempo / downbeat detection with librosa -> a region-bounded BeatGrid."""

from __future__ import annotations

from pathlib import Path

from ..core.models import BeatGrid


def analyze(
    path: Path,
    audio_id: str,
    region_start: float,
    region_end: float,
    want_downbeats: bool = True,
) -> BeatGrid:
    """Detect beats within [region_start, region_end] and return a BeatGrid.

    librosa loads only the selected region (``offset``/``duration``), so beat
    tracking runs on the region; times are shifted back to absolute by adding
    ``region_start``. The grid is therefore inherently clipped to the region.
    """
    import numpy as np  # local import so the module loads without heavy deps
    import librosa

    duration = max(0.0, region_end - region_start)
    y, sr = librosa.load(path, sr=None, offset=region_start, duration=duration, mono=True)

    if y.size == 0:
        return BeatGrid(
            audio_id=audio_id, sample_rate=int(sr or 44100), tempo_bpm=0.0,
            region_start=region_start, region_end=region_end,
            beats=[], downbeat_indices=[], beats_per_bar=4, confidence=0.0,
        )

    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, trim=False)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr) + region_start
    beats = [float(t) for t in beat_times if region_start <= t <= region_end]

    tempo_bpm = float(np.atleast_1d(tempo)[0]) if tempo is not None else 0.0

    # MVP downbeats: assume 4/4, bar starts every 4th beat.
    beats_per_bar = 4
    downbeat_indices = list(range(0, len(beats), beats_per_bar)) if want_downbeats else []

    # confidence: detected beats vs. what the tempo predicts for this region
    expected = (tempo_bpm / 60.0) * duration if tempo_bpm > 0 else max(len(beats), 1)
    confidence = float(min(1.0, len(beats) / expected)) if expected > 0 else 0.0

    return BeatGrid(
        audio_id=audio_id,
        sample_rate=int(sr),
        tempo_bpm=round(tempo_bpm, 2),
        region_start=region_start,
        region_end=region_end,
        beats=beats,
        downbeat_indices=downbeat_indices,
        beats_per_bar=beats_per_bar,
        confidence=round(confidence, 3),
    )
