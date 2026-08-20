import { useEffect, useRef, useState } from "react";

import { useProject } from "../state/projectStore";

const BARS = 600;
const CANVAS_H = 84;
const MIN_REGION = 1.0; // seconds

export default function WaveformRegion() {
  const audio = useProject((s) => s.audio);
  const region = useProject((s) => s.region);
  const setRegion = useProject((s) => s.setRegion);
  const analyze = useProject((s) => s.analyze);
  const analyzing = useProject((s) => s.busy.analyzing);

  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [peaks, setPeaks] = useState<number[] | null>(null);

  // Decode the track and compute a peak envelope for drawing.
  useEffect(() => {
    setPeaks(null);
    if (!audio) return;
    let cancelled = false;
    (async () => {
      try {
        const buf = await (await fetch(audio.url)).arrayBuffer();
        const Ctx =
          window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        const ctx = new Ctx();
        const decoded = await ctx.decodeAudioData(buf);
        const data = decoded.getChannelData(0);
        const block = Math.floor(data.length / BARS) || 1;
        const out: number[] = [];
        for (let i = 0; i < BARS; i++) {
          let peak = 0;
          for (let j = 0; j < block; j++) {
            const v = Math.abs(data[i * block + j] || 0);
            if (v > peak) peak = v;
          }
          out.push(peak);
        }
        void ctx.close();
        if (!cancelled) setPeaks(out);
      } catch {
        if (!cancelled) setPeaks([]); // fall back to a plain bar
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [audio]);

  // Draw waveform + region shading.
  useEffect(() => {
    const canvas = canvasRef.current;
    const wrap = wrapRef.current;
    if (!canvas || !wrap || !audio) return;
    const width = wrap.clientWidth;
    canvas.width = width;
    canvas.height = CANVAS_H;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, width, CANVAS_H);
    const mid = CANVAS_H / 2;
    const startX = region ? (region.start / audio.duration) * width : 0;
    const endX = region ? (region.end / audio.duration) * width : width;

    if (peaks && peaks.length) {
      const bw = width / peaks.length;
      for (let i = 0; i < peaks.length; i++) {
        const x = i * bw;
        const h = Math.max(1, peaks[i] * (CANVAS_H - 6));
        ctx.fillStyle = x >= startX && x <= endX ? "#38bdf8" : "#3a4657";
        ctx.fillRect(x, mid - h / 2, Math.max(1, bw - 0.5), h);
      }
    } else {
      ctx.fillStyle = "#3a4657";
      ctx.fillRect(0, mid - 2, width, 4);
    }
  }, [peaks, region, audio]);

  if (!audio) {
    return <div className="waveform-empty">Upload a music track to pick a region</div>;
  }

  const dur = audio.duration;
  const startPct = ((region?.start ?? 0) / dur) * 100;
  const endPct = ((region?.end ?? dur) / dur) * 100;

  const timeFromX = (clientX: number) => {
    const rect = wrapRef.current!.getBoundingClientRect();
    const frac = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
    return frac * dur;
  };

  const dragHandle = (side: "start" | "end") => (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const onMove = (ev: MouseEvent) => {
      const t = timeFromX(ev.clientX);
      const r = useProject.getState().region ?? { start: 0, end: dur };
      if (side === "start") setRegion(Math.min(t, r.end - MIN_REGION), r.end);
      else setRegion(r.start, Math.max(t, r.start + MIN_REGION));
    };
    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  return (
    <div className="waveform">
      <div className="waveform-canvas-wrap" ref={wrapRef}>
        <canvas ref={canvasRef} className="waveform-canvas" />
        <div className="region-overlay" style={{ left: `${startPct}%`, width: `${endPct - startPct}%` }} />
        <div className="region-handle" style={{ left: `${startPct}%` }} onMouseDown={dragHandle("start")} />
        <div className="region-handle" style={{ left: `${endPct}%` }} onMouseDown={dragHandle("end")} />
      </div>
      <div className="waveform-controls">
        <span className="mono">
          {(region?.start ?? 0).toFixed(1)}s → {(region?.end ?? dur).toFixed(1)}s (
          {((region?.end ?? dur) - (region?.start ?? 0)).toFixed(1)}s)
        </span>
        <button className="btn primary" disabled={analyzing} onClick={() => void analyze()}>
          {analyzing ? "Detecting beats…" : "Detect beats & arrange"}
        </button>
      </div>
    </div>
  );
}
