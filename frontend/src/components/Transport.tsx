import { useProject } from "../state/projectStore";
import { usePlayback } from "../state/playbackStore";

const fmt = (t: number): string => {
  const m = Math.floor(t / 60);
  const s = Math.floor(t % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
};

export default function Transport() {
  const edl = useProject((s) => s.edl);
  const playing = usePlayback((s) => s.playing);
  const time = usePlayback((s) => s.time);
  const toggle = usePlayback((s) => s.toggle);
  const seek = usePlayback((s) => s.seek);

  const total = edl?.totalDuration ?? 0;
  const disabled = !edl || edl.segments.length === 0;

  return (
    <div className="transport">
      <button className="btn round" onClick={() => seek(0)} disabled={disabled} title="Restart">
        ⏮
      </button>
      <button className="btn round primary" onClick={toggle} disabled={disabled}>
        {playing ? "⏸" : "▶"}
      </button>
      <span className="mono time">
        {fmt(time)} / {fmt(total)}
      </span>
    </div>
  );
}
