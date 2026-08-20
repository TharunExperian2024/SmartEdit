// Shared wire contract between the backend arranger/renderer and the frontend
// timeline/preview. Mirrors backend/app/core/models.py `to_json` output exactly.

export type MediaKind = "video" | "image";

export interface Media {
  id: string;
  kind: MediaKind;
  filename: string;
  url: string;
  thumbUrl: string;
  duration: number | null; // null for images
  width: number;
  height: number;
  rotation: number;
  hasAudio: boolean;
  colorTag: string | null; // optional grouping hint
}

export interface AudioAsset {
  id: string;
  kind: "audio";
  filename: string;
  url: string;
  duration: number;
}

export interface BeatGrid {
  audioId: string;
  sampleRate: number;
  tempoBpm: number;
  regionStart: number;
  regionEnd: number;
  beats: number[]; // absolute seconds
  downbeatIndices: number[];
  beatsPerBar: number;
  confidence: number;
}

export type PaceSetting =
  | { mode: "everyNBeats"; n: number }
  | { mode: "everyBar" }
  | { mode: "subdivide"; div: 2 | 4 };

export type FlowSetting = "steady" | "surprise" | "random";

export type CropMode = "centerCrop" | "fit";

export type GapFill = "hold" | "stretch" | "freeze" | "pullNext";

export type FlowRole = "regular" | "surprise" | "neutral";

export type SegmentSource =
  | { kind: "video"; in: number; out: number }
  | { kind: "image" };

export interface KenBurns {
  fromRect: [number, number, number, number];
  toRect: [number, number, number, number];
  easing: "linear" | "easeInOut";
}

export interface Segment {
  id: string;
  mediaId: string;
  source: SegmentSource;
  timelineStart: number;
  timelineEnd: number;
  beatIndex: number;
  spanBeats: number;
  gapFill: GapFill | null;
  playbackRate: number;
  crop: CropMode;
  kenBurns: KenBurns | null;
  colorTag: string | null;
  flowRole: FlowRole;
}

export interface EDL {
  projectId: string;
  version: number;
  seed: number;
  pace: PaceSetting;
  flow: FlowSetting;
  frameRate: number;
  outputWidth: number;
  outputHeight: number;
  audio: { mediaId: string; start: number; end: number };
  totalDuration: number;
  segments: Segment[];
}

export const segmentDuration = (s: Segment): number =>
  s.timelineEnd - s.timelineStart;
