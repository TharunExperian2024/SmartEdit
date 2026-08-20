import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The frontend talks to the FastAPI backend on :8000. We proxy the API paths in
// dev so the browser sees a single origin (no CORS surprises, and <video> src
// like /files/{id} just works).
const API = "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/media": API,
      "/files": API,
      "/analyze": API,
      "/arrange": API,
      "/render": API,
      "/renders": API,
      "/projects": API,
      "/health": API,
    },
  },
});
