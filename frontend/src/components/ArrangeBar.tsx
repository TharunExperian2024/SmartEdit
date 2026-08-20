import { useProject } from "../state/projectStore";
import type { FlowSetting, PaceSetting } from "../types/edl";

const PACE_OPTIONS: Record<string, PaceSetting> = {
  "every beat": { mode: "everyNBeats", n: 1 },
  "every 2 beats": { mode: "everyNBeats", n: 2 },
  "every 4 beats": { mode: "everyNBeats", n: 4 },
  "every bar": { mode: "everyBar" },
  "2× (half-beat)": { mode: "subdivide", div: 2 },
  "4× (quarter-beat)": { mode: "subdivide", div: 4 },
};

function paceKey(p: PaceSetting): string {
  if (p.mode === "everyBar") return "every bar";
  if (p.mode === "subdivide") return p.div === 4 ? "4× (quarter-beat)" : "2× (half-beat)";
  if (p.n === 1) return "every beat";
  if (p.n === 4) return "every 4 beats";
  return "every 2 beats";
}

const FLOWS: FlowSetting[] = ["random", "steady", "surprise"];

export default function ArrangeBar() {
  const store = useProject();
  const { beatGrid, pace, flow, crop, snapEnabled, past, future } = store;

  return (
    <div className="arrange-bar">
      {beatGrid && (
        <div className="grid-info">
          <strong>{beatGrid.tempoBpm.toFixed(0)} BPM</strong>
          <span>{beatGrid.beats.length} beats</span>
          {beatGrid.confidence < 0.5 && (
            <span className="warn">⚠ weak beat detection — try a clearer track</span>
          )}
        </div>
      )}

      <label className="field">
        <span>Pace</span>
        <select value={paceKey(pace)} onChange={(e) => store.setPace(PACE_OPTIONS[e.target.value])}>
          {Object.keys(PACE_OPTIONS).map((k) => (
            <option key={k} value={k}>
              {k}
            </option>
          ))}
        </select>
      </label>

      <label className="field">
        <span>Flow</span>
        <select value={flow} onChange={(e) => store.setFlow(e.target.value as FlowSetting)}>
          {FLOWS.map((f) => (
            <option key={f} value={f}>
              {f}
            </option>
          ))}
        </select>
      </label>

      <label className="field">
        <span>Fit</span>
        <select value={crop} onChange={(e) => store.setCrop(e.target.value as "centerCrop" | "fit")}>
          <option value="centerCrop">center-crop</option>
          <option value="fit">fit (letterbox)</option>
        </select>
      </label>

      <label className="checkbox">
        <input type="checkbox" checked={snapEnabled} onChange={store.toggleSnap} />
        <span>snap to beat</span>
      </label>

      <div className="btn-row">
        <button className="btn" onClick={store.reroll} disabled={!beatGrid} title="New random seed">
          🎲 Reroll
        </button>
        <button className="btn" onClick={store.undo} disabled={past.length === 0}>
          ↶ Undo
        </button>
        <button className="btn" onClick={store.redo} disabled={future.length === 0}>
          ↷ Redo
        </button>
      </div>
    </div>
  );
}
