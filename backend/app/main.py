"""BeatCut FastAPI application entrypoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import CORS_ORIGINS, RENDER_DIR, ensure_dirs
from .routers import analyze, arrange, media, projects, render

ensure_dirs()

app = FastAPI(title="BeatCut API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# rendered files are served statically (StaticFiles supports Range too)
app.mount("/renders", StaticFiles(directory=str(RENDER_DIR)), name="renders")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


app.include_router(media.router, tags=["media"])
app.include_router(analyze.router, tags=["analyze"])
app.include_router(arrange.router, tags=["arrange"])
app.include_router(render.router, tags=["render"])
app.include_router(projects.router, tags=["projects"])
