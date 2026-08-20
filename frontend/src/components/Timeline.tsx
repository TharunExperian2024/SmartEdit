import { useMemo, useRef } from "react";

import { useProject } from "../state/projectStore";
import { usePlayback } from "../state/playbackStore";
import { removeSegment, reorderSegment, snapToBeat, splitSegment, trimBoundary } from "../state/edlOps";
import { findActiveIndex } from "../playback/scheduler";
import type { EDL, Media, Segment } from "../types/edl";

const DRAG_THRESHOLD = 5; // px before a body-drag becomes a reorder

export default function Timeline() {
  const edl = useProject((s) => s.edl);
  const beatGrid = useProject((s) => s.beatGrid);
  const snapEnabled = useProject((s) => s.snapEnabled);
  const mediaMap = useProject((s) => s.mediaById());
  const trackRef = useRef<HTMLDivElement>(null);

  const total = edl?.totalDuration ?? 0;

  const beatMarks = useMemo(() => {
    if (!beatGrid || total <= 0) return [];
    return beatGrid.beats.map((b, i) => ({
      pct: ((b - beatGrid.regionStart) / total) * 100,
      downbeat: beatGrid.downbeatIndices.includes(i),
    }));
  }, [beatGrid, total]);

  if (!edl || edl.segments.length === 0) {
    return <div className="timeline-empty">Timeline appears here once arranged</div>;
  }

  const timeFromClientX = (clientX: number): number => {
    const rect = trackRef.current!.getBoundingClientRect();
    const frac = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
    return frac * total;
  };

  const seekTo = (clientX: number) => usePlayback.getState().seek(timeFromClientX(clientX));

  // --- trim (drag a boundary between two segments) ---
  const startTrim = (e: React.MouseEvent, boundaryIndex: number) => {
    e.stopPropagation();
    e.preventDefault();
    useProject.getState().pushHistory();
    const beats = beatGrid?.beats ?? [];
    const rs = beatGrid?.regionStart ?? 0;
    const onMove = (ev: MouseEvent) => {
      const t = snapToBeat(timeFromClientX(ev.clientX), beats, rs, snapEnabled);
      const cur = useProject.getState().edl;
      if (cur) useProject.getState().setEdl(trimBoundary(cur, boundaryIndex, t, mediaMap));
    };
    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  // --- body drag: click-to-seek OR drag-to-reorder ---
  const startBody = (e: React.MouseEvent, seg: Segment) => {
    e.stopPropagation(); // don't let the track's seek-on-mousedown also fire
    const startX = e.clientX;
    let dragging = false;
    const onMove = (ev: MouseEvent) => {
      if (!dragging && Math.abs(ev.clientX - startX) > DRAG_THRESHOLD) dragging = true;
    };
    const onUp = (ev: MouseEvent) => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
      const cur = useProject.getState().edl;
      if (!cur) return;
      if (dragging) {
        const target = findActiveIndex(cur.segments, timeFromClientX(ev.clientX));
        if (target >= 0) {
          useProject.getState().pushHistory();
          useProject.getState().setEdl(reorderSegment(cur, seg.id, target));
        }
      } else {
        seekTo(ev.clientX);
      }
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  const doSplit = (e: React.MouseEvent, seg: Segment) => {
    e.stopPropagation();
    const beats = beatGrid?.beats ?? [];
    const rs = beatGrid?.regionStart ?? 0;
    const t = snapToBeat(timeFromClientX(e.clientX), beats, rs, snapEnabled);
    const cur = useProject.getState().edl;
    if (cur) useProject.getState().commitEdl(splitSegment(cur, seg.id, t));
  };

  const doDelete = (e: React.MouseEvent, seg: Segment) => {
    e.stopPropagation();
    const cur = useProject.getState().edl;
    if (cur) useProject.getState().commitEdl(removeSegment(cur, seg.id));
  };

  return (
    <div className="timeline">
      <div className="timeline-track" ref={trackRef} onMouseDown={(e) => seekTo(e.clientX)}>
        {/* beat ruler */}
        <div className="beat-ruler">
          {beatMarks.map((m, i) => (
            <div
              key={i}
              className={m.downbeat ? "beat-tick downbeat" : "beat-tick"}
              style={{ left: `${m.pct}%` }}
            />
          ))}
        </div>

        {/* segment blocks */}
        <div className="segment-row">
          {edl.segments.map((seg, i) => (
            <SegmentBlock
              key={seg.id}
              seg={seg}
              index={i}
              total={total}
              media={mediaMap[seg.mediaId]}
              onBody={startBody}
              onTrimLeft={i > 0 ? (e) => startTrim(e, i - 1) : undefined}
              onTrimRight={i < edl.segments.length - 1 ? (e) => startTrim(e, i) : undefined}
              onSplit={doSplit}
              onDelete={doDelete}
            />
          ))}
        </div>

        <Playhead total={total} />
      </div>
      <TimelineLegend edl={edl} />
    </div>
  );
}

function SegmentBlock({
  seg,
  total,
  media,
  onBody,
  onTrimLeft,
  onTrimRight,
  onSplit,
  onDelete,
}: {
  seg: Segment;
  index: number;
  total: number;
  media: Media | undefined;
  onBody: (e: React.MouseEvent, seg: Segment) => void;
  onTrimLeft?: (e: React.MouseEvent) => void;
  onTrimRight?: (e: React.MouseEvent) => void;
  onSplit: (e: React.MouseEvent, seg: Segment) => void;
  onDelete: (e: React.MouseEvent, seg: Segment) => void;
}) {
  const widthPct = ((seg.timelineEnd - seg.timelineStart) / total) * 100;
  const tint = seg.colorTag ?? undefined;
  return (
    <div
      className={`segment ${seg.flowRole === "surprise" ? "surprise" : ""}`}
      style={{
        width: `${widthPct}%`,
        backgroundImage: media?.thumbUrl ? `url(${media.thumbUrl})` : undefined,
        borderTopColor: tint,
        borderTopWidth: tint ? 3 : 1,
      }}
      onMouseDown={(e) => onBody(e, seg)}
      onDoubleClick={(e) => onSplit(e, seg)}
      title={`${media?.filename ?? seg.mediaId} • ${(seg.timelineEnd - seg.timelineStart).toFixed(2)}s${
        seg.gapFill ? ` • ${seg.gapFill}` : ""
      }`}
    >
      {onTrimLeft && <div className="trim-handle left" onMouseDown={onTrimLeft} />}
      <div className="segment-label">
        {seg.source.kind === "image" ? "🖼" : "🎞"}
        {seg.gapFill && <span className="gap-badge">{seg.gapFill[0].toUpperCase()}</span>}
      </div>
      <button className="segment-del" onMouseDown={(e) => onDelete(e, seg)} title="Delete">
        ✕
      </button>
      {onTrimRight && <div className="trim-handle right" onMouseDown={onTrimRight} />}
    </div>
  );
}

function Playhead({ total }: { total: number }) {
  const time = usePlayback((s) => s.time);
  const pct = total > 0 ? (time / total) * 100 : 0;
  return <div className="playhead" style={{ left: `${pct}%` }} />;
}

function TimelineLegend({ edl }: { edl: EDL }) {
  const paceLabel =
    edl.pace.mode === "everyBar"
      ? "every bar"
      : edl.pace.mode === "subdivide"
        ? `${edl.pace.div}× beats`
        : `every ${edl.pace.n} beat${edl.pace.n > 1 ? "s" : ""}`;
  return (
    <div className="timeline-legend">
      <span>{edl.segments.length} cuts</span>
      <span>{paceLabel}</span>
      <span>flow: {edl.flow}</span>
      <span>seed: {edl.seed}</span>
      <span className="hint">click = seek · drag = reorder · edges = trim · dbl-click = split · ✕ = delete</span>
    </div>
  );
}
