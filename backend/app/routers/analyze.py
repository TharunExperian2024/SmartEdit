"""Beat analysis endpoint."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..api.schemas import AnalyzeRequest
from ..services.probe import audio_duration
from ..services.storage import media_path

router = APIRouter()


@router.post("/analyze")
async def analyze_audio(req: AnalyzeRequest):
    path = media_path(req.audioId)
    if path is None:
        raise HTTPException(status_code=404, detail="audio not found")

    total = audio_duration(path)
    region_start = max(0.0, req.regionStart)
    region_end = min(req.regionEnd, total) if total > 0 else req.regionEnd
    if region_end <= region_start:
        raise HTTPException(status_code=400, detail="empty audio region")

    try:
        from ..services.beats import analyze  # local import: librosa is heavy/optional
    except ImportError as e:
        raise HTTPException(
            status_code=500,
            detail=f"beat detection unavailable — install librosa/soundfile ({e})",
        )

    grid = analyze(path, req.audioId, region_start, region_end, req.downbeats)
    return grid.to_json()
