# BeatCut — beat-synced auto-editor for content creators

Drop in a batch of footage and photos plus one music track, and BeatCut arranges
them into a polished **9:16 vertical** edit where **every cut lands on a beat**.
You control the pace, reroll the arrangement, refine on a full timeline, then
export a rendered MP4.

- **Beat-synced cuts** — pick the pace: every beat, every N beats, every bar, or sub-beat.
- **Smart slicing** — long clips are sliced into multiple segments scattered across the beat grid.
- **Images too** — stills hold for a beat span with optional Ken Burns pan/zoom.
- **Optional color tags** — group relevant clips to steer a *steady* or *surprising* flow.
- **Reproducible** — a seed drives the "random" arrangement; reroll for a fresh one.
- **Editable timeline** — drag to reorder, trim edges, split, delete — all previewed instantly.
- **Render on export only** — instant preview via an EDL; FFmpeg runs just once, on export.

## How it works

The backend never re-renders while you edit. `/arrange` returns an **EDL** (edit
decision list) — a JSON plan of *which clip, from where, at which beat*. The
frontend previews it live by driving `<video>`/`<img>` elements against a single
`<audio>` clock. FFmpeg only runs when you press **Export**.

```
upload ──► /media        ffprobe: duration / resolution / rotation + thumbnail
region ──► /analyze      librosa: beats + downbeats  →  BeatGrid (bounded to your selection)
arrange ─► /arrange      deterministic arranger(seed) →  EDL
edit   ──► (client only) drag / trim / split / reorder; instant preview
export ─► /render        FFmpeg: slice → 9:16 → concat → mux music → MP4
```

## Prerequisites

- **FFmpeg** and **ffprobe** on your `PATH` (`ffmpeg -version` to check).
  macOS: `brew install ffmpeg`
- **Python 3.9+** and **Node 18+**.

## Quickstart

**1) Backend** (FastAPI + librosa + FFmpeg):

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**2) Frontend** (React + Vite), in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies API calls to the backend on :8000.

**Try it:** drop in a few clips/photos and one song → drag the region on the
waveform → **Detect beats & arrange** → play the preview → tweak pace/flow, reroll,
or edit the timeline → **Export 9:16 MP4**.

## Project structure

```
backend/
  app/
    core/        models.py, rng.py, arranger.py   ← pure, dependency-free engine
    services/    probe.py, thumbnail.py, beats.py, render/{segment_builder,kenburns,concat,jobs}.py
    routers/     media.py, analyze.py, arrange.py, render.py, projects.py
    api/schemas.py, config.py, main.py
  tests/         test_arranger.py                  ← runnable without any deps
frontend/
  src/
    types/edl.ts          shared wire contract (mirrors the backend)
    lib/rng.ts            mulberry32, bit-identical to the backend
    api/client.ts         typed fetch wrappers
    state/                projectStore, playbackStore, edlOps (timeline edits)
    playback/scheduler.ts audio-clock-driven preview helpers
    components/           Upload, MediaBin, WaveformRegion, ArrangeBar, Timeline, PreviewPlayer, Export
```

## Tests

The arranger core is pure stdlib and independently testable:

```bash
cd backend && PYTHONHASHSEED=0 python3 tests/test_arranger.py   # no deps needed
# or, with deps installed:  pytest backend/tests
```

Covers determinism (same seed ⇒ identical EDL), no back-to-back repeats, clip
slicing/scatter, gap-fill selection, contiguity/coverage, pace modes, and flow roles.

Frontend typecheck: `cd frontend && npm run typecheck`.

## Roadmap (post-MVP)

- Real downbeat detection (madmom) behind the same `BeatGrid` schema.
- Low-res proxies + next-segment pre-seek for smoother preview scrubbing.
- Energy-aware pacing (faster cuts in high-energy sections).
- Best-moment detection for which slice of a long clip to use.
- Selectable aspect ratios (1:1 / 16:9) and per-segment crop nudging.
