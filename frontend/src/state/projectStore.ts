import { create } from "zustand";

import {
  analyzeAudio,
  arrange,
  renderStatus,
  startRender,
  uploadMedia,
  type RenderJob,
} from "../api/client";
import { randomSeed } from "../lib/rng";
import type {
  AudioAsset,
  BeatGrid,
  CropMode,
  EDL,
  FlowSetting,
  Media,
  PaceSetting,
} from "../types/edl";

const PROJECT_ID = "default";
let pollTimer: ReturnType<typeof setInterval> | null = null;

interface ProjectState {
  media: Media[];
  audio: AudioAsset | null;
  region: { start: number; end: number } | null;
  beatGrid: BeatGrid | null;

  pace: PaceSetting;
  flow: FlowSetting;
  seed: number;
  crop: CropMode;
  snapEnabled: boolean;

  edl: EDL | null;
  past: EDL[];
  future: EDL[];

  busy: { uploading: boolean; analyzing: boolean; arranging: boolean };
  error: string | null;
  render: RenderJob | null;

  // derived
  mediaById: () => Record<string, Media>;

  // media
  upload: (files: File[]) => Promise<void>;
  removeMedia: (id: string) => void;
  setColorTag: (id: string, color: string | null) => void;

  // audio / region
  setRegion: (start: number, end: number) => void;

  // analysis + arrange
  analyze: () => Promise<void>;
  runArrange: () => Promise<void>;

  // controls
  setPace: (pace: PaceSetting) => void;
  setFlow: (flow: FlowSetting) => void;
  setSeed: (seed: number) => void;
  reroll: () => void;
  setCrop: (crop: CropMode) => void;
  toggleSnap: () => void;

  // manual edits (with undo history)
  commitEdl: (next: EDL) => void;
  pushHistory: () => void;
  setEdl: (next: EDL) => void;
  undo: () => void;
  redo: () => void;

  // render
  runRender: () => Promise<void>;
  clearError: () => void;
}

export const useProject = create<ProjectState>((set, get) => ({
  media: [],
  audio: null,
  region: null,
  beatGrid: null,

  pace: { mode: "everyNBeats", n: 2 },
  flow: "random",
  seed: randomSeed(),
  crop: "centerCrop",
  snapEnabled: true,

  edl: null,
  past: [],
  future: [],

  busy: { uploading: false, analyzing: false, arranging: false },
  error: null,
  render: null,

  mediaById: () => Object.fromEntries(get().media.map((m) => [m.id, m])),

  upload: async (files) => {
    set((s) => ({ busy: { ...s.busy, uploading: true }, error: null }));
    try {
      const res = await uploadMedia(files);
      const visual: Media[] = [];
      let audio: AudioAsset | null = get().audio;
      for (const item of res.media) {
        if (item.kind === "audio") audio = item as AudioAsset;
        else visual.push(item as Media);
      }
      set((s) => ({
        media: [...s.media, ...visual],
        audio,
        region:
          audio && !s.region ? { start: 0, end: Math.min(audio.duration, 20) } : s.region,
      }));
      if (res.errors.length) {
        set({ error: res.errors.map((e) => `${e.filename}: ${e.error}`).join("; ") });
      }
    } catch (e) {
      set({ error: (e as Error).message });
    } finally {
      set((s) => ({ busy: { ...s.busy, uploading: false } }));
    }
  },

  removeMedia: (id) => set((s) => ({ media: s.media.filter((m) => m.id !== id) })),

  setColorTag: (id, color) =>
    set((s) => ({
      media: s.media.map((m) => (m.id === id ? { ...m, colorTag: color } : m)),
    })),

  setRegion: (start, end) => set({ region: { start, end } }),

  analyze: async () => {
    const { audio, region } = get();
    if (!audio || !region) {
      set({ error: "upload a music track and pick a region first" });
      return;
    }
    set((s) => ({ busy: { ...s.busy, analyzing: true }, error: null }));
    try {
      const grid = await analyzeAudio(audio.id, region.start, region.end);
      set({ beatGrid: grid });
      await get().runArrange();
    } catch (e) {
      set({ error: (e as Error).message });
    } finally {
      set((s) => ({ busy: { ...s.busy, analyzing: false } }));
    }
  },

  runArrange: async () => {
    const { beatGrid, media, pace, flow, seed, crop } = get();
    if (!beatGrid || media.length === 0) {
      set({ error: "need a beat grid and at least one clip/photo" });
      return;
    }
    set((s) => ({ busy: { ...s.busy, arranging: true }, error: null }));
    try {
      const edl = await arrange({ projectId: PROJECT_ID, beatGrid, media, pace, flow, seed, crop });
      set({ edl, past: [], future: [] });
    } catch (e) {
      set({ error: (e as Error).message });
    } finally {
      set((s) => ({ busy: { ...s.busy, arranging: false } }));
    }
  },

  setPace: (pace) => {
    set({ pace });
    if (get().beatGrid) void get().runArrange();
  },
  setFlow: (flow) => {
    set({ flow });
    if (get().beatGrid) void get().runArrange();
  },
  setSeed: (seed) => set({ seed }),
  reroll: () => {
    set({ seed: randomSeed() });
    if (get().beatGrid) void get().runArrange();
  },
  setCrop: (crop) => {
    set({ crop });
    if (get().beatGrid) void get().runArrange();
  },
  toggleSnap: () => set((s) => ({ snapEnabled: !s.snapEnabled })),

  commitEdl: (next) =>
    set((s) => ({
      edl: next,
      past: s.edl ? [...s.past, s.edl].slice(-50) : s.past,
      future: [],
    })),

  // Record the current EDL onto the undo stack once (call at the start of a drag).
  pushHistory: () =>
    set((s) => ({ past: s.edl ? [...s.past, s.edl].slice(-50) : s.past, future: [] })),

  // Update the EDL without touching history (call on each drag move).
  setEdl: (next) => set({ edl: next }),

  undo: () =>
    set((s) => {
      if (!s.past.length || !s.edl) return s;
      const prev = s.past[s.past.length - 1];
      return { edl: prev, past: s.past.slice(0, -1), future: [s.edl, ...s.future] };
    }),

  redo: () =>
    set((s) => {
      if (!s.future.length || !s.edl) return s;
      const next = s.future[0];
      return { edl: next, future: s.future.slice(1), past: [...s.past, s.edl] };
    }),

  runRender: async () => {
    const { edl, media } = get();
    if (!edl) {
      set({ error: "nothing to render yet" });
      return;
    }
    set({ error: null, render: { id: "", status: "queued", progress: 0, url: null, error: null } });
    try {
      const { jobId } = await startRender(edl, media);
      if (pollTimer) clearInterval(pollTimer);
      pollTimer = setInterval(async () => {
        try {
          const job = await renderStatus(jobId);
          set({ render: job });
          if (job.status === "done" || job.status === "error") {
            if (pollTimer) clearInterval(pollTimer);
            pollTimer = null;
          }
        } catch (e) {
          set({ error: (e as Error).message });
          if (pollTimer) clearInterval(pollTimer);
          pollTimer = null;
        }
      }, 700);
    } catch (e) {
      set({ error: (e as Error).message, render: null });
    }
  },

  clearError: () => set({ error: null }),
}));
