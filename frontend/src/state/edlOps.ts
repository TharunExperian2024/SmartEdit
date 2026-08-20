// Pure, immutable operations on an EDL. Both the auto-arranger output and manual
// timeline edits share one invariant: segments are sorted and contiguous
// (segments[i].timelineEnd === segments[i+1].timelineStart), and the last ends
// at totalDuration. Every op returns a new EDL.

import type { EDL, Media, Segment } from "../types/edl";

const MIN_SEG = 0.08; // seconds; never let a segment shrink below this

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));

/** Lay segments contiguously from 0, preserving each one's own duration. */
export function reflowByDuration(edl: EDL, segs: Segment[]): EDL {
  let t = 0;
  const out = segs.map((s) => {
    const d = s.timelineEnd - s.timelineStart;
    const seg = { ...s, timelineStart: t, timelineEnd: t + d };
    t += d;
    return seg;
  });
  return { ...edl, segments: out };
}

/** Sort by start and snap boundaries exactly contiguous (repairs float drift). */
export function normalizeEdl(edl: EDL): EDL {
  const segs = [...edl.segments].sort((a, b) => a.timelineStart - b.timelineStart);
  for (let i = 0; i < segs.length - 1; i++) {
    segs[i] = { ...segs[i], timelineEnd: segs[i + 1].timelineStart };
  }
  if (segs.length) {
    const last = segs.length - 1;
    segs[last] = { ...segs[last], timelineEnd: edl.totalDuration };
  }
  return { ...edl, segments: segs };
}

/** Nearest beat to an *output-relative* time (beats are absolute in the grid). */
export function snapToBeat(
  outTime: number,
  beatsAbs: number[],
  regionStart: number,
  enabled: boolean,
): number {
  if (!enabled || beatsAbs.length === 0) return outTime;
  let best = outTime;
  let bestD = Infinity;
  for (const b of beatsAbs) {
    const o = b - regionStart;
    const d = Math.abs(o - outTime);
    if (d < bestD) {
      bestD = d;
      best = o;
    }
  }
  return best;
}

/**
 * Move the boundary between segment `index` and `index+1`. Segment `index`'s end
 * (and the next one's start) shift to `newBoundary`, clamped between neighbours.
 * For video segments the source in/out shift by the same delta so trimming
 * reveals more/less of the underlying clip (clamped to the media duration).
 */
export function trimBoundary(
  edl: EDL,
  index: number,
  newBoundary: number,
  mediaById: Record<string, Media>,
): EDL {
  const segs = [...edl.segments];
  if (index < 0 || index >= segs.length - 1) return edl;
  const left = segs[index];
  const right = segs[index + 1];

  const lo = left.timelineStart + MIN_SEG;
  const hi = right.timelineEnd - MIN_SEG;
  const boundary = clamp(newBoundary, lo, hi);
  const delta = boundary - left.timelineEnd;
  if (Math.abs(delta) < 1e-4) return edl;

  segs[index] = shiftSourceOut({ ...left, timelineEnd: boundary }, delta, mediaById);
  segs[index + 1] = shiftSourceIn({ ...right, timelineStart: boundary }, delta);
  return { ...edl, segments: segs };
}

function shiftSourceOut(seg: Segment, delta: number, mediaById: Record<string, Media>): Segment {
  if (seg.source.kind !== "video") return seg;
  const dur = mediaById[seg.mediaId]?.duration ?? Infinity;
  const out = clamp(seg.source.out + delta, seg.source.in + MIN_SEG, dur);
  return { ...seg, source: { ...seg.source, out } };
}

function shiftSourceIn(seg: Segment, delta: number): Segment {
  if (seg.source.kind !== "video") return seg;
  const inn = clamp(seg.source.in + delta, 0, seg.source.out - MIN_SEG);
  return { ...seg, source: { ...seg.source, in: inn } };
}

/** Drag a segment to a new position among its siblings (durations preserved). */
export function reorderSegment(edl: EDL, id: string, targetIndex: number): EDL {
  const segs = [...edl.segments];
  const from = segs.findIndex((s) => s.id === id);
  if (from < 0) return edl;
  const [moved] = segs.splice(from, 1);
  segs.splice(clamp(targetIndex, 0, segs.length), 0, moved);
  return reflowByDuration(edl, segs);
}

/** Split a segment at an output-relative time into two contiguous segments. */
export function splitSegment(edl: EDL, id: string, atOut: number): EDL {
  const segs = [...edl.segments];
  const i = segs.findIndex((s) => s.id === id);
  if (i < 0) return edl;
  const s = segs[i];
  if (atOut <= s.timelineStart + MIN_SEG || atOut >= s.timelineEnd - MIN_SEG) return edl;

  const p = (atOut - s.timelineStart) / (s.timelineEnd - s.timelineStart);
  const rightId = `${s.id}-b-${Math.round(atOut * 1000)}`;

  let leftSource = s.source;
  let rightSource = s.source;
  if (s.source.kind === "video") {
    const mid = s.source.in + (s.source.out - s.source.in) * p;
    leftSource = { kind: "video", in: s.source.in, out: mid };
    rightSource = { kind: "video", in: mid, out: s.source.out };
  }

  const left: Segment = { ...s, timelineEnd: atOut, source: leftSource };
  const right: Segment = {
    ...s,
    id: rightId,
    timelineStart: atOut,
    source: rightSource,
    kenBurns: null, // avoid a duplicated pan on both halves
  };
  segs.splice(i, 1, left, right);
  return { ...edl, segments: segs };
}

/** Remove a segment; its freed time is absorbed by a neighbour to stay contiguous. */
export function removeSegment(edl: EDL, id: string): EDL {
  const segs = [...edl.segments];
  const i = segs.findIndex((s) => s.id === id);
  if (i < 0) return edl;
  const dur = segs[i].timelineEnd - segs[i].timelineStart;
  segs.splice(i, 1);
  if (!segs.length) return { ...edl, segments: [] };
  const j = i > 0 ? i - 1 : 0; // previous neighbour (or new first) absorbs the gap
  segs[j] = { ...segs[j], timelineEnd: segs[j].timelineEnd + dur };
  return reflowByDuration(edl, segs);
}

/** Replace the media backing a segment (swap a clip), keeping its timing. */
export function replaceSegmentMedia(edl: EDL, id: string, media: Media): EDL {
  const segs = edl.segments.map((s) => {
    if (s.id !== id) return s;
    const span = s.timelineEnd - s.timelineStart;
    if (media.kind === "image") {
      return { ...s, mediaId: media.id, source: { kind: "image" as const }, colorTag: media.colorTag };
    }
    const avail = media.duration ?? span;
    return {
      ...s,
      mediaId: media.id,
      source: { kind: "video" as const, in: 0, out: Math.min(span, avail) },
      colorTag: media.colorTag,
    };
  });
  return { ...edl, segments: segs };
}
