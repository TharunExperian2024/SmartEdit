"""Arrangement endpoint: beat grid + media + settings -> EDL."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..api.schemas import ArrangeRequest
from ..core.arranger import arrange
from ..core.models import AudioSelection, BeatGrid, Media, PaceSetting

router = APIRouter()


@router.post("/arrange")
async def arrange_media(req: ArrangeRequest):
    try:
        grid = BeatGrid.from_json(req.beatGrid)
        media = [Media.from_json(m) for m in req.media]
        pace = PaceSetting.from_json(req.pace)
    except (KeyError, TypeError, ValueError) as e:
        raise HTTPException(status_code=422, detail=f"invalid arrange payload: {e}")

    if not grid.beats:
        raise HTTPException(status_code=400, detail="beat grid has no beats")
    if not media:
        raise HTTPException(status_code=400, detail="no media to arrange")

    audio = AudioSelection(
        media_id=grid.audio_id, start=grid.region_start, end=grid.region_end
    )
    edl = arrange(grid, media, pace, req.flow, req.seed, req.projectId, audio, req.crop)
    return edl.to_json()
