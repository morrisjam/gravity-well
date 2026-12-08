import { resolveCharacterBalanceConfig } from './characterBalance';
import { ARENA_RADIUS } from './constants';
import { SIMULATION_FRAME_RATE_HZ } from './moveData';
import type { GameState, PlayerId, PlayerState } from './types';

// Neutral-game geometry for the AI. Every helper is a pure read of authored
// character data, tuning, and current state; none of them steps or mutates the
// simulation, so they are safe for deterministic replay and rollback.

/** Mirrors the launch contact padding in sim.ts advanceLaunchAttempt. */
export const AI_LAUNCH_CONTACT_PADDING = 2.8;
/** Mirrors the controllable no-input brake in sim.ts movement. */
const NO_INPUT_BRAKE = 0.86;
const FRAME_SECONDS = 1 / SIMULATION_FRAME_RATE_HZ;

export interface AiFighterMotion {
  walkAccelPerFrame: number;
  terminalWalkSpeed: number;
  boostSpeed: number;
  damping: number;
  launchStartupFrames: number;
  launchActiveFrames: number;
}

export interface AiNeutralGeometry {
  /** Centre distance at which an active launch connects. */
  contactRange: number;
  /** Distance the neutral body separation holds fighters apart. */
  separationFloor: number;
  own: AiFighterMotion;
  opponent: AiFighterMotion;
  /** Own launch reach when walking in at full speed. */
  walkLaunchReach: number;
  /** Own launch reach when boosting in. */
  boostLaunchReach: number;
  /** Opponent launch reach when it walks in at full speed. */
  opponentWalkLaunchReach: number;
  /** Opponent launch reach when it boosts in. */
  opponentBoostLaunchReach: number;
  /** Own velocity component toward the opponent. */
  closingSpeed: number;
  /** Opponent velocity component toward this fighter. */
  opponentClosingSpeed: number;
  /** Relative velocity across the line between the fighters. */
  tangentialSpeed: number;
}

function resolveFighterMotion(state: GameState, player: PlayerState): AiFighterMotion {
  const balance = resolveCharacterBalanceConfig(player.characterId, state.characterBalanceOverrides);
  const damping = state.tuning.playerVelocityDamping;
  const walkAccelPerFrame = state.tuning.playerMoveAccel * balance.stats.moveAccelMultiplier * FRAME_SECONDS;
  return {
    walkAccelPerFrame,
    terminalWalkSpeed: walkAccelPerFrame / Math.max(0.01, 1 - damping),
    boostSpeed: state.tuning.boostHoldSpeed
      * balance.stats.boostSpeedMultiplier
      * balance.moves.boost.holdSpeedMultiplier,
    damping,
    launchStartupFrames: balance.moves.launch.startupFrames,
    launchActiveFrames: balance.moves.launch.activeFrames,
  };
}

export type AiForecastAttackerMode = 'walk' | 'boost' | 'coast';
/** `locked` decays under damping (stun); `carried` keeps its speed (dunk recovery). */
export type AiForecastDefenderMode = 'retreat' | 'coast' | 'locked' | 'carried';

export interface AiLaunchForecastInput {
  distance: number;
  /** Attacker velocity toward the defender when the launch is pressed. */
  attackerClosingSpeed: number;
  /** Defender velocity away from the attacker when the launch is pressed. */
  defenderOpeningSpeed: number;
  tangentialSpeed: number;
  attacker: AiFighterMotion;
  attackerMode: AiForecastAttackerMode;
  defender: AiFighterMotion;
  defenderMode: AiForecastDefenderMode;
  contactRange: number;
  /** Frames before the launch is pressed, during which both keep their modes. */
  leadFrames?: number;
  /** Cosine between a held boost's locked direction and the line to the defender. */
  attackerBoostAlignment?: number;
}

export interface AiLaunchForecast {
  connects: boolean;
  /** Frames from the press to the connecting check, or null on a whiff. */
  contactFrame: number | null;
  /** Closest gap seen on an active check. */
  closestActiveGap: number;
}

/**
 * Forecast a launch pressed now along the line between the fighters. The
 * simulation checks contact on the frames after startup, using positions after
 * startup + 1 .. startup + active movement updates, with neutral separation
 * suspended by the commitment. Lateral drift is carried at the current rate.
 */
export function forecastLaunchContact(input: AiLaunchForecastInput): AiLaunchForecast {
  const startup = Math.max(0, Math.round(input.attacker.launchStartupFrames));
  const active = Math.max(1, Math.round(input.attacker.launchActiveFrames));
  const lead = Math.max(0, Math.round(input.leadFrames ?? 0));
  let gap = input.distance;
  let lateral = 0;
  let attackerSpeed = input.attackerClosingSpeed;
  let defenderSpeed = input.defenderOpeningSpeed;
  let tangential = input.tangentialSpeed;
  let closestActiveGap = Number.POSITIVE_INFINITY;
  const boostAlignment = Math.max(-1, Math.min(1, input.attackerBoostAlignment ?? 1));
  if (input.attackerMode === 'boost') {
    // A locked boost off the line carries the attacker sideways as well.
    tangential -= input.attacker.boostSpeed * Math.sqrt(1 - boostAlignment * boostAlignment);
  }
  for (let frame = 1; frame <= lead + startup + active; frame += 1) {
    const attackerStep = input.attackerMode === 'boost' && input.attacker.boostSpeed > 0
      ? input.attacker.boostSpeed * boostAlignment
      : input.attackerMode === 'walk'
        ? attackerSpeed + input.attacker.walkAccelPerFrame
        : attackerSpeed * NO_INPUT_BRAKE;
    const defenderStep = input.defenderMode === 'retreat'
      ? defenderSpeed + input.defender.walkAccelPerFrame
      : input.defenderMode === 'coast'
        ? defenderSpeed * NO_INPUT_BRAKE
        : defenderSpeed;
    gap -= (attackerStep - defenderStep) * FRAME_SECONDS;
    lateral += tangential * FRAME_SECONDS;
    attackerSpeed = attackerStep * input.attacker.damping;
    defenderSpeed = input.defenderMode === 'carried'
      ? defenderStep
      : defenderStep * input.defender.damping;
    tangential *= input.attacker.damping;
    const pressedFrame = frame - lead;
    if (pressedFrame >= startup + 1) {
      const centreGap = Math.hypot(gap, lateral);
      closestActiveGap = Math.min(closestActiveGap, centreGap);
      if (centreGap <= input.contactRange) {
        return { connects: true, contactFrame: pressedFrame, closestActiveGap };
      }
    }
  }
  return { connects: false, contactFrame: null, closestActiveGap };
}

/**
 * Distance still travelled after releasing an ordinary boost: no input above
 * walking speed (the controllable brake stops fastest), then steering away.
 */
export function estimateBoostBrakeTravel(motion: AiFighterMotion): number {
  let travel = 0;
  let speed = motion.boostSpeed * motion.damping;
  for (let frame = 0; frame < 60; frame += 1) {
    const step = speed > motion.terminalWalkSpeed
      ? speed * NO_INPUT_BRAKE
      : speed - motion.walkAccelPerFrame;
    if (step <= 0) {
      break;
    }
    travel += step * FRAME_SECONDS;
    speed = step * motion.damping;
  }
  return travel;
}

function launchReach(
  motion: AiFighterMotion,
  mode: AiForecastAttackerMode,
  contactRange: number,
): number {
  let travel = 0;
  let speed = motion.terminalWalkSpeed;
  const frames = motion.launchStartupFrames + motion.launchActiveFrames;
  for (let frame = 1; frame <= frames; frame += 1) {
    const step = mode === 'boost' ? motion.boostSpeed : speed + motion.walkAccelPerFrame;
    travel += step * FRAME_SECONDS;
    speed = step * motion.damping;
  }
  return contactRange + travel;
}

export function resolveAiNeutralGeometry(state: GameState, playerId: PlayerId): AiNeutralGeometry {
  const player = state.players[playerId];
  const opponent = state.players[playerId === 'P1' ? 'P2' : 'P1'];
  const own = resolveFighterMotion(state, player);
  const opponentMotion = resolveFighterMotion(state, opponent);
  const contactRange = player.radius + opponent.radius + AI_LAUNCH_CONTACT_PADDING;
  const deltaX = opponent.pos.x - player.pos.x;
  const deltaY = opponent.pos.y - player.pos.y;
  const distance = Math.hypot(deltaX, deltaY);
  const dirX = distance > 0.001 ? deltaX / distance : 0;
  const dirY = distance > 0.001 ? deltaY / distance : 0;
  return {
    contactRange,
    separationFloor: player.radius + opponent.radius + state.tuning.closeRangeSeparationPadding,
    own,
    opponent: opponentMotion,
    walkLaunchReach: launchReach(own, 'walk', contactRange),
    boostLaunchReach: launchReach(own, 'boost', contactRange),
    opponentWalkLaunchReach: launchReach(opponentMotion, 'walk', contactRange),
    opponentBoostLaunchReach: launchReach(opponentMotion, 'boost', contactRange),
    closingSpeed: player.vel.x * dirX + player.vel.y * dirY,
    opponentClosingSpeed: -(opponent.vel.x * dirX + opponent.vel.y * dirY),
    tangentialSpeed: (opponent.vel.x - player.vel.x) * -dirY + (opponent.vel.y - player.vel.y) * dirX,
  };
}

export interface AiNeutralPositioning {
  /** Orbit sign that turns this fighter toward its preferred side, or 0 when already there. */
  preferredStrafeSign: -1 | 0 | 1;
  /** Unit bias away from hazards (boundary, active well corona) for this fighter. */
  hazardBiasX: number;
  hazardBiasY: number;
}

/**
 * Prefer the side of the opponent that keeps this fighter's retreat open and
 * makes its launch line useful. With the well hazard off, that is the centre
 * side, pinning the opponent toward the boundary where it cannot step back.
 * With an active well, it is the outer side so a launch drives the opponent
 * toward the core, while this fighter stays out of the draining corona. The
 * orbit sign matches the tangent convention in tickAiController.
 */
export function resolveNeutralPositioning(
  state: GameState,
  playerId: PlayerId,
): AiNeutralPositioning {
  const player = state.players[playerId];
  const opponent = state.players[playerId === 'P1' ? 'P2' : 'P1'];
  const tuning = state.tuning;
  const wellActive = tuning.wellCoreRadius > 0
    || (tuning.wellCoronaRadius > 0 && tuning.wellCoronaDrainPerSecond > 0);
  const opponentRadius = Math.hypot(opponent.pos.x, opponent.pos.y);
  const playerRadius = Math.hypot(player.pos.x, player.pos.y);
  const offsetX = player.pos.x - opponent.pos.x;
  const offsetY = player.pos.y - opponent.pos.y;
  const offsetLength = Math.hypot(offsetX, offsetY);
  let hazardBiasX = 0;
  let hazardBiasY = 0;
  if (playerRadius > 0.001) {
    const outwardX = player.pos.x / playerRadius;
    const outwardY = player.pos.y / playerRadius;
    const boundaryPressure = Math.max(0, Math.min(1, (playerRadius - ARENA_RADIUS * 0.7) / (ARENA_RADIUS * 0.2)));
    const coronaPressure = wellActive && tuning.wellCoronaRadius > 0
      ? Math.max(0, Math.min(1, (tuning.wellCoronaRadius + 4 - playerRadius) / 8))
      : 0;
    hazardBiasX = -outwardX * boundaryPressure + outwardX * coronaPressure;
    hazardBiasY = -outwardY * boundaryPressure + outwardY * coronaPressure;
  }
  if (offsetLength <= 0.001 || opponentRadius <= 6) {
    return { preferredStrafeSign: 0, hazardBiasX, hazardBiasY };
  }
  const idealX = wellActive ? opponent.pos.x / opponentRadius : -opponent.pos.x / opponentRadius;
  const idealY = wellActive ? opponent.pos.y / opponentRadius : -opponent.pos.y / opponentRadius;
  const sideX = offsetX / offsetLength;
  const sideY = offsetY / offsetLength;
  const alignment = sideX * idealX + sideY * idealY;
  if (alignment > 0.9) {
    return { preferredStrafeSign: 0, hazardBiasX, hazardBiasY };
  }
  // A counter-clockwise turn about the opponent is the tangent for strafe sign -1.
  const turn = sideX * idealY - sideY * idealX;
  return {
    preferredStrafeSign: turn >= 0 ? -1 : 1,
    hazardBiasX,
    hazardBiasY,
  };
}
