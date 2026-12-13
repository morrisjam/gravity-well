import type { ClipFrame, ClipSegments } from './clipMapping';

// How a dunk reads in 3D. The dunked fighter is driven down into the well back first,
// jackknifed around the hit, hangs a beat at the bottom, then rights itself and climbs
// back out on its thrusters; the dunker leans into the screen as its strike lands, so the
// blow visibly drives the target down. Pure curves over the recovery's progress and the
// dunk clip's frames, so rewinds and replays land on the same pose.

const smoothstep = (t: number): number => {
  const x = Math.min(1, Math.max(0, t));
  return x * x * (3 - 2 * x);
};

/** Share of the recovery spent plunging, and where the climb back out starts. */
const PLUNGE_END = 0.45;
const CLIMB_START = 0.6;
/** Hold the impact facing through the first recoil, before tracking the opponent again. */
export const DUNK_RECOIL_END = 0.12;

/** Release the tip toward the camera as the body folds. Keeping both rotations
 * through the climb would put the head, torso and legs on top of one another. */
export function dunkedTiltWeight(progress: number): number {
  const start = 0.15;
  return 1 - smoothstep((progress - start) / (PLUNGE_END - start));
}

/** Depth into the well (0..1 of the plunge) over a dunked fighter's recovery progress. */
export function dunkedDepth(progress: number): number {
  if (progress <= 0) return 0;
  if (progress < PLUNGE_END) return 1 - (1 - progress / PLUNGE_END) ** 3;
  if (progress < CLIMB_START) return 1;
  return 1 - smoothstep((progress - CLIMB_START) / (1 - CLIMB_START));
}

/**
 * How far a dunked fighter is turned back-to-the-well (0..1): over at once on the hit,
 * righting itself as it starts to climb.
 */
export function dunkedFall(progress: number): number {
  if (progress <= 0) return 0;
  return Math.min(Math.min(1, progress / 0.08), 1 - smoothstep((progress - CLIMB_START) / 0.25));
}

/** Thrust while climbing back out (0..1): strongest as the climb starts, easing near the top. */
export function dunkedClimb(progress: number): number {
  if (progress < CLIMB_START - 0.05) return 0;
  return smoothstep((progress - CLIMB_START + 0.05) / 0.08) * (1 - 0.6 * smoothstep((progress - CLIMB_START) / (1 - CLIMB_START)));
}

/**
 * How far the dunker leans into the screen (0..1) at a frame of its dunk clip: rising
 * over the last frames of the wind-up, held through the strike, eased off in the recovery.
 */
export function dunkDrive(pose: ClipFrame, segments: ClipSegments): number {
  const { clip, startup, active, recovery } = segments.dunk;
  if (pose.clip !== clip) return 0;
  const impact = startup[1];
  const windUp = impact - 5;
  const hold = active[1] + 3;
  const release = recovery[0] + (recovery[1] - recovery[0]) * 0.5;
  const frame = pose.frame;
  if (frame <= windUp || frame >= release) return 0;
  if (frame < impact) return smoothstep((frame - windUp) / (impact - windUp));
  if (frame <= hold) return 1;
  return 1 - smoothstep((frame - hold) / (release - hold));
}
