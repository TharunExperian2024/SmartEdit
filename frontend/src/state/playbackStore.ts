import { create } from "zustand";

// Playback clock, deliberately separate from the project store so that
// per-frame time updates only re-render the playhead, not the whole timeline.

interface PlaybackState {
  time: number; // output-relative seconds
  playing: boolean;
  seekTarget: number | null; // set to request a seek; PreviewPlayer consumes it
  seekNonce: number;

  setTime: (t: number) => void;
  play: () => void;
  pause: () => void;
  toggle: () => void;
  seek: (t: number) => void;
}

export const usePlayback = create<PlaybackState>((set) => ({
  time: 0,
  playing: false,
  seekTarget: null,
  seekNonce: 0,

  setTime: (time) => set({ time }),
  play: () => set({ playing: true }),
  pause: () => set({ playing: false }),
  toggle: () => set((s) => ({ playing: !s.playing })),
  seek: (t) => set((s) => ({ seekTarget: t, seekNonce: s.seekNonce + 1, time: t })),
}));
