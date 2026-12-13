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
// Settling into or out of the rest pose takes its time: a drop into the stance, not a snap.
const REST_BLEND_SECONDS = 0.3;
// Matches BREAK_FLASH_SECONDS in the simulation, which drives break.active.
const BREAK_SECONDS = 0.28;
// The dunked clip covers the plunge and the recover clip the climb (dunkMotion.ts); both
// are authored at that pace, with the wing snapping open as the climb starts.
const DUNKED_SHARE = 0.5;

type Range = readonly [number, number];

// Align the first active sample of every launch and dunk with its impact
// cue. A first-tick hit can end the active phase immediately.
/** Where each gameplay phase lives in one character's baked clips. */
export interface ClipSegments {
  idle: { clip: string; frames: number };
  /** Held instead of `idle` when the fighter is completely at rest; without it, idle plays. */
  rest?: { clip: string; frames: number };
  /** Played once, at its own pace, as the fighter leaves rest (the Bell's lids open on "Engage"). */
  wake?: { clip: string; frames: number };
  boost: { clip: string; frames: number };
  helpless: { clip: string; frames: number; returnToIdleSeconds?: number };
  launch: { clip: string; startup: Range; active: Range; recovery: Range };
  dunk: { clip: string; startup: Range; active: Range; recovery: Range };
  /**
   * `guard` holds a block special (Vanguard's Bastion); movement specials have none.
   * `arrive` splits a Void Step's active frames: `active` plays through the void (the body
   * hidden) and `arrive` through the rest, the reappearance behind the target.
   */
  special: { clip: string; startup: Range; active: Range; guard?: Range; arrive?: Range; recovery: Range };
  parry: { clip: string; active: Range; hold: Range };
  /** Animate the outgoing guard when the sim returns to idle without recovery. */
  wingReturn?: { parryEnd: number; seconds: number };
  break: { clip: string; active: Range };
  dunked: { clip: string; range: Range };
  recover: { clip: string; range: Range };
  /** Directional movement loops, blended by the heading relative to the facing. */
  move: { forward: string; back: string; up: string; down: string; frames: number };
}

/** Frame ranges for Vanguard's rig (art/source/blender/vanguard_model_v2.py). */
export const VANGUARD_SEGMENTS: ClipSegments = {
  idle: { clip: 'VG_idle', frames: 48 },
  rest: { clip: 'VG_rest', frames: 48 },
  boost: { clip: 'VG_boost', frames: 24 },
  helpless: { clip: 'VG_helpless', frames: 48 },
  launch: { clip: 'VG_launch', startup: [3, 13], active: [13, 14], recovery: [14, 36] },
  dunk: { clip: 'VG_dunk', startup: [2, 20], active: [20, 21], recovery: [21, 48] },
  special: { clip: 'VG_bastion', startup: [1, 7], active: [7, 12], guard: [12, 28], recovery: [28, 44] },
  parry: { clip: 'VG_parry', active: [1, 14], hold: [14, 28] },
  wingReturn: { parryEnd: 40, seconds: 0.20 },
  break: { clip: 'VG_break', active: [1, 14] },
  dunked: { clip: 'VG_dunked', range: [1, 17] },
  recover: { clip: 'VG_recover', range: [1, 18] },
  move: { forward: 'VG_move_forward', back: 'VG_move_back', up: 'VG_move_up', down: 'VG_move_down', frames: 24 },
};

/** Frame ranges for Duelist's rig, the Hollow (art/source/blender/duelist_model_v1.py). */
export const DUELIST_SEGMENTS: ClipSegments = {
  idle: { clip: 'DU_idle', frames: 36 },
  boost: { clip: 'DU_boost', frames: 24 },
  // Give the paired wings time to fold as the Duelist turns out of a tumble.
  helpless: { clip: 'DU_helpless', frames: 48, returnToIdleSeconds: 0.18 },
  launch: { clip: 'DU_launch', startup: [3, 10], active: [10, 12], recovery: [12, 32] },
  dunk: { clip: 'DU_dunk', startup: [2, 20], active: [20, 22], recovery: [22, 48] },
  special: { clip: 'DU_dash', startup: [1, 4], active: [4, 10], recovery: [10, 26] },
  parry: { clip: 'DU_parry', active: [1, 12], hold: [12, 26] },
  break: { clip: 'DU_break', active: [1, 14] },
  dunked: { clip: 'DU_dunked', range: [1, 17] },
  recover: { clip: 'DU_recover', range: [1, 18] },
  move: { forward: 'DU_move_forward', back: 'DU_move_back', up: 'DU_move_up', down: 'DU_move_down', frames: 24 },
};

/** Frame ranges for the Abyssal's rig (art/source/blender/abyssal_model_v1.py). */
export const ABYSSAL_SEGMENTS: ClipSegments = {
  idle: { clip: 'AB_idle', frames: 48 },
  boost: { clip: 'AB_boost', frames: 24 },
  helpless: { clip: 'AB_helpless', frames: 48 },
  launch: { clip: 'AB_launch', startup: [3, 10], active: [10, 12], recovery: [12, 32] },
  dunk: { clip: 'AB_dunk', startup: [2, 20], active: [20, 22], recovery: [22, 48] },
  special: { clip: 'AB_reel', startup: [1, 13], active: [13, 19], recovery: [19, 48] },
  parry: { clip: 'AB_parry', active: [1, 12], hold: [12, 26] },
  break: { clip: 'AB_break', active: [1, 14] },
  dunked: { clip: 'AB_dunked', range: [1, 17] },
  recover: { clip: 'AB_recover', range: [1, 18] },
  move: { forward: 'AB_move_forward', back: 'AB_move_back', up: 'AB_move_up', down: 'AB_move_down', frames: 24 },
};

/**
 * Frame ranges for the Void Seer's rig (art/source/blender/void_seer_model_v1.py). The
 * Void Step's reappearance (16-40 in the clip) is split between the arrival and the recovery.
 */
export const VOID_SEER_SEGMENTS: ClipSegments = {
  idle: { clip: 'VS_idle', frames: 48 },
  boost: { clip: 'VS_boost', frames: 24 },
  helpless: { clip: 'VS_helpless', frames: 48 },
  launch: { clip: 'VS_launch', startup: [3, 10], active: [10, 12], recovery: [12, 32] },
  dunk: { clip: 'VS_dunk', startup: [2, 20], active: [20, 22], recovery: [22, 48] },
  special: { clip: 'VS_void_step', startup: [1, 10], active: [10, 16], arrive: [16, 26], recovery: [26, 40] },
  parry: { clip: 'VS_parry', active: [1, 12], hold: [12, 26] },
  break: { clip: 'VS_break', active: [1, 14] },
  dunked: { clip: 'VS_dunked', range: [1, 17] },
  recover: { clip: 'VS_recover', range: [1, 18] },
  move: { forward: 'VS_move_forward', back: 'VS_move_back', up: 'VS_move_up', down: 'VS_move_down', frames: 24 },
};

/**
 * Frame ranges for the Bell's rig (art/source/blender/bell_model_v1.py). Its lids stay shut
 * through the countdown (rest) and open on "Engage" (wake). Its hover loops run 48 frames,
 * one turn of the shards' orbit, which the rig drives from time (fighterRig SPIN_BONES).
 */
export const BELL_SEGMENTS: ClipSegments = {
  idle: { clip: 'BL_idle', frames: 48 },
  rest: { clip: 'BL_rest', frames: 48 },
  wake: { clip: 'BL_intro', frames: 36 },
  boost: { clip: 'BL_boost', frames: 24 },
  helpless: { clip: 'BL_helpless', frames: 48 },
  launch: { clip: 'BL_launch', startup: [1, 15], active: [15, 17], recovery: [17, 44] },
  dunk: { clip: 'BL_dunk', startup: [2, 22], active: [22, 24], recovery: [24, 56] },
  special: { clip: 'BL_shard', startup: [1, 6], active: [6, 8], recovery: [8, 20] },
  parry: { clip: 'BL_parry', active: [1, 10], hold: [10, 26] },
  break: { clip: 'BL_break', active: [1, 14] },
  dunked: { clip: 'BL_dunked', range: [1, 17] },
  recover: { clip: 'BL_recover', range: [1, 18] },
  move: { forward: 'BL_move_forward', back: 'BL_move_back', up: 'BL_move_up', down: 'BL_move_down', frames: 48 },
};

/** Clip segments for each character with a rigged model. */
export const CLIP_SEGMENTS: Readonly<Record<string, ClipSegments>> = {
  vanguard: VANGUARD_SEGMENTS,
  duelist: DUELIST_SEGMENTS,
  abyssal: ABYSSAL_SEGMENTS,
  void_seer: VOID_SEER_SEGMENTS,
  bell: BELL_SEGMENTS,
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
  /** A Void Step's void, the first part of its active frames; 0 for other specials. */
  specialVoid: number;
  specialGuard: number;
  specialRecovery: number;
}

export function phaseTimingsFromMoves(moves: MoveFrameData): PhaseTimings {
  const seconds = (frames: number) => Math.max(1, frames) / SIMULATION_FRAME_RATE_HZ;
  const guardFrames = moves.special.block?.guardFrames ?? moves.special.timing.activeFrames;
  const specialWhiffFrames = moves.special.reel?.recoveryOnWhiffFrames ?? moves.special.voidStep?.recoveryOnWhiffFrames;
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
    specialVoid: moves.special.voidStep ? seconds(moves.special.voidStep.voidFrames) : 0,
    specialGuard: seconds(guardFrames - moves.special.timing.activeFrames),
    // A reel or a Void Step recovers longer after a whiff than a catch; like the launch, play between.
    specialRecovery: seconds(specialWhiffFrames !== undefined
      ? (moves.special.timing.recoveryFrames + specialWhiffFrames) / 2
      : moves.special.timing.recoveryFrames),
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
  /** Whether the last snapshot was at rest, and when the fighter last left it (for `wake`). */
  wasAtRest: boolean;
  wokeAt: number | null;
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
    wasAtRest: false,
    wokeAt: null,
  };
}

type FighterSnapshot = Pick<PlayerRenderSnapshot, 'presentationAction' | 'presentationPhase' | 'presentationElapsedSeconds' | 'recovering' | 'recoveryProgress'>
  & Partial<Pick<PlayerRenderSnapshot, 'atRest'>>;

function through(range: Range, progress: number): number {
  const t = Math.min(1, Math.max(0, progress));
  return range[0] + (range[1] - range[0]) * t;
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
      if (s.special.arrive && timings.specialVoid > 0 && timings.specialVoid < timings.specialActive) {
        if (elapsed < timings.specialVoid) return { clip: s.special.clip, frame: through(s.special.active, elapsed / timings.specialVoid) };
        return { clip: s.special.clip, frame: through(s.special.arrive, (elapsed - timings.specialVoid) / (timings.specialActive - timings.specialVoid)) };
      }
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
      if (progress < DUNKED_SHARE) return { clip: s.dunked.clip, frame: through(s.dunked.range, progress / DUNKED_SHARE) };
      return { clip: s.recover.clip, frame: through(s.recover.range, (progress - DUNKED_SHARE) / (1 - DUNKED_SHARE)) };
    }
    default:
      break;
  }
  if (s.wake && !own.atRest && memory.wokeAt !== null) {
    const frame = 1 + (gameTime - memory.wokeAt) * CLIP_FPS;
    if (frame < s.wake.frames) return { clip: s.wake.clip, frame };
  }
  const hover = own.atRest && s.rest ? s.rest : s.idle;
  return { clip: hover.clip, frame: loopFrame(gameTime + memory.seatOffset, hover.frames) };
}

function attackOf(key: string): ClipMemory['lastAttack'] | undefined {
  if (key.startsWith('launch.')) return 'launch';
  if (key.startsWith('dunk.')) return 'dunk';
  if (key.startsWith('special.')) return 'special';
  if (key.startsWith('parry.') || key.startsWith('attack_recovery.')) return undefined; // keep the attack that led here
  return null;
}

/** A directional movement loop blended over the clip at `weight`. */
export interface MoveLayer extends ClipFrame {
  weight: number;
}

/** The most a held heading takes over the hover, so a little of its life shows through. */
const MOVE_WEIGHT = 0.9;

/**
 * Directional movement layers for a fighter moving under its own power. `along` and
 * `rise` are its movement intent along its facing and up its body (1 at a full-speed
 * walk; see sway.ts). Boosting forward keeps the boost clip's own dash; every other
 * heading, walking or boosting, blends toward its loop. Weights sum to at most 1.
 */
export function moveLayers(segments: ClipSegments, along: number, rise: number, boosting: boolean, gameTime: number, seatOffset = 0): MoveLayer[] {
  const clamp = (value: number) => Math.min(1, Math.max(0, value));
  const { move } = segments;
  const weights: Array<[string, number]> = [
    [move.forward, boosting ? 0 : clamp(along)],
    [move.back, clamp(-along)],
    [move.up, clamp(rise)],
    [move.down, clamp(-rise)],
  ];
  const total = weights.reduce((sum, [, weight]) => sum + weight, 0);
  const scale = (boosting ? 1 : MOVE_WEIGHT) / Math.max(1, total);
  const frame = loopFrame(gameTime + seatOffset, move.frames);
  return weights.filter(([, weight]) => weight > 0.01).map(([clip, weight]) => ({ clip, frame, weight: weight * scale }));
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
  // Leaving rest starts the wake clip; a jump in time drops it.
  if (reset) memory.wokeAt = null;
  else if (memory.wasAtRest && !own.atRest) memory.wokeAt = gameTime;
  memory.wasAtRest = own.atRest === true;
  const elapsed = own.presentationElapsedSeconds ?? Math.max(0, gameTime - memory.stateStartedAt);
  const pose = poseForState(own, elapsed, gameTime, memory, timings, segments);
  if (reset) {
    memory.previous = null;
  } else if (memory.current && pose.clip !== memory.current.clip) {
    memory.previous = memory.current;
    memory.switchedAt = gameTime;
    const restChange = segments.rest !== undefined
      && (pose.clip === segments.rest.clip || memory.current.clip === segments.rest.clip);
    const returning = memory.current.clip === segments.helpless.clip && pose.clip === segments.idle.clip;
    const idleBlend = returning ? segments.helpless.returnToIdleSeconds : undefined;
    memory.blendSeconds = attackOf(key) ? ATTACK_BLEND_SECONDS : restChange ? REST_BLEND_SECONDS : idleBlend ?? BLEND_SECONDS;
  }
  memory.current = pose;
  memory.lastGameTime = gameTime;
  memory.lastElapsed = own.presentationElapsedSeconds ?? null;
  // An unbroken guard can go directly to hover. Sample its authored fold on the
  // outgoing layer so the wing travels around the shoulder. Gameplay and effects
  // already see idle, and a new action replaces the blend immediately.
  const from = memory.previous;
  if (from && segments.wingReturn && pose.clip === segments.idle.clip) {
    const special = from.clip === segments.special.clip;
    const held = special ? segments.special.guard : from.clip === segments.parry.clip ? segments.parry.hold : undefined;
    const start = special ? held?.[0] : segments.parry.active[1] - 2;
    if (held && start !== undefined && from.frame >= start && from.frame <= held[1]) {
      const t = Math.max(0, (gameTime - memory.switchedAt) / segments.wingReturn.seconds);
      if (t < 1) {
        const end = special ? segments.special.recovery[1] : segments.wingReturn.parryEnd;
        const frame = t === 0 ? from.frame : through([held[1], end], t);
        return { current: pose, previous: { clip: from.clip, frame }, weight: t * t, reset };
      }
      memory.previous = null;
    }
  }
  const weight = memory.previous ? Math.min(1, (gameTime - memory.switchedAt) / memory.blendSeconds) : 1;
  if (weight >= 1) memory.previous = null;
  return { current: pose, previous: memory.previous, weight, reset };
}
