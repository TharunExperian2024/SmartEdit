import ArrangeBar from "./components/ArrangeBar";
import ExportDialog from "./components/ExportDialog";
import MediaBin from "./components/MediaBin";
import PreviewPlayer from "./components/PreviewPlayer";
import Timeline from "./components/Timeline";
import Transport from "./components/Transport";
import UploadPanel from "./components/UploadPanel";
import WaveformRegion from "./components/WaveformRegion";
import { useProject } from "./state/projectStore";

export default function App() {
  const error = useProject((s) => s.error);
  const clearError = useProject((s) => s.clearError);

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand">
          <span className="logo">◧</span> BeatCut
          <span className="tag">beat-synced auto-editor</span>
        </div>
      </header>

      {error && (
        <div className="banner error" onClick={clearError}>
          {error} <span className="dismiss">✕</span>
        </div>
      )}

      <div className="layout">
        <aside className="sidebar left">
          <h3>Media</h3>
          <UploadPanel />
          <MediaBin />
        </aside>

        <main className="center">
          <section className="music-section">
            <h3>Music & region</h3>
            <WaveformRegion />
          </section>

          <section className="stage">
            <PreviewPlayer />
            <Transport />
          </section>

          <section className="timeline-section">
            <h3>Timeline</h3>
            <Timeline />
          </section>
        </main>

        <aside className="sidebar right">
          <h3>Arrange</h3>
          <ArrangeBar />
          <h3>Export</h3>
          <ExportDialog />
        </aside>
      </div>
    </div>
  );
}
