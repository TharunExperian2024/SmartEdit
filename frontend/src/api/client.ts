// Typed wrappers around the BeatCut backend. Paths are proxied to :8000 in dev
// (see vite.config.ts), so relative URLs work in the browser directly.

import type {
  AudioAsset,
  BeatGrid,
  CropMode,
  EDL,
  FlowSetting,
  Media,
  PaceSetting,
} from "../types/edl";

async function jsonOrThrow<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? JSON.stringify(body);
    } catch {
      /* keep statusText */
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export interface UploadResult {
  media: Array<Media | AudioAsset>;
  errors: Array<{ filename: string; error: string }>;
}

export async function uploadMedia(files: File[]): Promise<UploadResult> {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  const res = await fetch("/media", { method: "POST", body: form });
  return jsonOrThrow<UploadResult>(res);
}

export async function analyzeAudio(
  audioId: string,
  regionStart: number,
  regionEnd: number,
): Promise<BeatGrid> {
  const res = await fetch("/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ audioId, regionStart, regionEnd, downbeats: true }),
  });
  return jsonOrThrow<BeatGrid>(res);
}

export interface ArrangeParams {
  projectId: string;
  beatGrid: BeatGrid;
  media: Media[];
  pace: PaceSetting;
  flow: FlowSetting;
  seed: number;
  crop: CropMode;
}

export async function arrange(params: ArrangeParams): Promise<EDL> {
  const res = await fetch("/arrange", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  return jsonOrThrow<EDL>(res);
}

export interface RenderJob {
  id: string;
  status: "queued" | "running" | "done" | "error";
  progress: number;
  url: string | null;
  error: string | null;
}

export async function startRender(edl: EDL, media: Media[]): Promise<{ jobId: string }> {
  const res = await fetch("/render", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ projectId: edl.projectId, edl, media }),
  });
  return jsonOrThrow<{ jobId: string }>(res);
}

export async function renderStatus(jobId: string): Promise<RenderJob> {
  const res = await fetch(`/render/${jobId}`);
  return jsonOrThrow<RenderJob>(res);
}
