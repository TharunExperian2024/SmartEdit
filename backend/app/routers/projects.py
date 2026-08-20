"""Project save/load (JSON on disk)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, HTTPException

from ..store.project_store import load_project, save_project

router = APIRouter()


@router.put("/projects/{project_id}")
async def put_project(project_id: str, body: Dict[str, Any]):
    return save_project(project_id, body)


@router.get("/projects/{project_id}")
async def get_project(project_id: str):
    data = load_project(project_id)
    if data is None:
        raise HTTPException(status_code=404, detail="project not found")
    return data
