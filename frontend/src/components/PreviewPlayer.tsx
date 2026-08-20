import { useEffect, useRef } from "react";

import { useProject } from "../state/projectStore";
import { usePlayback } from "../state/playbackStore";
import {
  findActiveIndex,
  kenBurnsStyle,
  segmentProgress,
  videoSourceTime,
} from "../playback/scheduler";
import type { Media } from "../types/edl";

const DRIFT_TOLERANCE = 0.1; // seconds before we re-seek a playing video

export default function PreviewPlayer() {
  const audioRef = useRef<HTMLAudioElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const imgRef = useRef<HTMLImageElement>(null);
  const lastVideoMedia = useRef<string | null>(null);
  const lastImgMedia = useRef<string | null>(null);
  const activeSegId = useRef<string | null>(null);

  // Latest state mirrored into refs so the rAF loop never reads stale closures.
  const edl = useProject((s) => s.edl);
  const region = useProject((s) => s.region);
  const audio = useProject((s) => s.audio);
  const mediaMap = useProject((s) => s.mediaById());
  const ref = useRef({ edl, region, audio, mediaMap });
  ref.current = { edl, region, audio, mediaMap };

  const playing = usePlayback((s) => s.playing);
  const seekNonce = usePlayback((s) => s.seekNonce);

  // The animation loop: audio is the master clock; we drive video/img from it.
  useEffect(() => {
    let raf = 0;
    const tick = () => {
      const { edl, region, mediaMap } = ref.current;
      const a = audioRef.current;
      if (edl && region && a) {
        const outTime = Math.max(0, a.currentTime - region.start);
        usePlayback.getState().setTime(Math.min(outTime, edl.totalDuration));

        if (outTime >= edl.totalDuration - 0.02 && !a.paused) {
          a.pause();
          usePlayback.getState().pause();
        }
        renderFrame(outTime, mediaMap);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function renderFrame(outTime: number, mediaMap: Record<string, Media>) {
    const { edl } = ref.current;
    const video = videoRef.current;
    const img = imgRef.current;
    if (!edl || !video || !img) return;
    if (edl.segments.length === 0) return;

    const idx = findActiveIndex(edl.segments, outTime);
    if (idx < 0) return;
    const seg = edl.segments[idx];
    const media = mediaMap[seg.mediaId];
    if (!media) return;

    const changed = seg.id !== activeSegId.current;
    activeSegId.current = seg.id;

    if (seg.source.kind === "image") {
      video.style.opacity = "0";
      img.style.opacity = "1";
      if (lastImgMedia.current !== media.id) {
        img.src = media.url;
        lastImgMedia.current = media.id;
      }
      if (seg.kenBurns) {
        const st = kenBurnsStyle(seg.kenBurns, segmentProgress(seg, outTime));
        img.style.transform = st.transform;
        img.style.transformOrigin = st.transformOrigin;
      } else {
        img.style.transform = "none";
      }
      return;
    }

    // video segment
    img.style.opacity = "0";
    video.style.opacity = "1";
    if (lastVideoMedia.current !== media.id) {
      video.src = media.url;
      lastVideoMedia.current = media.id;
    }
    const expected = videoSourceTime(seg, outTime);
    if (changed) {
      video.playbackRate = seg.playbackRate || 1;
      try {
        video.currentTime = expected;
      } catch {
        /* seeking before metadata is fine; it'll catch up */
      }
      if (usePlayback.getState().playing) void video.play().catch(() => {});
    } else if (Math.abs(video.currentTime - expected) > DRIFT_TOLERANCE) {
      try {
        video.currentTime = expected;
      } catch {
        /* ignore */
      }
    }
  }

  // Play / pause.
  useEffect(() => {
    const a = audioRef.current;
    const v = videoRef.current;
    const { region, edl } = ref.current;
    if (!a) return;
    if (playing) {
      // align the audio element to the selected region + current playhead
      if (region) {
        let t = usePlayback.getState().time;
        if (edl && t >= edl.totalDuration - 0.02) t = 0; // restart from the top
        a.currentTime = region.start + t;
        usePlayback.getState().setTime(t);
        activeSegId.current = null; // refresh visible media
      }
      void a.play().catch(() => {});
      if (v && lastVideoMedia.current) void v.play().catch(() => {});
    } else {
      a.pause();
      if (v) v.pause();
    }
  }, [playing]);

  // Seek requests.
  useEffect(() => {
    const a = audioRef.current;
    const { region } = ref.current;
    const target = usePlayback.getState().seekTarget;
    if (a && region && target != null) {
      a.currentTime = region.start + target;
      activeSegId.current = null; // force media refresh on next frame
    }
  }, [seekNonce]);

  const hasEdl = edl && edl.segments.length > 0;

  return (
    <div className="preview">
      <div className="preview-frame">
        {!hasEdl && <div className="preview-empty">Preview appears here once arranged</div>}
        <video
          ref={videoRef}
          className="preview-media"
          muted
          playsInline
          preload="auto"
          style={{ opacity: 0 }}
        />
        <img ref={imgRef} className="preview-media" alt="" style={{ opacity: 0 }} />
      </div>
      {audio && <audio ref={audioRef} src={audio.url} preload="auto" />}
    </div>
  );
}
