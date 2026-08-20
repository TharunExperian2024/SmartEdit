"""Media upload + file serving (with HTTP Range for video seeking)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import List

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..config import MEDIA_DIR, THUMB_DIR, ensure_dirs, kind_for_ext
from ..core.models import Media
from ..services.probe import ProbeError, probe_media
from ..services.storage import media_path, new_id
from ..services.thumbnail import generate_thumbnail

router = APIRouter()


@router.post("/media")
async def upload_media(files: List[UploadFile] = File(...)):
    ensure_dirs()
    results = []
    errors = []
    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        kind = kind_for_ext(ext)
        if kind is None:
            errors.append({"filename": f.filename, "error": "unsupported file type"})
            continue

        mid = new_id()
        dest = MEDIA_DIR / f"{mid}{ext}"
        with dest.open("wb") as out:
            shutil.copyfileobj(f.file, out)

        try:
            meta = probe_media(dest, kind)
        except ProbeError as e:
            errors.append({"filename": f.filename, "error": str(e)})
            dest.unlink(missing_ok=True)
            continue

        if kind in ("video", "image"):
            generate_thumbnail(dest, mid, kind)
            media = Media(
                id=mid, kind=kind, filename=f.filename or dest.name,
                url=f"/files/{mid}", thumb_url=f"/files/{mid}/thumb",
                duration=meta["duration"], width=meta["width"], height=meta["height"],
                rotation=meta["rotation"], has_audio=meta["has_audio"], color_tag=None,
            )
            results.append(media.to_json())
        else:  # audio (the music track)
            results.append({
                "id": mid, "kind": "audio", "filename": f.filename or dest.name,
                "url": f"/files/{mid}", "thumbUrl": None,
                "duration": meta["duration"], "hasAudio": True,
            })

    return {"media": results, "errors": errors}


@router.get("/files/{media_id}/thumb")
async def get_thumb(media_id: str):
    path = THUMB_DIR / f"{media_id}.jpg"
    if not path.exists():
        raise HTTPException(status_code=404, detail="thumbnail not found")
    return FileResponse(path, media_type="image/jpeg")


@router.get("/files/{media_id}")
async def get_file(media_id: str):
    path = media_path(media_id)
    if path is None:
        raise HTTPException(status_code=404, detail="media not found")
    # Starlette's FileResponse honours the Range header -> enables <video> seeking
    return FileResponse(path)
