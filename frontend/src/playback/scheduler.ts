// Preview scheduling helpers. The preview never re-renders video: one <audio>
// element is the master clock, and at each animation frame we look up which
// segment is active and where inside its source media we should be. Rendering
// (the <video>/<img> swap) is done by the PreviewPlayer component.

import type { KenBurns, Segment } from "../types/edl";

/** Binary search for the segment active at output time `t` (start <= t < end). */
export function findActiveIndex(segments: Segment[], t: number): number {
  let lo = 0;
  let hi = segments.length - 1;
  let ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (segments[mid].timelineStart <= t) {
      ans = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  if (ans >= 0 && t < segments[ans].timelineEnd) return ans;
  // clamp to last segment at the very end of the timeline
  if (ans >= 0 && ans === segments.length - 1) return ans;
  return ans >= 0 ? ans : (segments.length ? 0 : -1);
}

/** The source-media time to seek a video segment to for output time `t`. */
export function videoSourceTime(seg: Segment, t: number): number {
  if (seg.source.kind !== "video") return 0;
  const offset = (t - seg.timelineStart) * seg.playbackRate; // rate<1 => slow-mo
  const raw = seg.source.in + offset;
  // 'hold'/'freeze' clamp to the last available source frame
  return Math.min(raw, seg.source.out);
}

const easeInOut = (p: number): number =>
  p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;

const lerp = (a: number, b: number, p: number): number => a + (b - a) * p;

export interface KbStyle {
  transform: string;
  transformOrigin: string;
}

/**
 * CSS transform approximating the FFmpeg zoompan for preview parity: scale by
 * 1/width and anchor the zoom at the (interpolated) rect centre.
 */
export function kenBurnsStyle(kb: KenBurns, progress: number): KbStyle {
  const p = kb.easing === "linear" ? progress : easeInOut(progress);
  const x = lerp(kb.fromRect[0], kb.toRect[0], p);
  const y = lerp(kb.fromRect[1], kb.toRect[1], p);
  const w = lerp(kb.fromRect[2], kb.toRect[2], p);
  const h = lerp(kb.fromRect[3], kb.toRect[3], p);
  const cx = x + w / 2;
  const cy = y + h / 2;
  const scale = 1 / Math.max(w, 1e-3);
  return {
    transform: `scale(${scale.toFixed(4)})`,
    transformOrigin: `${(cx * 100).toFixed(2)}% ${(cy * 100).toFixed(2)}%`,
  };
}

/** Progress (0..1) through a segment at output time `t`. */
export function segmentProgress(seg: Segment, t: number): number {
  const span = seg.timelineEnd - seg.timelineStart;
  if (span <= 0) return 0;
  return Math.max(0, Math.min(1, (t - seg.timelineStart) / span));
}
