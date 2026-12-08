import type { MoveFrameData } from '../../sim/moveData';
import { SIMULATION_FRAME_RATE_HZ } from '../../sim/moveData';
import type { PlayerRenderSnapshot } from '../../sim/types';

// Maps a fighter's presentation state to a pose in the rig's baked clips. Pure and driven
// only by the snapshot and game time, so rollback rewinds and replay seeks land on the
// same pose. Clip segments are frame ranges in the Blender clips (24 fps, first frame 1),
// stretched to the move's real phase lengths so the strike lands on the active frames.

export const CLIP_FPS = 24;
// Short blends keep gameplay reads crisp; attack startups snap in fastest.
const BLEND_SECONDS = 0.08;
const ATTACK_BLEND_SECONDS = 0.04;
// Matches BREAK_FLASH_SECONDS in the simulation, which drives break.active.
const BREAK_SECONDS = 0.28;
// The dunked clip covers the plunge; the recover clip's wing snaps open as the climb starts
// (dunkMotion.ts).
const DUNKED_SHARE = 0.5;

type Range = readonly [number, number];

/** Where each gameplay phase lives in one character's baked clips. */
export interface ClipSegments {
  idle: { clip: string; frames: number };
  boost: { clip: string; frames: number };
  helpless: { clip: string; frames: number };
  launch: { clip: string; startup: Range; active: Range; recovery: Range };
  dunk: { clip: string; startup: Range; active: Range; recovery: Range };
  /** `guard` holds a block special (Vanguard's Bastion); movement specials have none. */
  special: { clip: string; startup: Range; active: Range; guard?: Range; recovery: Range };
  parry: { clip: string; active: Range; hold: Range };
  break: { clip: string; active: Range };
  dunked: { clip: string; range: Range };
  recover: { clip: string; range: Range };
}

/** Frame ranges for Vanguard's rig (art/source/blender/vanguard_model_v2.py). */
export const VANGUARD_SEGMENTS: ClipSegments = {
  idle: { clip: 'VG_idle', frames: 48 },
  boost: { clip: 'VG_boost', frames: 24 },
  helpless: { clip: 'VG_helpless', frames: 48 },
  launch: { clip: 'VG_launch', startup: [3, 10], active: [10, 14], recovery: [14, 36] },
  dunk: { clip: 'VG_dunk', startup: [2, 17], active: [17, 21], recovery: [21, 48] },
  special: { clip: 'VG_bastion', startup: [1, 7], active: [7, 12], guard: [12, 28], recovery: [28, 44] },
  parry: { clip: 'VG_parry', active: [1, 14], hold: [14, 28] },
  break: { clip: 'VG_break', active: [1, 14] },
  dunked: { clip: 'VG_dunked', range: [1, 24] },
  recover: { clip: 'VG_recover', range: [1, 30] },
};

/** Frame ranges for Duelist's rig, the Hollow (art/source/blender/duelist_model_v1.py). */
export const DUELIST_SEGMENTS: ClipSegments = {
  idle: { clip: 'DU_idle', frames: 36 },
  boost: { clip: 'DU_boost', frames: 24 },
  helpless: { clip: 'DU_helpless', frames: 48 },
  launch: { clip: 'DU_launch', startup: [3, 8], active: [8, 12], recovery: [12, 32] },
  dunk: { clip: 'DU_dunk', startup: [2, 18], active: [18, 22], recovery: [22, 48] },
  special: { clip: 'DU_dash', startup: [1, 4], active: [4, 10], recovery: [10, 26] },
  parry: { clip: 'DU_parry', active: [1, 12], hold: [12, 26] },
  break: { clip: 'DU_break', active: [1, 14] },
  dunked: { clip: 'DU_dunked', range: [1, 24] },
  recover: { clip: 'DU_recover', range: [1, 30] },
};

/** Clip segments for each character with a rigged model. */
export const CLIP_SEGMENTS: Readonly<Record<string, ClipSegments>> = {
  vanguard: VANGUARD_SEGMENTS,
  duelist: DUELIST_SEGMENTS,
};

/** Phase lengths in seconds, from the character's move frame data. */
export interface PhaseTimings {
  launchStartup: number;
  launchActive: number;
  launchRecovery: number;
  dunkStartup: number;
  dunkActive: number;
  dunkRecovery: number;
  parryActive: number;
  specialStartup: number;
  specialActive: number;
  specialGuard: number;
  specialRecovery: number;
}

export function phaseTimingsFromMoves(moves: MoveFrameData): PhaseTimings {
  const seconds = (frames: number) => Math.max(1, frames) / SIMULATION_FRAME_RATE_HZ;
  const guardFrames = moves.special.block?.guardFrames ?? moves.special.timing.activeFrames;
  return {
    launchStartup: seconds(moves.launch.startupFrames),
    launchActive: seconds(moves.launch.activeFrames),
    launchRecovery: seconds((moves.launch.recoveryOnHitFrames + moves.launch.recoveryOnWhiffFrames) / 2),
    dunkStartup: seconds(moves.dunk.startupFrames),
    dunkActive: seconds(moves.dunk.activeFrames),
    dunkRecovery: seconds((moves.dunk.recoveryOnHitFrames + moves.dunk.recoveryOnWhiffFrames) / 2),
    parryActive: seconds(moves.parry.activeFrames),
    specialStartup: seconds(moves.special.timing.startupFrames),
    specialActive: seconds(moves.special.timing.activeFrames),
    specialGuard: seconds(guardFrames - moves.special.timing.activeFrames),
    specialRecovery: seconds(moves.special.timing.recoveryFrames),
  };
}

export interface ClipFrame {
  clip: string;
  /** Fractional clip frame, counted from 1. */
  frame: number;
}

export interface ClipBlend {
  current: ClipFrame;
  /** The pose being blended out of, frozen where it was left, or null. */
  previous: ClipFrame | null;
  /** Weight of `current`; `previous` takes the rest. */
  weight: number;
  /** True when the timeline jumped (rewind, seek, long gap): transient effects should reset. */
  reset: boolean;
}

export interface ClipMemory {
  state: string | null;
  stateStartedAt: number;
  lastGameTime: number | null;
  lastElapsed: number | null;
  lastAttack: 'launch' | 'dunk' | 'special' | null;
  current: ClipFrame | null;
  previous: ClipFrame | null;
  switchedAt: number;
  blendSeconds: number;
  seatOffset: number;
}

export function createClipMemory(seatOffset = 0): ClipMemory {
  return {
    state: null,
    stateStartedAt: 0,
    lastGameTime: null,
    lastElapsed: null,
    lastAttack: null,
    current: null,
    previous: null,
    switchedAt: 0,
    blendSeconds: BLEND_SECONDS,
    seatOffset,
  };
}

type FighterSnapshot = Pick<PlayerRenderSnapshot, 'presentationAction' | 'presentationPhase' | 'presentationElapsedSeconds' | 'recovering' | 'recoveryProgress'>;

function through(range: Range, progress: number): number {
  const t = Math.min(1, Math.max(0, progress));
  return range[0] + (range[1] - range[0]) * t;
}

/**
 * The dunked clip's timing over the plunge: the hit lands at once, the jackknife (limbs
 * thrown forward around the blow) holds while the fighter is driven down, and it curls
 * up just before the recover clip's wing snaps open. Both rigs key the hit at frame 3, its
 * overshoot at 6 and the curl at 18 of 24.
 */
function dunkedShape(t: number): number {
  if (t < 0.15) return (t / 0.15) * 0.2;
  if (t < 0.8) return 0.2 + ((t - 0.15) / 0.65) * 0.15;
  return 0.35 + ((Math.min(1, t) - 0.8) / 0.2) * 0.65;
}

function loopFrame(seconds: number, frames: number): number {
  return 1 + (((seconds * CLIP_FPS) % frames) + frames) % frames;
}

/** The clip pose for one state, given seconds spent in it. */
export function poseForState(
  own: FighterSnapshot,
  elapsed: number,
  gameTime: number,
  memory: ClipMemory,
  timings: PhaseTimings,
  s: ClipSegments = VANGUARD_SEGMENTS,
): ClipFrame {
  const key = `${own.presentationAction}.${own.presentationPhase}`;
  switch (key) {
    case 'boost.sustain':
      return { clip: s.boost.clip, frame: loopFrame(elapsed, s.boost.frames) };
    case 'helpless.sustain':
      return { clip: s.helpless.clip, frame: loopFrame(elapsed, s.helpless.frames) };
    case 'launch.startup':
      return { clip: s.launch.clip, frame: through(s.launch.startup, elapsed / timings.launchStartup) };
    case 'launch.active':
      return { clip: s.launch.clip, frame: through(s.launch.active, elapsed / timings.launchActive) };
    case 'dunk.startup':
      return { clip: s.dunk.clip, frame: through(s.dunk.startup, elapsed / timings.dunkStartup) };
    case 'dunk.active':
      return { clip: s.dunk.clip, frame: through(s.dunk.active, elapsed / timings.dunkActive) };
    case 'special.startup':
      return { clip: s.special.clip, frame: through(s.special.startup, elapsed / timings.specialStartup) };
    case 'special.active':
      return { clip: s.special.clip, frame: through(s.special.active, elapsed / timings.specialActive) };
    case 'parry.active':
    case 'parry.startup':
      // A block special (Guard Bastion) finishes as a timed guard reported as parry; keep
      // the wall planted. Movement specials have no guard, so their parries play normally.
      if (memory.lastAttack === 'special' && s.special.guard) return { clip: s.special.clip, frame: through(s.special.guard, elapsed / timings.specialGuard) };
      if (elapsed <= timings.parryActive) return { clip: s.parry.clip, frame: through(s.parry.active, elapsed / timings.parryActive) };
      return { clip: s.parry.clip, frame: Math.min(s.parry.hold[1], s.parry.hold[0] + (elapsed - timings.parryActive) * CLIP_FPS) };
    case 'break.active':
      return { clip: s.break.clip, frame: through(s.break.active, elapsed / BREAK_SECONDS) };
    case 'attack_recovery.recovery':
      if (memory.lastAttack === 'launch') return { clip: s.launch.clip, frame: through(s.launch.recovery, elapsed / timings.launchRecovery) };
      if (memory.lastAttack === 'dunk') return { clip: s.dunk.clip, frame: through(s.dunk.recovery, elapsed / timings.dunkRecovery) };
      if (memory.lastAttack === 'special') return { clip: s.special.clip, frame: through(s.special.recovery, elapsed / timings.specialRecovery) };
      break;
    case 'recover.recovery': {
      // Dunked for the first part of the recovery arc, then righting into the hover.
      const progress = own.recovering > 0 ? own.recoveryProgress : 1;
      if (progress < DUNKED_SHARE) return { clip: s.dunked.clip, frame: through(s.dunked.range, dunkedShape(progress / DUNKED_SHARE)) };
      return { clip: s.recover.clip, frame: through(s.recover.range, (progress - DUNKED_SHARE) / (1 - DUNKED_SHARE)) };
    }
    default:
      break;
  }
  return { clip: s.idle.clip, frame: loopFrame(gameTime + memory.seatOffset, s.idle.frames) };
}

function attackOf(key: string): ClipMemory['lastAttack'] | undefined {
  if (key.startsWith('launch.')) return 'launch';
  if (key.startsWith('dunk.')) return 'dunk';
  if (key.startsWith('special.')) return 'special';
  if (key.startsWith('parry.') || key.startsWith('attack_recovery.')) return undefined; // keep the attack that led here
  return null;
}

/** Advance the memory to this snapshot and return the pose blend to apply. */
export function advanceClipMemory(memory: ClipMemory, own: FighterSnapshot, gameTime: number, timings: PhaseTimings, segments: ClipSegments = VANGUARD_SEGMENTS): ClipBlend {
  const key = `${own.presentationAction}.${own.presentationPhase}`;
  const reset = memory.lastGameTime === null || gameTime < memory.lastGameTime || gameTime - memory.lastGameTime > 0.25;
  const restarted = key === memory.state
    && own.presentationElapsedSeconds !== undefined
    && memory.lastElapsed !== null
    && own.presentationElapsedSeconds < memory.lastElapsed;
  if (reset || key !== memory.state || restarted) {
    memory.stateStartedAt = gameTime - (own.presentationElapsedSeconds ?? 0);
    const attack = attackOf(key);
    if (attack !== undefined) memory.lastAttack = attack;
    else if (reset) memory.lastAttack = null;
    memory.state = key;
  }
  const elapsed = own.presentationElapsedSeconds ?? Math.max(0, gameTime - memory.stateStartedAt);
  const pose = poseForState(own, elapsed, gameTime, memory, timings, segments);
  if (reset) {
    memory.previous = null;
  } else if (memory.current && pose.clip !== memory.current.clip) {
    memory.previous = memory.current;
    memory.switchedAt = gameTime;
    memory.blendSeconds = attackOf(key) ? ATTACK_BLEND_SECONDS : BLEND_SECONDS;
  }
  memory.current = pose;
  memory.lastGameTime = gameTime;
  memory.lastElapsed = own.presentationElapsedSeconds ?? null;
  const weight = memory.previous ? Math.min(1, (gameTime - memory.switchedAt) / memory.blendSeconds) : 1;
  if (weight >= 1) memory.previous = null;
  return { current: pose, previous: memory.previous, weight, reset };
}
