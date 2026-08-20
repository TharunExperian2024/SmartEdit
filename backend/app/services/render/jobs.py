"""In-memory render job registry + a background runner.

MVP-simple: jobs live in a process-local dict and each render runs on a daemon
thread. Swap for Celery/RQ + a shared store when scaling beyond one process.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, Optional

from ...config import RENDER_DIR, TMP_DIR, ensure_dirs
from ...core.models import EDL
from .concat import build_concat_cmd, write_concat_list
from .segment_builder import build_segment_cmd

STATUS_QUEUED = "queued"
STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_ERROR = "error"


@dataclass
class RenderJob:
    id: str
    status: str = STATUS_QUEUED
    progress: float = 0.0
    url: Optional[str] = None
    error: Optional[str] = None

    def to_json(self) -> Dict[str, object]:
        return asdict(self)


_JOBS: Dict[str, RenderJob] = {}
_LOCK = threading.Lock()


def get_job(job_id: str) -> Optional[RenderJob]:
    with _LOCK:
        return _JOBS.get(job_id)


def _set(job: RenderJob, **kw) -> None:
    with _LOCK:
        for k, v in kw.items():
            setattr(job, k, v)


def _run(cmd, cwd: Optional[Path] = None) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-6:]
        raise RuntimeError("ffmpeg failed:\n" + "\n".join(tail))


def _render(job: RenderJob, edl: EDL, media_paths: Dict[str, Path]) -> None:
    ensure_dirs()
    work = TMP_DIR / job.id
    work.mkdir(parents=True, exist_ok=True)
    try:
        _set(job, status=STATUS_RUNNING)
        segments = edl.segments
        seg_files = []
        for i, seg in enumerate(segments):
            src = media_paths.get(seg.media_id)
            if src is None:
                raise RuntimeError(f"missing source file for media {seg.media_id}")
            out = work / f"seg_{i:04d}.mp4"
            _run(build_segment_cmd(seg, src, out))
            seg_files.append(out)
            _set(job, progress=round(0.9 * (i + 1) / max(len(segments), 1), 3))

        music = media_paths.get(edl.audio.media_id)
        if music is None:
            raise RuntimeError("missing music source file")
        list_path = write_concat_list(seg_files, work / "concat.txt")
        final = RENDER_DIR / f"{job.id}.mp4"
        _run(build_concat_cmd(list_path, music, edl.audio, final))

        _set(job, status=STATUS_DONE, progress=1.0, url=f"/renders/{job.id}.mp4")
    except Exception as e:  # noqa: BLE001
        _set(job, status=STATUS_ERROR, error=str(e))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def start_render(edl: EDL, media_paths: Dict[str, Path]) -> RenderJob:
    job = RenderJob(id=uuid.uuid4().hex[:12])
    with _LOCK:
        _JOBS[job.id] = job
    threading.Thread(target=_render, args=(job, edl, media_paths), daemon=True).start()
    return job
