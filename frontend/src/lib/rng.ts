// mulberry32 — a tiny deterministic PRNG. Kept bit-for-bit identical to the
// backend port (backend/app/core/rng.py) so a seed means the same thing on both
// sides. The server arranger is authoritative; this is here for seed display,
// client-side reroll suggestions, and Ken Burns preview parity.

export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function randomSeed(): number {
  return Math.floor(Math.random() * 0xffffffff);
}
