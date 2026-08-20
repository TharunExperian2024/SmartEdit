import { useRef, useState } from "react";

import { useProject } from "../state/projectStore";

export default function UploadPanel() {
  const upload = useProject((s) => s.upload);
  const uploading = useProject((s) => s.busy.uploading);
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);

  const pick = (files: FileList | null) => {
    if (files && files.length) void upload(Array.from(files));
  };

  return (
    <div
      className={`upload ${dragOver ? "drag-over" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragOver(false);
        pick(e.dataTransfer.files);
      }}
      onClick={() => inputRef.current?.click()}
    >
      <input
        ref={inputRef}
        type="file"
        multiple
        accept="video/*,image/*,audio/*"
        style={{ display: "none" }}
        onChange={(e) => pick(e.target.files)}
      />
      <div className="upload-icon">⬆</div>
      <div className="upload-text">
        {uploading ? "Uploading…" : "Drop footage, photos & one music track"}
      </div>
      <div className="upload-sub">or click to browse</div>
    </div>
  );
}
