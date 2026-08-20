"""Pydantic request models (the wire format is camelCase to match the frontend).

Responses are the plain camelCase dicts produced by the core models' ``to_json``
methods, so these models only cover inbound request bodies. Nested structures
(beat grid, media, EDL) are accepted as dicts and parsed with the core
``from_json`` helpers to avoid duplicating the schema.
"""

from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    audioId: str
    regionStart: float = Field(0.0, ge=0.0)
    regionEnd: float = Field(..., gt=0.0)
    downbeats: bool = True


class ArrangeRequest(BaseModel):
    projectId: str = "default"
    beatGrid: Dict[str, Any]
    media: List[Dict[str, Any]]
    pace: Dict[str, Any] = Field(default_factory=lambda: {"mode": "everyNBeats", "n": 1})
    flow: str = "random"
    seed: int = 1
    crop: str = "centerCrop"


class RenderRequest(BaseModel):
    projectId: str = "default"
    edl: Dict[str, Any]
    media: List[Dict[str, Any]]


class ColorTagRequest(BaseModel):
    colorTag: str | None = None
