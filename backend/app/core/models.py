"""Core domain models for BeatCut.

These are pure-stdlib dataclasses with zero third-party dependencies so the
arranger and its tests can run without FastAPI, Pydantic, librosa, or FFmpeg
installed. The API layer (``app.api.schemas``) validates the wire format with
Pydantic and converts to/from these; the ``to_json`` methods emit the exact
camelCase shape the TypeScript frontend expects (see ``frontend/src/types/edl.ts``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Dict, Any

# ---------------------------------------------------------------------------
# Constants / literals (kept as plain strings to stay dependency-free)
# ---------------------------------------------------------------------------

KIND_VIDEO = "video"
KIND_IMAGE = "image"

FLOW_STEADY = "steady"
FLOW_SURPRISE = "surprise"
FLOW_RANDOM = "random"

CROP_CENTER = "centerCrop"
CROP_FIT = "fit"

GAP_HOLD = "hold"
GAP_STRETCH = "stretch"
GAP_FREEZE = "freeze"
GAP_PULLNEXT = "pullNext"

ROLE_REGULAR = "regular"
ROLE_SURPRISE = "surprise"
ROLE_NEUTRAL = "neutral"

NEUTRAL_GROUP = "_neutral"

EDL_VERSION = 1


# ---------------------------------------------------------------------------
# Pace
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PaceSetting:
    """How frequently cuts happen relative to the beat grid.

    mode == 'everyNBeats' -> uses ``n`` (n=1 is every beat).
    mode == 'everyBar'    -> cuts on downbeats only.
    mode == 'subdivide'   -> uses ``div`` (2 or 4) for sub-beat cuts (post-MVP).
    """

    mode: str = "everyNBeats"
    n: int = 1
    div: int = 2

    def to_json(self) -> Dict[str, Any]:
        if self.mode == "everyNBeats":
            return {"mode": "everyNBeats", "n": self.n}
        if self.mode == "everyBar":
            return {"mode": "everyBar"}
        if self.mode == "subdivide":
            return {"mode": "subdivide", "div": self.div}
        raise ValueError(f"unknown pace mode: {self.mode}")

    @staticmethod
    def from_json(d: Dict[str, Any]) -> "PaceSetting":
        mode = d.get("mode", "everyNBeats")
        return PaceSetting(mode=mode, n=int(d.get("n", 1)), div=int(d.get("div", 2)))


# ---------------------------------------------------------------------------
# Beat grid
# ---------------------------------------------------------------------------

@dataclass
class BeatGrid:
    audio_id: str
    sample_rate: int
    tempo_bpm: float
    region_start: float
    region_end: float
    beats: List[float]          # absolute seconds, sorted, within the region
    downbeat_indices: List[int]  # indices INTO beats[] that are bar starts
    beats_per_bar: int = 4
    confidence: float = 1.0

    def to_json(self) -> Dict[str, Any]:
        return {
            "audioId": self.audio_id,
            "sampleRate": self.sample_rate,
            "tempoBpm": self.tempo_bpm,
            "regionStart": self.region_start,
            "regionEnd": self.region_end,
            "beats": list(self.beats),
            "downbeatIndices": list(self.downbeat_indices),
            "beatsPerBar": self.beats_per_bar,
            "confidence": self.confidence,
        }

    @staticmethod
    def from_json(d: Dict[str, Any]) -> "BeatGrid":
        return BeatGrid(
            audio_id=d["audioId"],
            sample_rate=int(d["sampleRate"]),
            tempo_bpm=float(d["tempoBpm"]),
            region_start=float(d["regionStart"]),
            region_end=float(d["regionEnd"]),
            beats=[float(b) for b in d["beats"]],
            downbeat_indices=[int(i) for i in d.get("downbeatIndices", [])],
            beats_per_bar=int(d.get("beatsPerBar", 4)),
            confidence=float(d.get("confidence", 1.0)),
        )


# ---------------------------------------------------------------------------
# Media
# ---------------------------------------------------------------------------

@dataclass
class Media:
    id: str
    kind: str                       # KIND_VIDEO | KIND_IMAGE
    filename: str
    url: str
    thumb_url: str
    duration: Optional[float]       # None for images
    width: int
    height: int
    rotation: int = 0
    has_audio: bool = False
    color_tag: Optional[str] = None  # optional grouping hint; None == untagged

    def to_json(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "filename": self.filename,
            "url": self.url,
            "thumbUrl": self.thumb_url,
            "duration": self.duration,
            "width": self.width,
            "height": self.height,
            "rotation": self.rotation,
            "hasAudio": self.has_audio,
            "colorTag": self.color_tag,
        }

    @staticmethod
    def from_json(d: Dict[str, Any]) -> "Media":
        return Media(
            id=d["id"],
            kind=d["kind"],
            filename=d.get("filename", ""),
            url=d.get("url", ""),
            thumb_url=d.get("thumbUrl", ""),
            duration=(None if d.get("duration") is None else float(d["duration"])),
            width=int(d.get("width", 0)),
            height=int(d.get("height", 0)),
            rotation=int(d.get("rotation", 0)),
            has_audio=bool(d.get("hasAudio", False)),
            color_tag=d.get("colorTag"),
        )


# ---------------------------------------------------------------------------
# Ken Burns + Segment + EDL
# ---------------------------------------------------------------------------

Rect = Tuple[float, float, float, float]  # x, y, w, h  (normalized 0..1)


@dataclass
class KenBurns:
    from_rect: Rect
    to_rect: Rect
    easing: str = "easeInOut"

    def to_json(self) -> Dict[str, Any]:
        return {
            "fromRect": list(self.from_rect),
            "toRect": list(self.to_rect),
            "easing": self.easing,
        }

    @staticmethod
    def from_json(d: Dict[str, Any]) -> "KenBurns":
        return KenBurns(
            from_rect=tuple(d["fromRect"]),  # type: ignore[arg-type]
            to_rect=tuple(d["toRect"]),      # type: ignore[arg-type]
            easing=d.get("easing", "easeInOut"),
        )


@dataclass
class Segment:
    id: str
    media_id: str
    source_kind: str                 # KIND_VIDEO | KIND_IMAGE
    source_in: Optional[float]       # source seconds (video only)
    source_out: Optional[float]      # source seconds (video only)
    timeline_start: float            # output seconds
    timeline_end: float              # output seconds
    beat_index: int                  # index into BeatGrid.beats where this cut lands
    span_beats: int = 1
    gap_fill: Optional[str] = None
    playback_rate: float = 1.0
    crop: str = CROP_CENTER
    ken_burns: Optional[KenBurns] = None
    color_tag: Optional[str] = None
    flow_role: str = ROLE_NEUTRAL

    @property
    def duration(self) -> float:
        return self.timeline_end - self.timeline_start

    def to_json(self) -> Dict[str, Any]:
        if self.source_kind == KIND_VIDEO:
            source = {"kind": "video", "in": self.source_in, "out": self.source_out}
        else:
            source = {"kind": "image"}
        return {
            "id": self.id,
            "mediaId": self.media_id,
            "source": source,
            "timelineStart": self.timeline_start,
            "timelineEnd": self.timeline_end,
            "beatIndex": self.beat_index,
            "spanBeats": self.span_beats,
            "gapFill": self.gap_fill,
            "playbackRate": self.playback_rate,
            "crop": self.crop,
            "kenBurns": (self.ken_burns.to_json() if self.ken_burns else None),
            "colorTag": self.color_tag,
            "flowRole": self.flow_role,
        }

    @staticmethod
    def from_json(d: Dict[str, Any]) -> "Segment":
        source = d.get("source", {})
        kind = source.get("kind", KIND_VIDEO)
        kb = d.get("kenBurns")
        return Segment(
            id=d["id"],
            media_id=d["mediaId"],
            source_kind=kind,
            source_in=(source.get("in") if kind == KIND_VIDEO else None),
            source_out=(source.get("out") if kind == KIND_VIDEO else None),
            timeline_start=float(d["timelineStart"]),
            timeline_end=float(d["timelineEnd"]),
            beat_index=int(d.get("beatIndex", 0)),
            span_beats=int(d.get("spanBeats", 1)),
            gap_fill=d.get("gapFill"),
            playback_rate=float(d.get("playbackRate", 1.0)),
            crop=d.get("crop", CROP_CENTER),
            ken_burns=(KenBurns.from_json(kb) if kb else None),
            color_tag=d.get("colorTag"),
            flow_role=d.get("flowRole", ROLE_NEUTRAL),
        )


@dataclass
class AudioSelection:
    media_id: str
    start: float
    end: float

    def to_json(self) -> Dict[str, Any]:
        return {"mediaId": self.media_id, "start": self.start, "end": self.end}

    @staticmethod
    def from_json(d: Dict[str, Any]) -> "AudioSelection":
        return AudioSelection(
            media_id=d["mediaId"], start=float(d["start"]), end=float(d["end"])
        )


@dataclass
class EDL:
    project_id: str
    seed: int
    pace: PaceSetting
    flow: str
    audio: AudioSelection
    segments: List[Segment] = field(default_factory=list)
    version: int = EDL_VERSION
    frame_rate: int = 30
    output_width: int = 1080
    output_height: int = 1920

    @property
    def total_duration(self) -> float:
        return self.audio.end - self.audio.start

    def to_json(self) -> Dict[str, Any]:
        return {
            "projectId": self.project_id,
            "version": self.version,
            "seed": self.seed,
            "pace": self.pace.to_json(),
            "flow": self.flow,
            "frameRate": self.frame_rate,
            "outputWidth": self.output_width,
            "outputHeight": self.output_height,
            "audio": self.audio.to_json(),
            "totalDuration": self.total_duration,
            "segments": [s.to_json() for s in self.segments],
        }

    @staticmethod
    def from_json(d: Dict[str, Any]) -> "EDL":
        return EDL(
            project_id=d["projectId"],
            seed=int(d["seed"]),
            pace=PaceSetting.from_json(d["pace"]),
            flow=d.get("flow", FLOW_RANDOM),
            audio=AudioSelection.from_json(d["audio"]),
            segments=[Segment.from_json(s) for s in d.get("segments", [])],
            version=int(d.get("version", EDL_VERSION)),
            frame_rate=int(d.get("frameRate", 30)),
            output_width=int(d.get("outputWidth", 1080)),
            output_height=int(d.get("outputHeight", 1920)),
        )
