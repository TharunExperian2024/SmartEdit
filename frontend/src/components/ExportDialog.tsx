import { useProject } from "../state/projectStore";

export default function ExportDialog() {
  const edl = useProject((s) => s.edl);
  const render = useProject((s) => s.render);
  const runRender = useProject((s) => s.runRender);

  const disabled = !edl || edl.segments.length === 0;
  const busy = render != null && (render.status === "queued" || render.status === "running");

  return (
    <div className="export">
      <button className="btn primary block" disabled={disabled || busy} onClick={() => void runRender()}>
        {busy ? "Rendering…" : "⬇ Export 9:16 MP4"}
      </button>

      {render && (
        <div className="export-status">
          {render.status === "running" || render.status === "queued" ? (
            <div className="progress">
              <div className="progress-bar" style={{ width: `${Math.round(render.progress * 100)}%` }} />
              <span>{Math.round(render.progress * 100)}%</span>
            </div>
          ) : render.status === "done" && render.url ? (
            <a className="btn success block" href={render.url} download>
              ✓ Download video
            </a>
          ) : render.status === "error" ? (
            <div className="error-inline">Render failed: {render.error}</div>
          ) : null}
        </div>
      )}
    </div>
  );
}
