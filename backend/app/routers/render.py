"""Render endpoints: kick off a render job and poll its status."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi import APIRouter, HTTPException

from ..api.schemas import RenderRequest
from ..core.models import EDL
from ..services.render.jobs import get_job, start_render
from ..services.storage import media_path

router = APIRouter()


@router.post("/render")
async def create_render(req: RenderRequest):
    try:
        edl = EDL.from_json(req.edl)
    except (KeyError, TypeError, ValueError) as e:
        raise HTTPException(status_code=422, detail=f"invalid EDL: {e}")

    if not edl.segments:
        raise HTTPException(status_code=400, detail="EDL has no segments")

    # resolve every referenced source (segments + music) to a file on disk
    needed = {s.media_id for s in edl.segments} | {edl.audio.media_id}
    paths: Dict[str, Path] = {}
    for mid in needed:
        p = media_path(mid)
        if p is None:
            raise HTTPException(status_code=404, detail=f"source file missing for {mid}")
        paths[mid] = p

    job = start_render(edl, paths)
    return {"jobId": job.id, "status": job.status}


@router.get("/render/{job_id}")
async def render_status(job_id: str):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return job.to_json()
