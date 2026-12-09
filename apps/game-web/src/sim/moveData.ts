export interface LaunchFrameData {
  startupFrames: number;
  activeFrames: number;
  recoveryOnHitFrames: number;
  recoveryOnWhiffFrames: number;
  /** How far past touching the launch connects: the gap between the two bodies, in arena units. */
  reach: number;
}

/** The launch reach every fighter had before it was set per character. */
export const DEFAULT_LAUNCH_REACH = 2.8;

export interface DunkFrameData {
  startupFrames: number;
  activeFrames: number;
  recoveryOnHitFrames: number;
  recoveryOnWhiffFrames: number;
  hitRange: number;
  startupPursuitSpeed: number;
  startupTracking: number;
}

export interface ParryFrameData {
  startupFrames: number;
  activeFrames: number;
  recoveryFrames: number;
  counterStunFrames: number;
}

export interface BreakMoveData {
  startupFrames: number;
  activeFrames: number;
  recoveryFrames: number;
  velocityRetain: number;
}

export interface MovementMoveData {
  fuelPerSecond: number;
}

export interface BoostMoveData {
  holdSpeedMultiplier: number;
  holdFuelPerSecond: number;
}

export interface SuperBoostMoveData {
  holdSpeedMultiplier: number;
  steerLerpMultiplier: number;
  velocityBlendMultiplier: number;
  startFuelCost: number;
  travelFuelPerDistance: number;
  nonCommitPenalty: number;
  turnPenaltyGainMultiplier: number;
  // Scales tuning.superBoostMinDistance per character; 1 = the shared value.
  minDistanceMultiplier: number;
}

export interface ProjectileMoveData {
  speed: number;
  lifeSeconds: number;
  hitRadius: number;
  stunSeconds: number;
  fuelDamage: number;
  visualId: string;
}

export type SpecialMoveKind = 'projectile' | 'command_grab' | 'movement' | 'block' | 'reel' | 'teleport';
export type SpecialMoveBehaviorId =
  | 'special.projectile.v1'
  | 'special.command_grab.v1'
  | 'special.movement_dash.v1'
  | 'special.block_guard.v1'
  | 'special.reel_grab.v1'
  | 'special.void_step.v1';

export const SPECIAL_MOVE_BEHAVIOR_IDS: SpecialMoveBehaviorId[] = [
  'special.projectile.v1',
  'special.command_grab.v1',
  'special.movement_dash.v1',
  'special.block_guard.v1',
  'special.reel_grab.v1',
  'special.void_step.v1',
];

export interface SpecialTimingData {
  startupFrames: number;
  activeFrames: number;
  recoveryFrames: number;
  cooldownFrames: number;
}

export interface SpecialSizeData {
  range: number;
  radius: number;
  width: number;
  length: number;
}

export interface SpecialCommandGrabData {
  stunFrames: number;
}

export interface SpecialMovementData {
  dashSpeed: number;
}

export interface SpecialBlockData {
  guardFrames: number;
  /** Half-angle (degrees) of the front the guard covers, fixed as it rises; 180 covers every side. */
  arcDegrees: number;
  /** Movement while the guard rises and holds (1 = free); below 1, boosting is held off too. */
  moveMultiplier: number;
  /** A block answers with a launch of this startup instead of the push apart; 0 = no counter. */
  counterLaunchStartupFrames: number;
}

/**
 * A ranged grab (the Abyssal Reel): it aims where the opponent is as it starts, catches
 * within `size.range` of the body's centre on its first active frame, and hauls the catch
 * in over the rest of the active frames. Parries and guards don't stop it.
 */
export interface SpecialReelData {
  /** Half-angle (degrees) of the arc it catches in, about the way it aimed; 180 is all round. */
  arcDegrees: number;
  /** Stun on the fighter it catches, from the catch. */
  stunFrames: number;
  /** The gap the haul leaves between the two bodies, in arena units. */
  pullGap: number;
  /** Recovery after a reel that catches nothing; `timing.recoveryFrames` follows a catch. */
  recoveryOnWhiffFrames: number;
}

/**
 * A teleport behind the target (the Void Seer's Void Step). After its startup (the tell) it
 * vanishes on its first active frame if the target is within `size.range` of the body's
 * centre and can be reached (not launched or dunked): for `voidFrames` it is gone, unseen
 * and untouchable, held just behind the target on the far side from where it vanished.
 * The rest of the active frames are the arrival, which a launch can cancel into; then
 * `timing.recoveryFrames`. A step that finds no one ends at once in the longer whiff
 * recovery.
 */
export interface SpecialVoidStepData {
  /** Frames it is gone, counted from the vanish (its first active frame). */
  voidFrames: number;
  /** The gap it reappears at behind the target, between the two bodies, in arena units. */
  behindGap: number;
  /** Recovery after a step that finds no one in reach; `timing.recoveryFrames` follows an arrival. */
  recoveryOnWhiffFrames: number;
}

export interface SpecialMoveData {
  id: string;
  label: string;
  behaviorId: SpecialMoveBehaviorId;
  kind: SpecialMoveKind;
  fuelCost: number;
  timing: SpecialTimingData;
  size: SpecialSizeData;
  projectile?: ProjectileMoveData;
  commandGrab?: SpecialCommandGrabData;
  movement?: SpecialMovementData;
  block?: SpecialBlockData;
  reel?: SpecialReelData;
  voidStep?: SpecialVoidStepData;
}

export interface MoveFrameData {
  launch: LaunchFrameData;
  dunk: DunkFrameData;
  parry: ParryFrameData;
  break: BreakMoveData;
  movement: MovementMoveData;
  special: SpecialMoveData;
  boost: BoostMoveData;
  superBoost: SuperBoostMoveData;
}

export interface CombatMoveFrameRegistry {
  launch: Pick<LaunchFrameData, 'startupFrames' | 'activeFrames' | 'recoveryOnHitFrames' | 'recoveryOnWhiffFrames'>;
  dunk: Pick<DunkFrameData, 'startupFrames' | 'activeFrames' | 'recoveryOnHitFrames' | 'recoveryOnWhiffFrames'>;
  parry: Pick<ParryFrameData, 'startupFrames' | 'activeFrames' | 'recoveryFrames' | 'counterStunFrames'>;
  break: Pick<BreakMoveData, 'startupFrames' | 'activeFrames' | 'recoveryFrames'>;
  special: Pick<SpecialTimingData, 'startupFrames' | 'activeFrames' | 'recoveryFrames' | 'cooldownFrames'>;
}

// All move timing values are authored in 60Hz frame units.
export const SIMULATION_FRAME_RATE_HZ = 60;
const DEFAULT_PROJECTILE_VISUAL_ID = 'default_orb';

export const COMBAT_MOVE_FRAME_REGISTRY: CombatMoveFrameRegistry = {
  launch: {
    startupFrames: 6,
    activeFrames: 3,
    recoveryOnHitFrames: 30,
    recoveryOnWhiffFrames: 42,
  },
  dunk: {
    startupFrames: 30,
    activeFrames: 4,
    recoveryOnHitFrames: 24,
    recoveryOnWhiffFrames: 66,
  },
  parry: {
    startupFrames: 0,
    activeFrames: 11,
    recoveryFrames: 13,
    counterStunFrames: 45,
  },
  break: {
    startupFrames: 0,
    activeFrames: 1,
    recoveryFrames: 24,
  },
  special: {
    startupFrames: 0,
    activeFrames: 1,
    recoveryFrames: 0,
    cooldownFrames: 19,
  },
};

export function createMoveFrameData(projectileVisualId = DEFAULT_PROJECTILE_VISUAL_ID): MoveFrameData {
  return {
    launch: {
      startupFrames: COMBAT_MOVE_FRAME_REGISTRY.launch.startupFrames,
      activeFrames: COMBAT_MOVE_FRAME_REGISTRY.launch.activeFrames,
      recoveryOnHitFrames: COMBAT_MOVE_FRAME_REGISTRY.launch.recoveryOnHitFrames,
      recoveryOnWhiffFrames: COMBAT_MOVE_FRAME_REGISTRY.launch.recoveryOnWhiffFrames,
      reach: DEFAULT_LAUNCH_REACH,
    },
    dunk: {
      startupFrames: COMBAT_MOVE_FRAME_REGISTRY.dunk.startupFrames,
      activeFrames: COMBAT_MOVE_FRAME_REGISTRY.dunk.activeFrames,
      recoveryOnHitFrames: COMBAT_MOVE_FRAME_REGISTRY.dunk.recoveryOnHitFrames,
      recoveryOnWhiffFrames: COMBAT_MOVE_FRAME_REGISTRY.dunk.recoveryOnWhiffFrames,
      hitRange: 8,
      startupPursuitSpeed: 58,
      startupTracking: 0.18,
    },
    parry: {
      startupFrames: COMBAT_MOVE_FRAME_REGISTRY.parry.startupFrames,
      activeFrames: COMBAT_MOVE_FRAME_REGISTRY.parry.activeFrames,
      recoveryFrames: COMBAT_MOVE_FRAME_REGISTRY.parry.recoveryFrames,
      counterStunFrames: COMBAT_MOVE_FRAME_REGISTRY.parry.counterStunFrames,
    },
    break: {
      startupFrames: COMBAT_MOVE_FRAME_REGISTRY.break.startupFrames,
      activeFrames: COMBAT_MOVE_FRAME_REGISTRY.break.activeFrames,
      recoveryFrames: COMBAT_MOVE_FRAME_REGISTRY.break.recoveryFrames,
      velocityRetain: 0.3,
    },
    movement: {
      fuelPerSecond: 0.65,
    },
    special: {
      id: 'basic_projectile',
      label: 'Basic Projectile',
      behaviorId: 'special.projectile.v1',
      kind: 'projectile',
      fuelCost: 5,
      timing: {
        startupFrames: COMBAT_MOVE_FRAME_REGISTRY.special.startupFrames,
        activeFrames: COMBAT_MOVE_FRAME_REGISTRY.special.activeFrames,
        recoveryFrames: COMBAT_MOVE_FRAME_REGISTRY.special.recoveryFrames,
        cooldownFrames: COMBAT_MOVE_FRAME_REGISTRY.special.cooldownFrames,
      },
      size: {
        range: 100,
        radius: 0.8,
        width: 1.6,
        length: 1.6,
      },
      projectile: {
        speed: 42,
        lifeSeconds: 2,
        hitRadius: 0.8,
        stunSeconds: 0.7,
        fuelDamage: 4,
        visualId: projectileVisualId,
      },
    },
    boost: {
      holdSpeedMultiplier: 1,
      // The standard boost is fuel-free (the concept document), so an empty fighter can
      // still close in and rounds don't stall once both tanks run dry.
      holdFuelPerSecond: 0,
    },
    superBoost: {
      holdSpeedMultiplier: 1,
      steerLerpMultiplier: 1,
      velocityBlendMultiplier: 1,
      startFuelCost: 6,
      travelFuelPerDistance: 0.05,
      nonCommitPenalty: 2.5,
      turnPenaltyGainMultiplier: 1,
      minDistanceMultiplier: 1,
    },
  };
}

export const MOVE_FRAME_DATA: MoveFrameData = createMoveFrameData();

export function framesToSeconds(frames: number): number {
  return Math.max(0, frames) / SIMULATION_FRAME_RATE_HZ;
}

export function decrementSimulationTimer(remaining: number, dt: number): number {
  const next = remaining - dt;
  // Repeated fractional-frame subtraction must not leave a phantom active tick.
  return next <= 1e-9 ? 0 : next;
}

/**
 * Whether a Void Step that went (it found its target) is still in its void at this active
 * timer, rather than its arrival: the void's frames are counted from the vanish, with half a
 * frame's margin so the timer's float steps never shift it. Shared by the sim and the AI.
 */
export function voidStepGone(special: SpecialMoveData, specialActive: number): boolean {
  if (!special.voidStep || specialActive <= 0) {
    return false;
  }
  const arrivalFrames = special.timing.activeFrames - special.voidStep.voidFrames;
  return specialActive > framesToSeconds(arrivalFrames - 0.5);
}

/** cos of an angle in degrees, from basic arithmetic only so every engine agrees exactly. */
export function cosDegrees(degrees: number): number {
  const clamped = Math.min(180, Math.max(0, degrees));
  const flip = clamped > 90;
  const x = ((flip ? 180 - clamped : clamped) * Math.PI) / 180;
  const x2 = x * x;
  // Taylor series to x^10, within 1e-6 on [0, pi/2].
  const c = 1 - (x2 / 2) * (1 - (x2 / 12) * (1 - (x2 / 30) * (1 - (x2 / 56) * (1 - x2 / 90))));
  return flip ? -c : c;
}

export function secondsToFrames(seconds: number): number {
  if (!Number.isFinite(seconds)) {
    return 0;
  }
  return Math.max(0, Math.round(seconds * SIMULATION_FRAME_RATE_HZ));
}

export function secondsToSignedFrames(seconds: number): number {
  if (!Number.isFinite(seconds)) {
    return 0;
  }
  return Math.round(seconds * SIMULATION_FRAME_RATE_HZ);
}
