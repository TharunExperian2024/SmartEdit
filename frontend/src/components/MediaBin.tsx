import { useProject } from "../state/projectStore";
import type { Media } from "../types/edl";

// A small fixed palette for the optional relevancy color tags.
const PALETTE = ["#ef4444", "#f59e0b", "#22c55e", "#3b82f6", "#a855f7", "#ec4899"];

export default function MediaBin() {
  const media = useProject((s) => s.media);
  const setColorTag = useProject((s) => s.setColorTag);
  const removeMedia = useProject((s) => s.removeMedia);

  if (media.length === 0) {
    return <div className="bin-empty">No footage yet</div>;
  }

  return (
    <div className="bin">
      {media.map((m) => (
        <MediaCard key={m.id} media={m} onColor={setColorTag} onRemove={removeMedia} />
      ))}
    </div>
  );
}

function MediaCard({
  media,
  onColor,
  onRemove,
}: {
  media: Media;
  onColor: (id: string, c: string | null) => void;
  onRemove: (id: string) => void;
}) {
  return (
    <div className="bin-card" style={{ outline: media.colorTag ? `2px solid ${media.colorTag}` : undefined }}>
      <div className="bin-thumb" style={{ backgroundImage: `url(${media.thumbUrl})` }}>
        <span className="bin-kind">{media.kind === "image" ? "IMG" : "VID"}</span>
        {media.duration != null && <span className="bin-dur">{media.duration.toFixed(1)}s</span>}
        <button className="bin-remove" onClick={() => onRemove(media.id)} title="Remove">
          ✕
        </button>
      </div>
      <div className="bin-name" title={media.filename}>
        {media.filename}
      </div>
      <div className="swatches">
        {PALETTE.map((c) => (
          <button
            key={c}
            className={`swatch ${media.colorTag === c ? "active" : ""}`}
            style={{ background: c }}
            onClick={() => onColor(media.id, media.colorTag === c ? null : c)}
            title="Tag relevancy"
          />
        ))}
        {media.colorTag && (
          <button className="swatch clear" onClick={() => onColor(media.id, null)} title="Clear tag">
            ⌀
          </button>
        )}
      </div>
    </div>
  );
}
