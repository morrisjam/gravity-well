import {
  ARENA_RADIUS,
  ARENA_WRAP_RADIUS,
  BREAK_FLASH_SECONDS,
  DUNK_FLASH_SECONDS,
  LAUNCH_FLASH_SECONDS,
  MAX_FUEL,
  OPPONENT_BY_ID,
  PARRY_FLASH_SECONDS,
  PROJECTILE_CULL_RADIUS,
  SPECIAL_FLASH_SECONDS,
  STATUS_TEXT,
} from './constants';
import { DEFAULT_CHARACTER_LOADOUT } from './characters';
import {
  cloneCharacterBalanceOverrides,
  resolveCharacterBalanceConfig,
  type CharacterBalanceConfig,
  type CharacterBalanceOverrides,
} from './characterBalance';
import { cosDegrees, decrementSimulationTimer, framesToSeconds, SIMULATION_FRAME_RATE_HZ, voidStepGone } from './moveData';
import { nextRngState, rngStateToUnitFloat, sanitiseSeed } from './rng';
import { createDefaultTuning } from './tuning';
import type {
  Cooldowns,
  FrameInput,
  GameState,
  PlayerFrameInput,
  PlayerId,
  PlayerPresentationAction,
  PlayerPresentationPhase,
  PlayerRenderSnapshot,
  PlayerState,
  PlayersById,
  ProjectileState,
  RenderSnapshot,
  Vec2,
} from './types';
import type { CharacterId } from './characters';
import type { GameRules } from './types';

interface CreateInitialStateOptions {
  seed?: number;
  loadout?: {
    P1?: CharacterId;
    P2?: CharacterId;
  };
  rules?: Partial<GameRules>;
  characterBalanceOverrides?: CharacterBalanceOverrides;
}

export type SimulationAction = 'boost'
  | 'super_boost'
  | 'special'
  | 'launch'
  | 'dunk'
  | 'parry'
  | 'launch_break';

export interface SimulationActionStart {
  playerId: PlayerId;
  action: SimulationAction;
}

export type SimulationLaunchClashCause =
  | 'simultaneous_active'
  | 'global_startup_grace'
  | 'post_control_counter_launch';

export interface SimulationLaunchClash {
  cause: SimulationLaunchClashCause;
  gracePlayerId: PlayerId | null;
}

export interface SimulationCombatBoostLockFrame {
  playerId: PlayerId;
  phase: 'commitment' | 'recovery' | 'delay';
  inputHeld: boolean;
  cancelledActiveBoost: boolean;
}

export interface SimulationControlReturnReset {
  playerId: PlayerId;
  kind: 'natural' | 'launch_break';
  preResetDistance: number;
  postResetDistance: number;
}

export interface SimulationStepObserver {
  onActionStart(event: SimulationActionStart): void;
  onLaunchClash?(event: SimulationLaunchClash): void;
  onCombatBoostLockFrame?(event: SimulationCombatBoostLockFrame): void;
  onControlReturnReset?(event: SimulationControlReturnReset): void;
}

interface LaunchAttemptFrameState {
  startup: number;
  active: number;
}

interface CombatBoostStepState {
  cancelledActiveBoost: boolean;
}

const POST_CONTROL_COUNTER_ACTION_WINDOW_SECONDS = 1;
/** Every body is a circle of this radius, times its character's bodyRadiusMultiplier. */
const BODY_RADIUS = 2.25;

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function distanceVec2(a: Vec2, b: Vec2): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function normalise(x: number, y: number): Vec2 {
  const len = Math.hypot(x, y);
  if (len <= 0) {
    return { x: 0, y: 0 };
  }
  return { x: x / len, y: y / len };
}

function getCharacterStats(state: GameState, player: PlayerState) {
  return resolveCharacterBalanceConfig(player.characterId, state.characterBalanceOverrides).stats;
}

function getCharacterMoves(state: GameState, player: PlayerState) {
  return resolveCharacterBalanceConfig(player.characterId, state.characterBalanceOverrides).moves;
}

function tryConsumeFuel(player: PlayerState, amount: number): boolean {
  if (player.fuel < amount) {
    return false;
  }
  player.fuel = Math.max(0, player.fuel - amount);
  return true;
}

function clearLaunchAttempt(player: PlayerState): void {
  player.launchStartup = 0;
  player.launchActive = 0;
  player.launchDidConnect = false;
  player.postControlCounterLaunchEligible = false;
  if (player.postControlCounterWindow <= 0) {
    player.postControlCounterOpponentLaunchSerialAtReturn = 0;
  }
}

function clearPostControlCounterState(player: PlayerState): void {
  player.postControlCounterPending = false;
  player.postControlCounterWindow = 0;
  player.postControlCounterOpponentLaunchSerialAtReturn = 0;
  player.postControlCounterLaunchEligible = false;
}

function recordAcceptedActionStart(
  state: GameState,
  playerId: PlayerId,
  action: SimulationAction,
  observer?: SimulationStepObserver,
): void {
  const player = state.players[playerId];
  if (
    action !== 'launch_break'
    && state.tuning.postControlCounterLaunchClashGraceSeconds > 0
    && player.postControlCounterWindow > 0
  ) {
    player.postControlCounterLaunchEligible = action === 'launch';
    player.postControlCounterWindow = 0;
    if (action !== 'launch') {
      player.postControlCounterOpponentLaunchSerialAtReturn = 0;
    }
  }
  observer?.onActionStart({ playerId, action });
}

function clearDunkAttempt(player: PlayerState): void {
  player.dunkStartup = 0;
  player.dunkActive = 0;
  player.dunkDidConnect = false;
}

function clearSpecialAttempt(player: PlayerState): void {
  player.specialStartup = 0;
  player.specialActive = 0;
  player.specialDidResolve = false;
  player.specialDir = { x: 0, y: 0 };
  player.specialDidConnect = false;
}

function resetChain(player: PlayerState): void {
  player.chain = 0;
  player.chainTimer = 0;
}

function guardUp(player: PlayerState): boolean {
  return player.parry > 0 && !!player.guardDir && (player.guardDir.x !== 0 || player.guardDir.y !== 0);
}

function dropGuard(player: PlayerState): void {
  if (player.guardDir && (player.guardDir.x !== 0 || player.guardDir.y !== 0)) {
    player.guardDir = { x: 0, y: 0 };
  }
}

/**
 * Whether the defender's parry or guard turns an attack from the attacker aside. A parry
 * covers every side; a block special's guard only the front it faced as it rose, so an
 * attacker who gets round it lands (the guard then breaks).
 */
function defenceHolds(state: GameState, defender: PlayerState, attacker: { pos: Vec2 }): boolean {
  if (defender.parry <= 0) return false;
  if (!guardUp(defender)) return true;
  const arc = getCharacterMoves(state, defender).special.block?.arcDegrees ?? 180;
  if (arc >= 180) return true;
  const dir = defender.guardDir!;
  const to = normalise(attacker.pos.x - defender.pos.x, attacker.pos.y - defender.pos.y);
  if (to.x * dir.x + to.y * dir.y >= cosDegrees(arc)) return true;
  defender.parry = 0;
  dropGuard(defender);
  return false;
}

/**
 * The defender turned an attack aside: the attacker is stunned. A guard with a counter
 * answers with a quick launch, holding the attacker where it stands; otherwise both are
 * pushed apart.
 */
function resolveDefence(state: GameState, defender: PlayerState, attacker: PlayerState): void {
  const defenderMoves = getCharacterMoves(state, defender);
  setStunned(state, attacker, framesToSeconds(defenderMoves.parry.counterStunFrames));
  const counterFrames = guardUp(defender) ? defenderMoves.special.block?.counterLaunchStartupFrames ?? 0 : 0;
  defender.parry = 0;
  dropGuard(defender);
  if (counterFrames > 0) {
    startCounterLaunch(state, defender, counterFrames);
    return;
  }
  applyDefensiveReset(state, defender, attacker);
}

/** A launch thrown straight out of a guard, past its recovery and the launch cooldown. */
function startCounterLaunch(state: GameState, player: PlayerState, startupFrames: number): void {
  const launchFrameData = getCharacterMoves(state, player).launch;
  clearSpecialAttempt(player);
  player.endLag = 0;
  player.launchStartup = framesToSeconds(startupFrames);
  player.launchActive = 0;
  player.launchDidConnect = false;
  player.postControlCounterLaunchEligible = false;
  if (state.tuning.postControlCounterLaunchClashGraceSeconds > 0) {
    player.launchAttemptSerial += 1;
  }
  player.cool.launch = Math.max(player.cool.launch, framesToSeconds(startupFrames + launchFrameData.activeFrames));
}

function setStunned(state: GameState, player: PlayerState, duration: number): void {
  finishSuperBoost(state, player);
  player.stunned = duration;
  player.parryStartup = 0;
  clearLaunchAttempt(player);
  clearDunkAttempt(player);
  clearSpecialAttempt(player);
  resetChain(player);
}

function createPlayer(
  id: PlayerId,
  characterId: CharacterId,
  spawnX: number,
  spawnY: number,
  balance: CharacterBalanceConfig,
): PlayerState {
  const maxFuel = Math.max(1, MAX_FUEL * balance.stats.fuelCapacityMultiplier);
  return {
    id,
    characterId,
    pos: { x: spawnX, y: spawnY },
    vel: { x: 0, y: 0 },
    boostActive: false,
    boostDir: { x: 0, y: 0 },
    boostHeldTime: 0,
    combatBoostLockRemaining: 0,
    radius: BODY_RADIUS * balance.stats.bodyRadiusMultiplier,
    maxFuel,
    fuel: maxFuel,
    launchBreaks: 3,
    stunned: 0,
    helpless: 0,
    parry: 0,
    parryStartup: 0,
    endLag: 0,
    chain: 0,
    chainTimer: 0,
    superBoost: 0,
    superDir: { x: 0, y: 0 },
    superTime: 0,
    superDistance: 0,
    superTurnPenalty: 0,
    didCommitAttackDuringSuperBoost: false,
    lastLaunchedBy: null,
    recovering: 0,
    recoveryDuration: 0,
    recoveryDir: { x: 0, y: 0 },
    launchFlash: 0,
    parryFlash: 0,
    specialFlash: 0,
    breakFlash: 0,
    dunkFlash: 0,
    launchStartup: 0,
    launchActive: 0,
    launchDidConnect: false,
    launchAttemptSerial: 0,
    postControlCounterPending: false,
    postControlCounterWindow: 0,
    postControlCounterOpponentLaunchSerialAtReturn: 0,
    postControlCounterLaunchEligible: false,
    dunkStartup: 0,
    dunkActive: 0,
    dunkDidConnect: false,
    specialStartup: 0,
    specialActive: 0,
    specialDidResolve: false,
    specialDir: { x: 0, y: 0 },
    specialDidConnect: false,
    guardDir: { x: 0, y: 0 },
    cool: {
      special: 0,
      launch: 0,
      dunk: 0,
      boost: 0,
    },
  };
}

function resolveRules(rules?: Partial<GameRules>): GameRules {
  return {
    allowDunkWin: rules?.allowDunkWin ?? true,
  };
}

export function createInitialState(options?: CreateInitialStateOptions): GameState {
  const seed = sanitiseSeed(options?.seed);
  const loadout = {
    P1: options?.loadout?.P1 ?? DEFAULT_CHARACTER_LOADOUT.P1,
    P2: options?.loadout?.P2 ?? DEFAULT_CHARACTER_LOADOUT.P2,
  };
  const rules = resolveRules(options?.rules);
  const characterBalanceOverrides = cloneCharacterBalanceOverrides(options?.characterBalanceOverrides);

  return {
    loadout,
    characterBalanceOverrides,
    rules,
    seed,
    rngState: seed,
    players: {
      P1: createPlayer(
        'P1',
        loadout.P1,
        -30,
        6,
        resolveCharacterBalanceConfig(loadout.P1, characterBalanceOverrides),
      ),
      P2: createPlayer(
        'P2',
        loadout.P2,
        30,
        -6,
        resolveCharacterBalanceConfig(loadout.P2, characterBalanceOverrides),
      ),
    },
    projectiles: [],
    winner: null,
    gameTime: 0,
    nextProjectileId: 1,
    tuning: createDefaultTuning(),
  };
}

export function nextDeterministicRandom(state: GameState): number {
  state.rngState = nextRngState(state.rngState);
  return rngStateToUnitFloat(state.rngState);
}

function cloneVec2(vec: Vec2): Vec2 {
  return { x: vec.x, y: vec.y };
}

function cloneCooldowns(cool: Cooldowns): Cooldowns {
  return {
    special: cool.special,
    launch: cool.launch,
    dunk: cool.dunk,
    boost: cool.boost,
  };
}

function clonePlayerState(player: PlayerState): PlayerState {
  return {
    id: player.id,
    characterId: player.characterId,
    pos: cloneVec2(player.pos),
    vel: cloneVec2(player.vel),
    boostActive: player.boostActive ?? false,
    boostDir: player.boostDir ? cloneVec2(player.boostDir) : { x: 0, y: 0 },
    boostHeldTime: player.boostHeldTime ?? 0,
    combatBoostLockRemaining: player.combatBoostLockRemaining ?? 0,
    radius: player.radius,
    maxFuel: player.maxFuel,
    fuel: player.fuel,
    launchBreaks: player.launchBreaks,
    stunned: player.stunned,
    helpless: player.helpless,
    parry: player.parry,
    parryStartup: player.parryStartup ?? 0,
    endLag: player.endLag,
    chain: player.chain,
    chainTimer: player.chainTimer,
    superBoost: player.superBoost,
    superDir: cloneVec2(player.superDir),
    superTime: player.superTime,
    superDistance: player.superDistance,
    superTurnPenalty: player.superTurnPenalty,
    didCommitAttackDuringSuperBoost: player.didCommitAttackDuringSuperBoost,
    lastLaunchedBy: player.lastLaunchedBy,
    recovering: player.recovering,
    recoveryDuration: player.recoveryDuration,
    recoveryDir: cloneVec2(player.recoveryDir),
    launchFlash: player.launchFlash,
    parryFlash: player.parryFlash,
    specialFlash: player.specialFlash,
    breakFlash: player.breakFlash,
    dunkFlash: player.dunkFlash,
    launchStartup: player.launchStartup,
    launchActive: player.launchActive,
    launchDidConnect: player.launchDidConnect,
    launchAttemptSerial: player.launchAttemptSerial ?? 0,
    postControlCounterPending: player.postControlCounterPending ?? false,
    postControlCounterWindow: player.postControlCounterWindow ?? 0,
    postControlCounterOpponentLaunchSerialAtReturn:
      player.postControlCounterOpponentLaunchSerialAtReturn ?? 0,
    postControlCounterLaunchEligible: player.postControlCounterLaunchEligible ?? false,
    dunkStartup: player.dunkStartup,
    dunkActive: player.dunkActive,
    dunkDidConnect: player.dunkDidConnect,
    specialStartup: player.specialStartup,
    specialActive: player.specialActive,
    specialDidResolve: player.specialDidResolve,
    specialDir: player.specialDir ? cloneVec2(player.specialDir) : { x: 0, y: 0 },
    specialDidConnect: player.specialDidConnect ?? false,
    guardDir: player.guardDir ? cloneVec2(player.guardDir) : { x: 0, y: 0 },
    cool: cloneCooldowns(player.cool),
  };
}

function clonePlayers(players: PlayersById<PlayerState>): PlayersById<PlayerState> {
  return {
    P1: clonePlayerState(players.P1),
    P2: clonePlayerState(players.P2),
  };
}

function cloneProjectile(projectile: ProjectileState): ProjectileState {
  return {
    id: projectile.id,
    ownerId: projectile.ownerId,
    pos: cloneVec2(projectile.pos),
    vel: cloneVec2(projectile.vel),
    life: projectile.life,
    hitRadius: projectile.hitRadius ?? 0.8,
    stunSeconds: projectile.stunSeconds ?? 0.7,
    fuelDamage: projectile.fuelDamage ?? 4,
    visualId: projectile.visualId ?? 'default_orb',
  };
}

function isObjectRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function assertSerializableSnapshotValue(value: unknown, path: string): void {
  if (value === undefined) {
    throw new Error(`Invalid state snapshot: ${path} is undefined.`);
  }
  if (value === null) {
    return;
  }
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) {
      throw new Error(`Invalid state snapshot: ${path} must be a finite number.`);
    }
    return;
  }
  if (typeof value === 'boolean' || typeof value === 'string') {
    return;
  }
  if (Array.isArray(value)) {
    for (let index = 0; index < value.length; index += 1) {
      assertSerializableSnapshotValue(value[index], `${path}[${index}]`);
    }
    return;
  }
  if (isObjectRecord(value)) {
    for (const [key, child] of Object.entries(value)) {
      assertSerializableSnapshotValue(child, `${path}.${key}`);
    }
    return;
  }

  throw new Error(`Invalid state snapshot: ${path} has unsupported value type.`);
}

function assertSnapshotRootShape(snapshot: unknown): asserts snapshot is GameState {
  if (!isObjectRecord(snapshot)) {
    throw new Error('Invalid state snapshot: expected object payload.');
  }
  if (!isObjectRecord(snapshot.loadout)) {
    throw new Error('Invalid state snapshot: loadout is required.');
  }
  if (!isObjectRecord(snapshot.players)) {
    throw new Error('Invalid state snapshot: players is required.');
  }
  if (!isObjectRecord(snapshot.players.P1) || !isObjectRecord(snapshot.players.P2)) {
    throw new Error('Invalid state snapshot: players.P1 and players.P2 are required.');
  }
  if (!Array.isArray(snapshot.projectiles)) {
    throw new Error('Invalid state snapshot: projectiles must be an array.');
  }
  if (!isObjectRecord(snapshot.tuning)) {
    throw new Error('Invalid state snapshot: tuning is required.');
  }
}

export const STATE_SNAPSHOT_VERSION = 6;
const LEGACY_STATE_SNAPSHOT_VERSIONS = [1, 2, 3, 4, 5] as const;

interface GameStateSnapshotEnvelope {
  version: number;
  state: GameState;
}

export function createStateSnapshot(state: GameState): GameState {
  return {
    loadout: {
      P1: state.loadout.P1,
      P2: state.loadout.P2,
    },
    characterBalanceOverrides: cloneCharacterBalanceOverrides(state.characterBalanceOverrides),
    rules: resolveRules(state.rules),
    seed: state.seed,
    rngState: state.rngState,
    players: clonePlayers(state.players),
    projectiles: state.projectiles.map(cloneProjectile),
    winner: state.winner,
    gameTime: state.gameTime,
    nextProjectileId: state.nextProjectileId,
    tuning: { ...state.tuning },
  };
}

export function restoreStateFromSnapshot(snapshot: GameState): GameState {
  assertSnapshotRootShape(snapshot);
  let cloned: GameState;
  try {
    cloned = createStateSnapshot(snapshot);
  } catch {
    throw new Error('Invalid state snapshot: failed to clone payload.');
  }
  assertSerializableSnapshotValue(cloned, 'snapshot');
  cloned.tuning = {
    ...createDefaultTuning(),
    ...cloned.tuning,
  };
  return cloned;
}

export function serialiseState(state: GameState): string {
  const snapshot = createStateSnapshot(state);
  assertSerializableSnapshotValue(snapshot, 'snapshot');
  const payload: GameStateSnapshotEnvelope = {
    version: STATE_SNAPSHOT_VERSION,
    state: snapshot,
  };
  return JSON.stringify(payload);
}

export function deserialiseState(serialised: string): GameState {
  let parsed: unknown;
  try {
    parsed = JSON.parse(serialised) as unknown;
  } catch {
    throw new Error('Invalid state snapshot: payload is not valid JSON.');
  }

  if (isObjectRecord(parsed) && 'version' in parsed && 'state' in parsed) {
    const version = Number(parsed.version);
    if (
      !Number.isFinite(version)
      || (
        version !== STATE_SNAPSHOT_VERSION
        && !LEGACY_STATE_SNAPSHOT_VERSIONS.includes(version as 1 | 2 | 3 | 4 | 5)
      )
    ) {
      throw new Error(
        `Unsupported state snapshot version: ${String(parsed.version)}. Expected ${STATE_SNAPSHOT_VERSION} (legacy ${LEGACY_STATE_SNAPSHOT_VERSIONS.join(', ')} are also readable).`,
      );
    }
    return restoreStateFromSnapshot(parsed.state as GameState);
  }

  // Legacy compatibility for direct GameState JSON payloads.
  return restoreStateFromSnapshot(parsed as GameState);
}

function resolveLaunchConnection(
  state: GameState,
  attacker: PlayerState,
  target: PlayerState,
  targetInput: PlayerFrameInput,
): boolean {
  const tuning = state.tuning;
  const attackerStats = getCharacterStats(state, attacker);
  const targetStats = getCharacterStats(state, target);
  const targetMoves = getCharacterMoves(state, target);
  const deltaX = target.pos.x - attacker.pos.x;
  const deltaY = target.pos.y - attacker.pos.y;

  if (defenceHolds(state, target, attacker)) {
    resolveDefence(state, target, attacker);
    return false;
  }

  finishSuperBoost(state, target);
  const dir = normalise(
    deltaX + targetInput.moveX * tuning.launchInputInfluence,
    deltaY + targetInput.moveY * tuning.launchInputInfluence,
  );

  const launchPower = (tuning.launchBasePower * attackerStats.launchBasePowerMultiplier)
    + attacker.chain * (tuning.launchChainBonus * attackerStats.launchChainBonusMultiplier);
  const missingFuelFraction = target.maxFuel > 0
    ? clamp(1 - target.fuel / target.maxFuel, 0, 1)
    : 0;
  const scaledLaunchPower = launchPower
    * (1 + tuning.launchMissingFuelPowerScale * missingFuelFraction);
  target.vel.x = dir.x * scaledLaunchPower;
  target.vel.y = dir.y * scaledLaunchPower;
  target.helpless = tuning.launchHelplessSeconds * targetStats.launchDurationTakenMultiplier;
  target.fuel = Math.max(0, target.fuel - target.maxFuel * tuning.launchFuelDamageFraction);
  target.stunned = 0;
  target.parryStartup = 0;
  target.lastLaunchedBy = attacker.id;
  if (tuning.postControlCounterLaunchClashGraceSeconds > 0) {
    clearPostControlCounterState(target);
    target.postControlCounterPending = true;
  }
  attacker.launchFlash = LAUNCH_FLASH_SECONDS;
  target.launchFlash = LAUNCH_FLASH_SECONDS;

  attacker.chain += 1;
  attacker.chainTimer = tuning.chainWindowSeconds;
  return true;
}

function resolveLaunchClash(
  state: GameState,
  attacker: PlayerState,
  target: PlayerState,
  cause: SimulationLaunchClashCause,
  observer?: SimulationStepObserver,
): void {
  const deltaX = target.pos.x - attacker.pos.x;
  const deltaY = target.pos.y - attacker.pos.y;
  const distance = Math.hypot(deltaX, deltaY);
  const fallbackDir = normalise(target.vel.x - attacker.vel.x, target.vel.y - attacker.vel.y);
  const dir = distance > 0.001
    ? { x: deltaX / distance, y: deltaY / distance }
    : (Math.hypot(fallbackDir.x, fallbackDir.y) > 0 ? fallbackDir : { x: 1, y: 0 });
  const midpoint = {
    x: (attacker.pos.x + target.pos.x) * 0.5,
    y: (attacker.pos.y + target.pos.y) * 0.5,
  };
  const clashDistance = Math.max(
    attacker.radius + target.radius + state.tuning.launchClashSeparationPadding,
    distance + 6,
  );
  const clashImpulse = state.tuning.launchBasePower * state.tuning.launchClashRecoilMultiplier;
  const attackerRecovery = framesToSeconds(getCharacterMoves(state, attacker).launch.recoveryOnWhiffFrames) * 0.55;
  const targetRecovery = framesToSeconds(getCharacterMoves(state, target).launch.recoveryOnWhiffFrames) * 0.55;

  attacker.pos.x = midpoint.x - dir.x * clashDistance * 0.5;
  attacker.pos.y = midpoint.y - dir.y * clashDistance * 0.5;
  target.pos.x = midpoint.x + dir.x * clashDistance * 0.5;
  target.pos.y = midpoint.y + dir.y * clashDistance * 0.5;

  attacker.vel.x = -dir.x * clashImpulse;
  attacker.vel.y = -dir.y * clashImpulse;
  target.vel.x = dir.x * clashImpulse;
  target.vel.y = dir.y * clashImpulse;

  attacker.launchFlash = LAUNCH_FLASH_SECONDS;
  target.launchFlash = LAUNCH_FLASH_SECONDS;
  attacker.endLag = Math.max(attacker.endLag, attackerRecovery);
  target.endLag = Math.max(target.endLag, targetRecovery);
  attacker.cool.launch = Math.max(attacker.cool.launch, attackerRecovery);
  target.cool.launch = Math.max(target.cool.launch, targetRecovery);

  clearLaunchAttempt(attacker);
  clearLaunchAttempt(target);
  resetChain(attacker);
  resetChain(target);
  observer?.onLaunchClash?.({
    cause,
    gracePlayerId: cause === 'post_control_counter_launch' ? target.id : null,
  });
}

function startLaunchAttempt(state: GameState, player: PlayerState): boolean {
  const launchFrameData = getCharacterMoves(state, player).launch;
  // A Void Step's arrival comes out with the weapon drawn: a launch cancels it.
  const fromArrival = voidStepArriving(state, player);
  if (
    player.cool.launch > 0
    || player.parryStartup > 0
    || player.endLag > 0
    || player.launchStartup > 0
    || player.launchActive > 0
    || player.dunkStartup > 0
    || player.dunkActive > 0
    || (!fromArrival && (player.specialStartup > 0 || player.specialActive > 0))
  ) {
    return false;
  }
  if (fromArrival) {
    const specialTiming = getCharacterMoves(state, player).special.timing;
    player.cool.special = Math.max(player.cool.special, framesToSeconds(specialTiming.cooldownFrames));
    clearSpecialAttempt(player);
  }
  player.launchStartup = framesToSeconds(launchFrameData.startupFrames);
  player.launchActive = player.launchStartup > 0 ? 0 : framesToSeconds(launchFrameData.activeFrames);
  player.launchDidConnect = false;
  player.postControlCounterLaunchEligible = false;
  if (state.tuning.postControlCounterLaunchClashGraceSeconds > 0) {
    player.launchAttemptSerial += 1;
  }
  const startupAndActiveSeconds = framesToSeconds(
    launchFrameData.startupFrames + launchFrameData.activeFrames,
  );
  player.cool.launch = Math.max(player.cool.launch, startupAndActiveSeconds);
  return true;
}

function hasAttackCommitment(player: PlayerState): boolean {
  return player.parryStartup > 0
    || player.launchStartup > 0
    || player.launchActive > 0
    || player.dunkStartup > 0
    || player.dunkActive > 0
    || player.specialStartup > 0
    || player.specialActive > 0;
}

function startParryAttempt(
  state: GameState,
  playerId: PlayerId,
  input: PlayerFrameInput,
  combatBoostStepState: CombatBoostStepState,
  observer?: SimulationStepObserver,
): boolean {
  const player = state.players[playerId];
  if (
    state.winner
    || !input.parry
    || player.parry > 0
    || player.endLag > 0
    || player.recovering > 0
    || player.stunned > 0
    || player.helpless > 0
    || hasAttackCommitment(player)
  ) {
    return false;
  }
  const parryMove = getCharacterMoves(state, player).parry;
  player.parryStartup = framesToSeconds(parryMove.startupFrames);
  if (player.parryStartup <= 0) {
    activateParry(state, player);
  }
  player.parryFlash = PARRY_FLASH_SECONDS;
  recordAcceptedActionStart(state, playerId, 'parry', observer);
  armCombatBoostLock(state, player, combatBoostStepState);
  return true;
}

function activateParry(state: GameState, player: PlayerState): void {
  const move = getCharacterMoves(state, player).parry;
  player.parry = framesToSeconds(move.activeFrames);
  player.endLag = Math.max(player.endLag, framesToSeconds(move.recoveryFrames));
}

function advanceParryStartup(state: GameState, player: PlayerState, dt: number): void {
  if (player.parryStartup <= 0) {
    return;
  }
  if (player.stunned > 0 || player.helpless > 0 || player.recovering > 0) {
    player.parryStartup = 0;
    return;
  }
  player.parryStartup = decrementSimulationTimer(player.parryStartup, dt);
  if (player.parryStartup <= 0) {
    activateParry(state, player);
  }
}

/**
 * The attacker's active launch reaches the target: the bodies plus its reach. A fighter gone
 * into a Void Step can't be reached.
 */
function launchInRange(state: GameState, attacker: PlayerState, target: PlayerState): boolean {
  const reach = getCharacterMoves(state, attacker).launch.reach;
  return !inVoid(state, target)
    && distanceVec2(attacker.pos, target.pos) <= attacker.radius + target.radius + reach;
}

/** A launch that lands this frame unless the other lands too (a clash). */
function launchConnectsNow(state: GameState, attacker: PlayerState, target: PlayerState): boolean {
  return attacker.launchStartup <= 0
    && attacker.launchActive > 0
    && attacker.stunned <= 0
    && attacker.helpless <= 0
    && attacker.recovering <= 0
    && !state.winner
    && launchInRange(state, attacker, target);
}

function advanceLaunchAttempt(
  state: GameState,
  attacker: PlayerState,
  target: PlayerState,
  targetInput: PlayerFrameInput,
  targetFrameStart: LaunchAttemptFrameState,
  dt: number,
  observer?: SimulationStepObserver,
): void {
  const launchFrameData = getCharacterMoves(state, attacker).launch;

  if (attacker.launchStartup > 0) {
    attacker.launchStartup = decrementSimulationTimer(attacker.launchStartup, dt);
    if (attacker.launchStartup <= 0) {
      attacker.launchActive = framesToSeconds(launchFrameData.activeFrames);
      attacker.launchDidConnect = false;
    }
    return;
  }

  if (attacker.launchActive <= 0) {
    return;
  }

  if (attacker.stunned > 0 || attacker.helpless > 0 || attacker.recovering > 0 || state.winner) {
    clearLaunchAttempt(attacker);
    return;
  }

  if (launchInRange(state, attacker, target)) {
    let clashCause: SimulationLaunchClashCause | null = null;
    if (targetFrameStart.active > 0) {
      clashCause = 'simultaneous_active';
    } else if (
      state.tuning.startupClashGraceSeconds > 0
      && targetFrameStart.startup > 0
      && decrementSimulationTimer(targetFrameStart.startup, state.tuning.startupClashGraceSeconds) === 0
    ) {
      clashCause = 'global_startup_grace';
    } else if (
      state.tuning.postControlCounterLaunchClashGraceSeconds > 0
      && target.postControlCounterLaunchEligible
      && targetFrameStart.startup > 0
      && decrementSimulationTimer(targetFrameStart.startup, state.tuning.postControlCounterLaunchClashGraceSeconds) === 0
      && attacker.launchAttemptSerial > target.postControlCounterOpponentLaunchSerialAtReturn
    ) {
      clashCause = 'post_control_counter_launch';
    }
    if (clashCause) {
      resolveLaunchClash(state, attacker, target, clashCause, observer);
      return;
    }
    const didConnect = resolveLaunchConnection(state, attacker, target, targetInput);
    clearLaunchAttempt(attacker);
    if (didConnect) {
      const hitRecoverySeconds = framesToSeconds(launchFrameData.recoveryOnHitFrames);
      attacker.endLag = Math.max(attacker.endLag, hitRecoverySeconds);
      attacker.cool.launch = Math.max(attacker.cool.launch, hitRecoverySeconds);
    }
    return;
  }

  attacker.launchActive = decrementSimulationTimer(attacker.launchActive, dt);
  if (attacker.launchActive <= 0) {
    const whiffRecoverySeconds = framesToSeconds(launchFrameData.recoveryOnWhiffFrames);
    attacker.endLag = Math.max(attacker.endLag, whiffRecoverySeconds);
    attacker.cool.launch = Math.max(attacker.cool.launch, whiffRecoverySeconds);
    clearLaunchAttempt(attacker);
  }
}

/**
 * After a dunk lands the dunker holds, without control, while the dunked fighter is down,
 * so it can't chase the recovery and both come back together in neutral. It is held as
 * stunned: nothing can punish it, since the dunked fighter can't act either, and both
 * timers run out on the same frame at the default full share.
 */
function holdDunker(state: GameState, attacker: PlayerState, target: PlayerState): void {
  if (state.winner || target.recovering <= 0) {
    return;
  }
  const hold = target.recovering * state.tuning.dunkHitHoldShare;
  if (hold <= 0) {
    return;
  }
  attacker.stunned = Math.max(attacker.stunned, hold);
  finishCommittedBoost(attacker, true);
  finishSuperBoost(state, attacker);
}

function startDunkRecovery(state: GameState, attacker: PlayerState, target: PlayerState): void {
  const tuning = state.tuning;
  const targetStats = getCharacterStats(state, target);
  finishSuperBoost(state, target);
  if (target.fuel <= 0) {
    if (state.rules.allowDunkWin) {
      state.winner = attacker.id;
      return;
    }
    target.fuel = target.maxFuel;
  }

  const recoveryCost = Math.min(
    target.maxFuel * tuning.dunkRecoveryFuelFraction * targetStats.dunkRecoveryFuelMultiplier,
    target.fuel,
  );
  target.fuel = Math.max(0, target.fuel - recoveryCost);

  const toCenter = normalise(-target.pos.x, -target.pos.y);
  const awayFromAttacker = normalise(target.pos.x - attacker.pos.x, target.pos.y - attacker.pos.y);
  const recoveryDir = normalise(toCenter.x * 0.72 + awayFromAttacker.x * 0.28, toCenter.y * 0.72 + awayFromAttacker.y * 0.28);

  target.recovering = tuning.dunkRecoveryDurationSeconds;
  target.recoveryDuration = tuning.dunkRecoveryDurationSeconds;
  target.recoveryDir = recoveryDir;
  target.helpless = 0;
  target.stunned = 0;
  target.parry = 0;
  target.parryStartup = 0;
  target.endLag = 0;
  clearBoostState(target);
  target.vel.x = recoveryDir.x * tuning.dunkRecoveryMoveSpeed;
  target.vel.y = recoveryDir.y * tuning.dunkRecoveryMoveSpeed;
  target.lastLaunchedBy = null;
  clearPostControlCounterState(target);
  clearLaunchAttempt(target);
  clearDunkAttempt(target);
  clearSpecialAttempt(target);
  target.cool.launch = 0;
  target.cool.dunk = 0;
  target.cool.special = 0;
  target.cool.boost = 0;

  resetChain(attacker);
  clearLaunchAttempt(attacker);
  clearDunkAttempt(attacker);
  clearSpecialAttempt(attacker);
  resetChain(target);
}

function startDunkAttempt(state: GameState, player: PlayerState): boolean {
  const dunkFrameData = getCharacterMoves(state, player).dunk;
  if (
    player.cool.dunk > 0
    || player.parryStartup > 0
    || player.endLag > 0
    || player.dunkStartup > 0
    || player.dunkActive > 0
    || player.launchStartup > 0
    || player.launchActive > 0
    || player.specialStartup > 0
    || player.specialActive > 0
  ) {
    return false;
  }

  player.dunkStartup = framesToSeconds(dunkFrameData.startupFrames);
  player.dunkActive = player.dunkStartup > 0 ? 0 : framesToSeconds(dunkFrameData.activeFrames);
  player.dunkDidConnect = false;
  player.dunkFlash = DUNK_FLASH_SECONDS;
  const startupAndActiveSeconds = framesToSeconds(dunkFrameData.startupFrames + dunkFrameData.activeFrames);
  player.cool.dunk = Math.max(player.cool.dunk, startupAndActiveSeconds);
  return true;
}

function advanceDunkAttempt(
  state: GameState,
  attacker: PlayerState,
  target: PlayerState,
  dt: number,
): void {
  const dunkFrameData = getCharacterMoves(state, attacker).dunk;

  if (attacker.dunkStartup > 0) {
    attacker.dunkStartup = decrementSimulationTimer(attacker.dunkStartup, dt);
    if (attacker.dunkStartup <= 0) {
      attacker.dunkActive = framesToSeconds(dunkFrameData.activeFrames);
      attacker.dunkDidConnect = false;
    }
    return;
  }

  if (attacker.dunkActive <= 0) {
    return;
  }

  if (attacker.stunned > 0 || attacker.helpless > 0 || attacker.recovering > 0 || state.winner) {
    clearDunkAttempt(attacker);
    return;
  }

  const inRange = !inVoid(state, target)
    && distanceVec2(attacker.pos, target.pos) <= dunkFrameData.hitRange;
  if (inRange && defenceHolds(state, target, attacker)) {
    // A parry or guard turns a dunk aside as it does a launch (James, 2026-12-08).
    resolveDefence(state, target, attacker);
    clearDunkAttempt(attacker);
    return;
  }
  if (inRange) {
    attacker.dunkDidConnect = true;
    startDunkRecovery(state, attacker, target);
    clearDunkAttempt(attacker);
    const hitRecoverySeconds = framesToSeconds(dunkFrameData.recoveryOnHitFrames);
    attacker.endLag = Math.max(attacker.endLag, hitRecoverySeconds);
    attacker.cool.dunk = Math.max(attacker.cool.dunk, hitRecoverySeconds);
    holdDunker(state, attacker, target);
    return;
  }

  attacker.dunkActive = decrementSimulationTimer(attacker.dunkActive, dt);
  if (attacker.dunkActive <= 0) {
    const whiffRecoverySeconds = framesToSeconds(dunkFrameData.recoveryOnWhiffFrames);
    attacker.endLag = Math.max(attacker.endLag, whiffRecoverySeconds);
    attacker.cool.dunk = Math.max(attacker.cool.dunk, whiffRecoverySeconds);
    clearDunkAttempt(attacker);
  }
}

function spawnSpecialProjectile(state: GameState, attacker: PlayerState, target: PlayerState): boolean {
  const projectileMove = getCharacterMoves(state, attacker).special.projectile;
  if (!projectileMove) {
    return false;
  }

  const dir = normalise(target.pos.x - attacker.pos.x, target.pos.y - attacker.pos.y);
  state.projectiles.push({
    id: state.nextProjectileId,
    ownerId: attacker.id,
    pos: {
      x: attacker.pos.x + dir.x * (attacker.radius + 0.9),
      y: attacker.pos.y + dir.y * (attacker.radius + 0.9),
    },
    vel: {
      x: dir.x * projectileMove.speed,
      y: dir.y * projectileMove.speed,
    },
    life: projectileMove.lifeSeconds,
    hitRadius: projectileMove.hitRadius,
    stunSeconds: projectileMove.stunSeconds,
    fuelDamage: projectileMove.fuelDamage,
    visualId: projectileMove.visualId,
  });
  state.nextProjectileId += 1;
  return true;
}

/**
 * Whether a reel from the attacker catches the target now: within its range of the body's
 * centre and inside its arc about the way it aimed as it started. A parry or guard doesn't
 * stop it, but a launched or dunked fighter is out of its reach.
 */
function reelCatches(state: GameState, attacker: PlayerState, target: PlayerState): boolean {
  const specialMove = getCharacterMoves(state, attacker).special;
  const reel = specialMove.reel;
  if (!reel || target.helpless > 0 || target.recovering > 0 || inVoid(state, target)) {
    return false;
  }
  const dx = target.pos.x - attacker.pos.x;
  const dy = target.pos.y - attacker.pos.y;
  const distance = Math.hypot(dx, dy);
  if (distance > specialMove.size.range) {
    return false;
  }
  if (reel.arcDegrees >= 180 || distance <= 0.001) {
    return true;
  }
  const aim = attacker.specialDir;
  return (dx * aim.x + dy * aim.y) / distance >= cosDegrees(reel.arcDegrees);
}

/** The attacker's reel resolves this frame: its first active frame, with it still in control. */
function reelResolvesNow(state: GameState, attacker: PlayerState): boolean {
  return getCharacterMoves(state, attacker).special.behaviorId === 'special.reel_grab.v1'
    && attacker.specialStartup <= 0
    && attacker.specialActive > 0
    && !attacker.specialDidResolve
    && attacker.stunned <= 0
    && attacker.helpless <= 0
    && attacker.recovering <= 0
    && !state.winner;
}

/** The arms catch: the target is stunned and its parry or guard torn away, and the haul begins. */
function catchWithReel(state: GameState, attacker: PlayerState, target: PlayerState, stunFrames: number): void {
  setStunned(state, target, framesToSeconds(stunFrames));
  target.parry = 0;
  dropGuard(target);
  target.vel.x = 0;
  target.vel.y = 0;
  attacker.specialDidConnect = true;
}

/**
 * Haul a reel's catch in along the line between the two, arriving just in front of the
 * attacker on the last active frame. It never pushes a catch that is already that close.
 */
function haulReelCatch(state: GameState, attacker: PlayerState, target: PlayerState, dt: number): void {
  const reel = getCharacterMoves(state, attacker).special.reel;
  if (!reel || target.stunned <= 0 || target.recovering > 0) {
    return;
  }
  const dx = target.pos.x - attacker.pos.x;
  const dy = target.pos.y - attacker.pos.y;
  const distance = Math.hypot(dx, dy);
  const front = attacker.radius + target.radius + reel.pullGap;
  target.vel.x = 0;
  target.vel.y = 0;
  if (distance <= front || distance <= 0.001) {
    return;
  }
  const share = attacker.specialActive > dt ? dt / attacker.specialActive : 1;
  const next = distance + (front - distance) * share;
  target.pos.x = attacker.pos.x + (dx / distance) * next;
  target.pos.y = attacker.pos.y + (dy / distance) * next;
}

const VOID_STEP_BEHAVIOR_ID = 'special.void_step.v1';
/** A Void Step never lands its fighter closer than this to the arena wall. */
const VOID_STEP_WALL_MARGIN = 0.5;

/**
 * The fighter is gone into a Void Step: unseen and untouchable, held behind its target, for
 * the step's void frames from the vanish (counted with half a frame's margin, so the timer's
 * float steps never shift it).
 */
function inVoid(state: GameState, player: PlayerState): boolean {
  if (!player.specialDidConnect || player.specialActive <= 0) {
    return false;
  }
  const special = getCharacterMoves(state, player).special;
  return special.behaviorId === VOID_STEP_BEHAVIOR_ID && voidStepGone(special, player.specialActive);
}

/** The fighter is back from a Void Step, in its arrival: the rest of its active frames. */
function voidStepArriving(state: GameState, player: PlayerState): boolean {
  return player.specialDidConnect === true
    && player.specialActive > 0
    && getCharacterMoves(state, player).special.behaviorId === VOID_STEP_BEHAVIOR_ID
    && !inVoid(state, player);
}

/**
 * Whether a Void Step from the attacker finds its target now: within its range of the body's
 * centre, and not launched, dunked or gone into a Void Step of its own.
 */
function voidStepReaches(state: GameState, attacker: PlayerState, target: PlayerState): boolean {
  const specialMove = getCharacterMoves(state, attacker).special;
  return specialMove.voidStep !== undefined
    && target.helpless <= 0
    && target.recovering <= 0
    && !inVoid(state, target)
    && distanceVec2(attacker.pos, target.pos) <= specialMove.size.range;
}

/** The attacker's Void Step resolves this frame: its first active frame, with it still in control. */
function voidStepResolvesNow(state: GameState, attacker: PlayerState): boolean {
  return getCharacterMoves(state, attacker).special.behaviorId === VOID_STEP_BEHAVIOR_ID
    && attacker.specialStartup <= 0
    && attacker.specialActive > 0
    && !attacker.specialDidResolve
    && attacker.stunned <= 0
    && attacker.helpless <= 0
    && attacker.recovering <= 0
    && !state.winner;
}

/**
 * Where a Void Step holds its fighter: behind the target on the far side from where it
 * vanished (along `specialDir`), the bodies `behindGap` apart. Where that would be past the
 * arena wall it turns round the target, toward the side it was already on, just as far as it
 * must to stay inside. Arithmetic and square roots only, so every engine agrees.
 */
function voidStepLanding(state: GameState, attacker: PlayerState, target: PlayerState): Vec2 {
  const voidStep = getCharacterMoves(state, attacker).special.voidStep;
  const reach = attacker.radius + target.radius + (voidStep?.behindGap ?? 0);
  const limit = ARENA_RADIUS - VOID_STEP_WALL_MARGIN;
  let ux = attacker.specialDir.x;
  let uy = attacker.specialDir.y;
  const tx = target.pos.x;
  const ty = target.pos.y;
  const ex = tx + ux * reach;
  const ey = ty + uy * reach;
  const targetFromCentre = Math.hypot(tx, ty);
  if (ex * ex + ey * ey > limit * limit && targetFromCentre > 1e-6 && reach > 1e-6) {
    // Every direction u with |target + u * reach| <= limit has (target . u) <= k.
    const k = (limit * limit - targetFromCentre * targetFromCentre - reach * reach) / (2 * reach);
    const along = clamp(k / targetFromCentre, -1, 1);
    const outX = tx / targetFromCentre;
    const outY = ty / targetFromCentre;
    const side = ux * -outY + uy * outX >= 0 ? 1 : -1;
    const across = Math.sqrt(Math.max(0, 1 - along * along)) * side;
    ux = outX * along - outY * across;
    uy = outY * along + outX * across;
  }
  return { x: tx + ux * reach, y: ty + uy * reach };
}

/** Hold a Void Step's fighter where it will reappear, still. */
function holdInVoid(state: GameState, attacker: PlayerState, target: PlayerState): void {
  attacker.pos = voidStepLanding(state, attacker, target);
  attacker.vel.x = 0;
  attacker.vel.y = 0;
}

/** The Void Step's vanish: it fixes the way through the target and goes. */
function vanishIntoVoid(state: GameState, attacker: PlayerState, target: PlayerState): void {
  const through = normalise(target.pos.x - attacker.pos.x, target.pos.y - attacker.pos.y);
  attacker.specialDir = through.x === 0 && through.y === 0
    ? { x: attacker.id === 'P1' ? 1 : -1, y: 0 }
    : through;
  attacker.specialDidConnect = true;
  finishCommittedBoost(attacker, true);
  finishSuperBoost(state, attacker);
  holdInVoid(state, attacker, target);
}

function executeSpecial(
  state: GameState,
  attacker: PlayerState,
  target: PlayerState,
): boolean {
  const specialMove = getCharacterMoves(state, attacker).special;
  switch (specialMove.behaviorId) {
    case 'special.projectile.v1':
      return spawnSpecialProjectile(state, attacker, target);
    case 'special.command_grab.v1': {
      const inRange = !inVoid(state, target)
        && distanceVec2(attacker.pos, target.pos) <= specialMove.size.range;
      if (!inRange || !specialMove.commandGrab) {
        return false;
      }
      setStunned(state, target, framesToSeconds(specialMove.commandGrab.stunFrames));
      return true;
    }
    case 'special.movement_dash.v1': {
      const moveData = specialMove.movement;
      if (!moveData) {
        return false;
      }
      const committedDir = attacker.specialDir ?? { x: 0, y: 0 };
      const dir = Math.hypot(committedDir.x, committedDir.y) > 0
        ? normalise(committedDir.x, committedDir.y)
        : normalise(target.pos.x - attacker.pos.x, target.pos.y - attacker.pos.y);
      attacker.vel.x = dir.x * moveData.dashSpeed;
      attacker.vel.y = dir.y * moveData.dashSpeed;
      return true;
    }
    case 'special.block_guard.v1': {
      if (!specialMove.block) {
        return false;
      }
      attacker.parry = Math.max(attacker.parry, framesToSeconds(specialMove.block.guardFrames));
      attacker.guardDir = normalise(target.pos.x - attacker.pos.x, target.pos.y - attacker.pos.y);
      return true;
    }
    case 'special.reel_grab.v1': {
      if (!specialMove.reel || !reelCatches(state, attacker, target)) {
        return false;
      }
      catchWithReel(state, attacker, target, specialMove.reel.stunFrames);
      return true;
    }
    case 'special.void_step.v1': {
      if (!voidStepReaches(state, attacker, target)) {
        return false;
      }
      vanishIntoVoid(state, attacker, target);
      return true;
    }
    default:
      return false;
  }
}

function startSpecialAttempt(
  state: GameState,
  player: PlayerState,
  target: PlayerState,
  playerInput: PlayerFrameInput,
): boolean {
  const playerStats = getCharacterStats(state, player);
  const specialMove = getCharacterMoves(state, player).special;
  if (
    player.cool.special > 0
    || player.parryStartup > 0
    || player.endLag > 0
    || player.specialStartup > 0
    || player.specialActive > 0
    || player.launchStartup > 0
    || player.launchActive > 0
    || player.dunkStartup > 0
    || player.dunkActive > 0
  ) {
    return false;
  }
  if (!tryConsumeFuel(player, specialMove.fuelCost * playerStats.specialFuelCostMultiplier)) {
    return false;
  }

  player.specialStartup = framesToSeconds(specialMove.timing.startupFrames);
  player.specialActive = player.specialStartup > 0 ? 0 : framesToSeconds(specialMove.timing.activeFrames);
  player.specialDidResolve = false;
  const inputAuthority = state.tuning.committedLocomotionInputAuthority;
  const inputDir = normalise(playerInput.moveX, playerInput.moveY);
  player.specialDir = specialMove.behaviorId === 'special.movement_dash.v1'
    && inputAuthority > 0
    && Math.hypot(inputDir.x, inputDir.y) > 0
    ? resolveCommittedLocomotionDirection(player, target, playerInput, inputAuthority)
    // A reel aims where the opponent is as it starts; its telegraph is the time to leave.
    : specialMove.behaviorId === 'special.reel_grab.v1'
      ? normalise(target.pos.x - player.pos.x, target.pos.y - player.pos.y)
      : { x: 0, y: 0 };
  player.specialFlash = SPECIAL_FLASH_SECONDS;

  const startupAndActiveSeconds = framesToSeconds(
    specialMove.timing.startupFrames + specialMove.timing.activeFrames,
  );
  player.cool.special = Math.max(
    player.cool.special,
    startupAndActiveSeconds + framesToSeconds(specialMove.timing.cooldownFrames),
  );
  return true;
}

function advanceSpecialAttempt(
  state: GameState,
  attacker: PlayerState,
  target: PlayerState,
  dt: number,
): void {
  const specialMove = getCharacterMoves(state, attacker).special;

  if (attacker.specialStartup > 0) {
    attacker.specialStartup = decrementSimulationTimer(attacker.specialStartup, dt);
    if (attacker.specialStartup <= 0) {
      attacker.specialActive = framesToSeconds(specialMove.timing.activeFrames);
      attacker.specialDidResolve = false;
    }
    return;
  }

  if (attacker.specialActive <= 0) {
    return;
  }

  if (attacker.stunned > 0 || attacker.helpless > 0 || attacker.recovering > 0 || state.winner) {
    clearSpecialAttempt(attacker);
    return;
  }

  if (!attacker.specialDidResolve) {
    executeSpecial(state, attacker, target);
    attacker.specialDidResolve = true;
  }
  if (attacker.specialDidConnect) {
    haulReelCatch(state, attacker, target, dt);
    if (inVoid(state, attacker)) {
      holdInVoid(state, attacker, target);
    }
  } else if (specialMove.voidStep) {
    // A Void Step that found no one (or tangled with another) ends at once.
    attacker.specialActive = 0;
  }

  attacker.specialActive = decrementSimulationTimer(attacker.specialActive, dt);
  if (attacker.specialActive <= 0) {
    // A reel that caught nothing, or a Void Step that found no one, takes its longer whiff
    // recovery.
    const whiffRecoveryFrames = specialMove.reel?.recoveryOnWhiffFrames
      ?? specialMove.voidStep?.recoveryOnWhiffFrames;
    const recoveryFrames = whiffRecoveryFrames !== undefined && !attacker.specialDidConnect
      ? whiffRecoveryFrames
      : specialMove.timing.recoveryFrames;
    const recoverySeconds = framesToSeconds(recoveryFrames);
    attacker.endLag = Math.max(attacker.endLag, recoverySeconds);
    attacker.cool.special = Math.max(
      attacker.cool.special,
      recoverySeconds + framesToSeconds(specialMove.timing.cooldownFrames),
    );
    clearSpecialAttempt(attacker);
  }
}

function clearBoostState(player: PlayerState): void {
  player.boostActive = false;
  player.boostHeldTime = 0;
  player.boostDir = { x: 0, y: 0 };
}

function applyDunkStartupPursuit(
  state: GameState,
  attacker: PlayerState,
  target: PlayerState,
  dt: number,
): void {
  if (attacker.dunkStartup <= 0 || target.helpless <= 0) {
    return;
  }

  const dunkFrameData = getCharacterMoves(state, attacker).dunk;
  if (dunkFrameData.startupPursuitSpeed <= 0 || dunkFrameData.startupTracking <= 0) {
    return;
  }

  const leadSeconds = Math.min(attacker.dunkStartup, 0.18);
  const aimX = target.pos.x + target.vel.x * leadSeconds - attacker.pos.x;
  const aimY = target.pos.y + target.vel.y * leadSeconds - attacker.pos.y;
  const pursuitDirection = normalise(aimX, aimY);
  if (pursuitDirection.x === 0 && pursuitDirection.y === 0) {
    return;
  }

  const currentSpeed = Math.hypot(attacker.vel.x, attacker.vel.y);
  const pursuitSpeed = Math.max(
    dunkFrameData.startupPursuitSpeed,
    Math.min(currentSpeed, dunkFrameData.startupPursuitSpeed * 1.25),
  );
  const frameEquivalent = Math.max(0, dt * SIMULATION_FRAME_RATE_HZ);
  const trackingBlend = 1 - Math.pow(1 - clamp(dunkFrameData.startupTracking, 0, 1), frameEquivalent);
  attacker.vel.x = lerp(attacker.vel.x, pursuitDirection.x * pursuitSpeed, trackingBlend);
  attacker.vel.y = lerp(attacker.vel.y, pursuitDirection.y * pursuitSpeed, trackingBlend);
}

function resolveCommittedLocomotionDirection(
  player: PlayerState,
  target: PlayerState,
  playerInput: PlayerFrameInput,
  inputAuthority: number,
): Vec2 {
  const toTarget = normalise(target.pos.x - player.pos.x, target.pos.y - player.pos.y);
  const inputDir = normalise(playerInput.moveX, playerInput.moveY);
  if (
    Math.hypot(toTarget.x, toTarget.y) > 0
    && inputAuthority > 0
    && Math.hypot(inputDir.x, inputDir.y) > 0
  ) {
    const authority = clamp(inputAuthority, 0, 1);
    const blended = normalise(
      lerp(toTarget.x, inputDir.x, authority),
      lerp(toTarget.y, inputDir.y, authority),
    );
    if (Math.hypot(blended.x, blended.y) > 0) {
      return blended;
    }
    return authority >= 0.5 ? inputDir : toTarget;
  }
  if (Math.hypot(toTarget.x, toTarget.y) > 0) {
    return toTarget;
  }
  if (Math.hypot(inputDir.x, inputDir.y) > 0) {
    return inputDir;
  }
  const velocityDir = normalise(player.vel.x, player.vel.y);
  if (Math.hypot(velocityDir.x, velocityDir.y) > 0) {
    return velocityDir;
  }
  return player.id === 'P1' ? { x: 1, y: 0 } : { x: -1, y: 0 };
}

function startCommittedBoost(
  state: GameState,
  player: PlayerState,
  target: PlayerState,
  playerInput: PlayerFrameInput,
): boolean {
  if (player.boostActive || player.cool.boost > 0) {
    return false;
  }
  player.boostActive = true;
  player.boostHeldTime = 0;
  player.boostDir = resolveCommittedLocomotionDirection(
    player,
    target,
    playerInput,
    state.tuning.committedLocomotionInputAuthority,
  );
  return true;
}

function finishCommittedBoost(player: PlayerState, interrupted = false): void {
  if (!player.boostActive) {
    return;
  }
  const heldRatio = clamp(player.boostHeldTime / 0.38, 0, 1);
  const recovery = interrupted
    ? 0.1
    : lerp(0.14, 0.34, heldRatio);
  player.cool.boost = Math.max(player.cool.boost, recovery);
  clearBoostState(player);
}

function armCombatBoostLock(
  state: GameState,
  player: PlayerState,
  stepState: CombatBoostStepState,
): void {
  const delaySeconds = state.tuning.combatBoostReacquireDelaySeconds;
  if (delaySeconds <= 0) {
    return;
  }

  const cancelledActiveBoost = player.boostActive;
  finishCommittedBoost(player, true);
  player.combatBoostLockRemaining = Math.max(
    player.combatBoostLockRemaining,
    delaySeconds,
  );
  stepState.cancelledActiveBoost ||= cancelledActiveBoost;
}

function getCombatBoostLockPhase(
  player: PlayerState,
): SimulationCombatBoostLockFrame['phase'] {
  if (hasAttackCommitment(player) || player.parry > 0) {
    return 'commitment';
  }
  if (
    player.endLag > 0
    || player.stunned > 0
    || player.helpless > 0
    || player.recovering > 0
  ) {
    return 'recovery';
  }
  return 'delay';
}

function emitCombatBoostLockFrame(
  state: GameState,
  playerId: PlayerId,
  playerInput: PlayerFrameInput,
  stepState: CombatBoostStepState,
  observer?: SimulationStepObserver,
): void {
  const player = state.players[playerId];
  if (
    state.tuning.combatBoostReacquireDelaySeconds <= 0
    || player.combatBoostLockRemaining <= 0
  ) {
    return;
  }
  observer?.onCombatBoostLockFrame?.({
    playerId,
    phase: getCombatBoostLockPhase(player),
    inputHeld: playerInput.boost,
    cancelledActiveBoost: stepState.cancelledActiveBoost,
  });
}

function applyBoostHold(
  player: PlayerState,
  speed: number,
  accelerationSeconds: number,
  controlMultiplier = 1,
): void {
  if (player.helpless > 0) {
    return;
  }
  const speedRatio = accelerationSeconds > 0
    ? clamp(player.boostHeldTime / accelerationSeconds, 0, 1)
    : 1;
  const blend = clamp(controlMultiplier, 0, 1);
  player.vel.x = lerp(player.vel.x, player.boostDir.x * speed * speedRatio, blend);
  player.vel.y = lerp(player.vel.y, player.boostDir.y * speed * speedRatio, blend);
}

function resolveHelplessReleaseSpeed(player: PlayerState, state: GameState): number {
  const stats = getCharacterStats(state, player);
  const moves = getCharacterMoves(state, player);
  return tuningAwareBoostSpeed(state)
    * stats.boostSpeedMultiplier
    * moves.boost.holdSpeedMultiplier
    * state.tuning.helplessReleaseSpeedRatio;
}

function tuningAwareBoostSpeed(state: GameState): number {
  return state.tuning.boostHoldSpeed;
}

function startSuperBoost(state: GameState, player: PlayerState, playerInput: PlayerFrameInput): boolean {
  const tuning = state.tuning;
  const playerStats = getCharacterStats(state, player);
  const superBoostMove = getCharacterMoves(state, player).superBoost;
  if (player.superBoost > 0 || player.helpless > 0 || player.endLag > 0 || player.parryStartup > 0) {
    return false;
  }
  const inputLengthSq = playerInput.moveX * playerInput.moveX + playerInput.moveY * playerInput.moveY;
  if (inputLengthSq <= 0) {
    return false;
  }
  if (!tryConsumeFuel(player, superBoostMove.startFuelCost * tuning.superBoostFuelMultiplier * playerStats.superFuelMultiplier)) {
    return false;
  }

  player.superBoost = 1;
  player.superTime = 0;
  player.superDistance = 0;
  player.superTurnPenalty = 0;
  player.superDir = normalise(playerInput.moveX, playerInput.moveY);
  player.didCommitAttackDuringSuperBoost = false;
  return true;
}

function finishSuperBoost(state: GameState, player: PlayerState): void {
  const tuning = state.tuning;
  const playerStats = getCharacterStats(state, player);
  const superBoostMove = getCharacterMoves(state, player).superBoost;
  if (player.superBoost <= 0) {
    return;
  }
  player.superBoost = 0;
  const fuelScale = tuning.superBoostFuelMultiplier * playerStats.superFuelMultiplier;
  const travelCost = player.superDistance * superBoostMove.travelFuelPerDistance * fuelScale;
  const turnCost = player.superTurnPenalty * fuelScale;
  const commitPenalty = player.didCommitAttackDuringSuperBoost ? 0 : superBoostMove.nonCommitPenalty * fuelScale;
  player.fuel = Math.max(0, player.fuel - travelCost - turnCost - commitPenalty);
}

function tryLaunchBreak(
  state: GameState,
  playerId: PlayerId,
  playerInput: PlayerFrameInput,
  combatBoostStepState: CombatBoostStepState,
  observer?: SimulationStepObserver,
): boolean {
  const player = state.players[playerId];
  if (state.winner || !playerInput.breakLaunch || player.helpless <= 0 || player.launchBreaks <= 0) {
    return false;
  }

  const breakMove = getCharacterMoves(state, player).break;
  const opponent = state.players[OPPONENT_BY_ID[playerId]];
  const preResetDistance = distanceVec2(player.pos, opponent.pos);
  player.launchBreaks -= 1;
  player.helpless = 0;
  player.breakFlash = BREAK_FLASH_SECONDS;
  setStunned(state, player, framesToSeconds(breakMove.recoveryFrames));
  player.vel.x *= breakMove.velocityRetain;
  player.vel.y *= breakMove.velocityRetain;
  if (player.lastLaunchedBy) {
    const attacker = state.players[player.lastLaunchedBy];
    resetChain(attacker);
    applyDefensiveReset(state, player, attacker, state.tuning.launchBreakResetMultiplier);
    player.lastLaunchedBy = null;
  }
  observer?.onControlReturnReset?.({
    playerId,
    kind: 'launch_break',
    preResetDistance,
    postResetDistance: distanceVec2(player.pos, opponent.pos),
  });
  recordAcceptedActionStart(state, playerId, 'launch_break', observer);
  armCombatBoostLock(state, player, combatBoostStepState);
  return true;
}

function advanceCommittedSpecial(
  state: GameState,
  playerId: PlayerId,
  dt: number,
): void {
  const player = state.players[playerId];
  const target = state.players[OPPONENT_BY_ID[playerId]];
  advanceSpecialAttempt(state, player, target, dt);
}

function advanceCommittedLaunch(
  state: GameState,
  frameInput: FrameInput,
  playerId: PlayerId,
  targetFrameStart: LaunchAttemptFrameState,
  dt: number,
  observer?: SimulationStepObserver,
): void {
  const player = state.players[playerId];
  const target = state.players[OPPONENT_BY_ID[playerId]];
  const targetInput = playerId === 'P1' ? frameInput.p2 : frameInput.p1;
  advanceLaunchAttempt(state, player, target, targetInput, targetFrameStart, dt, observer);
}

function advanceCommittedDunk(
  state: GameState,
  playerId: PlayerId,
  dt: number,
): void {
  const player = state.players[playerId];
  const target = state.players[OPPONENT_BY_ID[playerId]];
  advanceDunkAttempt(state, player, target, dt);
}

function movement(
  state: GameState,
  playerId: PlayerId,
  playerInput: PlayerFrameInput,
  dt: number,
  combatBoostStepState: CombatBoostStepState,
  observer?: SimulationStepObserver,
): void {
  const tuning = state.tuning;
  const player = state.players[playerId];
  const playerStats = getCharacterStats(state, player);
  const playerMoves = getCharacterMoves(state, player);
  const target = state.players[OPPONENT_BY_ID[playerId]];

  // Gone into a Void Step, a fighter has no say until it reappears.
  if (player.recovering > 0 || player.stunned > 0 || player.helpless > 0 || state.winner || inVoid(state, player)) {
    finishCommittedBoost(player, true);
    finishSuperBoost(state, player);
    return;
  }

  if (playerInput.special) {
    if (startSpecialAttempt(state, player, target, playerInput)) {
      player.didCommitAttackDuringSuperBoost ||= player.superBoost > 0;
      recordAcceptedActionStart(state, playerId, 'special', observer);
      armCombatBoostLock(state, player, combatBoostStepState);
      if (player.specialStartup <= 0 && player.specialActive > 0 && !player.specialDidResolve) {
        advanceSpecialAttempt(state, player, target, 0);
      }
    }
  }
  if (playerInput.launch && startLaunchAttempt(state, player)) {
    player.didCommitAttackDuringSuperBoost ||= player.superBoost > 0;
    recordAcceptedActionStart(state, playerId, 'launch', observer);
    armCombatBoostLock(state, player, combatBoostStepState);
  }
  if (playerInput.dunk && startDunkAttempt(state, player)) {
    player.didCommitAttackDuringSuperBoost ||= player.superBoost > 0;
    recordAcceptedActionStart(state, playerId, 'dunk', observer);
    armCombatBoostLock(state, player, combatBoostStepState);
  }
  // A block special's guard roots him while it rises and holds (Guard Bastion): movement
  // slows and boosting is held off, so an opponent can boost round it.
  const blockMove = playerMoves.special.block;
  const guardRooted = blockMove !== undefined
    && blockMove.moveMultiplier < 1
    && (guardUp(player) || (playerMoves.special.behaviorId === 'special.block_guard.v1' && player.specialStartup > 0));
  const guardMoveMultiplier = guardRooted ? blockMove.moveMultiplier : 1;
  const actionRecoveryControlMultiplier = player.endLag > 0
    ? tuning.actionRecoveryControlMultiplier
    : 1;
  const boostHeld = playerInput.boost && !guardRooted && player.superBoost <= 0 && (
    playerMoves.boost.holdFuelPerSecond <= 0 || player.fuel > 0
  ) && actionRecoveryControlMultiplier > 0 && (
    tuning.combatBoostReacquireDelaySeconds <= 0
    || player.combatBoostLockRemaining <= 0
  );
  if (boostHeld && !player.boostActive) {
    if (startCommittedBoost(state, player, target, playerInput)) {
      recordAcceptedActionStart(state, playerId, 'boost', observer);
    }
  } else if (!boostHeld) {
    finishCommittedBoost(player);
  }
  if (player.boostActive) {
    player.boostHeldTime += dt;
    applyBoostHold(
      player,
      tuning.boostHoldSpeed
      * playerStats.boostSpeedMultiplier
      * playerMoves.boost.holdSpeedMultiplier,
      tuning.ordinaryBoostAccelerationSeconds,
      actionRecoveryControlMultiplier,
    );
    if (playerMoves.boost.holdFuelPerSecond > 0) {
      player.fuel = Math.max(0, player.fuel - dt * playerMoves.boost.holdFuelPerSecond);
    }
  }
  if (playerInput.superBoost && !guardRooted) {
    finishCommittedBoost(player, true);
    if (player.superBoost <= 0) {
      if (startSuperBoost(state, player, playerInput)) {
        recordAcceptedActionStart(state, playerId, 'super_boost', observer);
      }
    }
  } else if (player.superBoost > 0) {
    // Minimum-commit dash: once started, super boost carries the player at
    // least superBoostMinDistance before a release can end it (0 = off).
    const superBoostMinDistance = tuning.superBoostMinDistance
      * playerMoves.superBoost.minDistanceMultiplier;
    if (player.superDistance >= superBoostMinDistance) {
      finishSuperBoost(state, player);
    }
  }

  const moveInputLengthSq = playerInput.moveX * playerInput.moveX + playerInput.moveY * playerInput.moveY;

  if (moveInputLengthSq > 0 && !boostHeld) {
    const moveDir = normalise(playerInput.moveX, playerInput.moveY);
    player.vel.x += moveDir.x * tuning.playerMoveAccel * playerStats.moveAccelMultiplier
      * actionRecoveryControlMultiplier * guardMoveMultiplier * dt;
    player.vel.y += moveDir.y * tuning.playerMoveAccel * playerStats.moveAccelMultiplier
      * actionRecoveryControlMultiplier * guardMoveMultiplier * dt;
    player.fuel = Math.max(0, player.fuel - dt * playerMoves.movement.fuelPerSecond);
  } else if (!boostHeld && player.superBoost <= 0) {
    // Extra controllable braking reduces slide when movement input is released.
    const controllableBrake = lerp(1, 0.86, actionRecoveryControlMultiplier);
    player.vel.x *= controllableBrake;
    player.vel.y *= controllableBrake;
  }

  if (player.superBoost > 0) {
    const superBoostMove = playerMoves.superBoost;
    player.superTime += dt;

    const desired = moveInputLengthSq > 0
      ? normalise(playerInput.moveX, playerInput.moveY)
      : { x: player.superDir.x, y: player.superDir.y };

    const turn = 1 - clamp(player.superDir.x * desired.x + player.superDir.y * desired.y, -1, 1);
    player.superTurnPenalty += turn * dt * 3 * superBoostMove.turnPenaltyGainMultiplier;

    const steerLerp = clamp(
      tuning.superBoostSteerLerp
        * superBoostMove.steerLerpMultiplier
        * actionRecoveryControlMultiplier,
      0,
      1,
    );
    const lerpedX = lerp(player.superDir.x, desired.x, steerLerp);
    const lerpedY = lerp(player.superDir.y, desired.y, steerLerp);
    player.superDir = normalise(lerpedX, lerpedY);

    const superSpeed = tuning.superBoostHoldSpeed
      * playerStats.superBoostSpeedMultiplier
      * superBoostMove.holdSpeedMultiplier;
    const stepX = player.superDir.x * superSpeed;
    const stepY = player.superDir.y * superSpeed;
    const velocityBlend = clamp(
      tuning.superBoostVelocityBlend
        * superBoostMove.velocityBlendMultiplier
        * actionRecoveryControlMultiplier,
      0,
      1,
    );
    player.vel.x = lerp(player.vel.x, stepX, velocityBlend);
    player.vel.y = lerp(player.vel.y, stepY, velocityBlend);
    player.superDistance += Math.hypot(stepX, stepY) * dt;
  }

  applyDunkStartupPursuit(state, player, target, dt);
}

function canTravelThroughBoundary(player: PlayerState): boolean {
  return player.helpless > 0 || player.superBoost > 0;
}

function clampToArena(player: PlayerState, dir: Vec2): void {
  const safeRadius = ARENA_RADIUS - 0.01;
  player.pos.x = dir.x * safeRadius;
  player.pos.y = dir.y * safeRadius;

  const outwardSpeed = player.vel.x * dir.x + player.vel.y * dir.y;
  if (outwardSpeed > 0) {
    player.vel.x -= dir.x * outwardSpeed;
    player.vel.y -= dir.y * outwardSpeed;
  }
}

// Experimental well hazard — every knob defaults to 0/off; enabled via the
// well_hazard_v1 balance profile (see docs/WELL_HAZARD_EXPERIMENT.md).
// The corona drains fuel from fighters in control without touching steering;
// the core swallows helpless fighters, resolving through the existing dunk
// finish so a zero-fuel capture wins the round and a fuelled one costs the
// standard recovery.
function applyWellHazard(state: GameState, player: PlayerState, dt: number): void {
  const tuning = state.tuning;
  const coronaActive = tuning.wellCoronaRadius > 0 && tuning.wellCoronaDrainPerSecond > 0;
  const coreActive = tuning.wellCoreRadius > 0;
  if (!coronaActive && !coreActive) {
    return;
  }
  const centerDistance = Math.hypot(player.pos.x, player.pos.y);
  if (
    coronaActive
    && player.helpless <= 0
    && player.stunned <= 0
    && player.recovering <= 0
    && centerDistance < tuning.wellCoronaRadius
  ) {
    player.fuel = Math.max(0, player.fuel - dt * tuning.wellCoronaDrainPerSecond);
  }
  if (
    coreActive
    && !state.winner
    && player.helpless > 0
    && player.recovering <= 0
    && centerDistance < tuning.wellCoreRadius
  ) {
    const launcherId = player.lastLaunchedBy;
    if (launcherId) {
      player.dunkFlash = DUNK_FLASH_SECONDS;
      startDunkRecovery(state, state.players[launcherId], player);
      holdDunker(state, state.players[launcherId], player);
    }
  }
}

function handleArenaBoundary(player: PlayerState): void {
  const radius = Math.hypot(player.pos.x, player.pos.y);
  if (radius <= ARENA_RADIUS) {
    return;
  }

  const dir = normalise(player.pos.x, player.pos.y);

  if (!canTravelThroughBoundary(player)) {
    clampToArena(player, dir);
    return;
  }

  if (radius > ARENA_WRAP_RADIUS) {
    player.pos.x = -dir.x * (ARENA_RADIUS - 1);
    player.pos.y = -dir.y * (ARENA_RADIUS - 1);
    if (player.helpless <= 0) {
      player.fuel = Math.max(0, player.fuel - 10);
    }
  }
}

function updatePlayer(state: GameState, playerId: PlayerId, dt: number): PlayerId | null {
  const player = state.players[playerId];
  const tuning = state.tuning;
  const previousHelpless = player.helpless;
  const wasRecovering = player.recovering > 0;
  const wasWithoutControl = player.helpless > 0 || player.stunned > 0 || player.recovering > 0;
  const combatBoostLockPaused = hasAttackCommitment(player)
    || player.parry > 0
    || player.endLag > 0
    || wasWithoutControl;
  const hadPostControlCounterWindow = player.postControlCounterWindow > 0;

  if (player.recovering > 0) {
    player.recovering = decrementSimulationTimer(player.recovering, dt);
  }

  player.stunned = decrementSimulationTimer(player.stunned, dt);
  const helplessBeforeRelease = player.helpless;
  player.helpless = decrementSimulationTimer(player.helpless, dt);
  player.parry = decrementSimulationTimer(player.parry, dt);
  if (player.parry <= 0) dropGuard(player);
  player.parryFlash = Math.max(0, player.parryFlash - dt);
  player.launchFlash = Math.max(0, player.launchFlash - dt);
  player.specialFlash = Math.max(0, player.specialFlash - dt);
  player.breakFlash = Math.max(0, player.breakFlash - dt);
  player.dunkFlash = Math.max(0, player.dunkFlash - dt);
  player.endLag = decrementSimulationTimer(player.endLag, dt);
  if (hadPostControlCounterWindow) {
    player.postControlCounterWindow = decrementSimulationTimer(player.postControlCounterWindow, dt);
    if (player.postControlCounterWindow <= 0) {
      player.postControlCounterOpponentLaunchSerialAtReturn = 0;
    }
  }

  player.cool.special = decrementSimulationTimer(player.cool.special, dt);
  player.cool.launch = decrementSimulationTimer(player.cool.launch, dt);
  player.cool.dunk = decrementSimulationTimer(player.cool.dunk, dt);
  player.cool.boost = decrementSimulationTimer(player.cool.boost, dt);
  if (tuning.combatBoostReacquireDelaySeconds <= 0) {
    player.combatBoostLockRemaining = 0;
  } else if (!combatBoostLockPaused) {
    player.combatBoostLockRemaining = decrementSimulationTimer(player.combatBoostLockRemaining, dt);
  }

  if (player.helpless > 0 || player.recovering > 0 || player.stunned > 0) {
    clearBoostState(player);
  }

  if (player.helpless > 0) {
    const helplessSpeed = Math.hypot(player.vel.x, player.vel.y);
    const releaseSpeed = resolveHelplessReleaseSpeed(player, state);
    if (helplessSpeed <= releaseSpeed) {
      player.helpless = 0;
    }
  }
  // A launch that runs its course (momentum spent or timed out, not broken or dunked)
  // leaves a short stagger before control returns, so a chase can still end in a dunk.
  if (helplessBeforeRelease > 0 && player.helpless <= 0 && player.recovering <= 0 && tuning.launchReleaseStaggerSeconds > 0) {
    player.stunned = Math.max(player.stunned, tuning.launchReleaseStaggerSeconds);
  }

  if (player.helpless > 0 && tuning.wellHelplessPull > 0) {
    const pullDir = normalise(-player.pos.x, -player.pos.y);
    player.vel.x += pullDir.x * tuning.wellHelplessPull * dt;
    player.vel.y += pullDir.y * tuning.wellHelplessPull * dt;
  }

  if (player.chain > 0) {
    player.chainTimer = decrementSimulationTimer(player.chainTimer, dt);
    if (player.chainTimer <= 0) {
      resetChain(player);
    }
  }

  if (player.fuel <= 0) {
    player.vel.x *= 0.992;
    player.vel.y *= 0.992;
  }

  if (wasRecovering) {
    const recoverRatio = player.recoveryDuration > 0
      ? player.recovering / player.recoveryDuration
      : 0;
    const recoverSpeed = tuning.dunkRecoveryMoveSpeed * (0.55 + 0.45 * recoverRatio);
    player.vel.x = player.recoveryDir.x * recoverSpeed;
    player.vel.y = player.recoveryDir.y * recoverSpeed;
    player.pos.x += player.vel.x * dt;
    player.pos.y += player.vel.y * dt;
    player.vel.x *= 0.98;
    player.vel.y *= 0.98;
  } else {
    player.pos.x += player.vel.x * dt;
    player.pos.y += player.vel.y * dt;
    const velocityDamping = player.helpless > 0 ? tuning.helplessVelocityDamping : tuning.playerVelocityDamping;
    player.vel.x *= velocityDamping;
    player.vel.y *= velocityDamping;
  }

  handleArenaBoundary(player);
  applyWellHazard(state, player, dt);

  if (wasRecovering && player.recovering <= 0) {
    player.recoveryDuration = 0;
    player.recoveryDir = { x: 0, y: 0 };
    player.vel.x *= 0.35;
    player.vel.y *= 0.35;
  }

  const hasControl = player.helpless <= 0 && player.stunned <= 0 && player.recovering <= 0;
  if (
    tuning.postControlCounterLaunchClashGraceSeconds > 0
    && player.postControlCounterPending
    && wasWithoutControl
    && hasControl
  ) {
    player.postControlCounterPending = false;
    player.postControlCounterWindow = POST_CONTROL_COUNTER_ACTION_WINDOW_SECONDS;
    player.postControlCounterOpponentLaunchSerialAtReturn =
      state.players[OPPONENT_BY_ID[playerId]].launchAttemptSerial;
  }

  return previousHelpless > 0 && player.helpless <= 0
    ? player.lastLaunchedBy
    : null;
}

function resolveCloseRangeSeparation(state: GameState): void {
  const p1 = state.players.P1;
  const p2 = state.players.P2;
  if (state.winner || p1.recovering > 0 || p2.recovering > 0) {
    return;
  }
  if (p1.helpless > 0 || p2.helpless > 0 || inVoid(state, p1) || inVoid(state, p2)) {
    return;
  }
  const p1InCommit = p1.parryStartup > 0 || p1.parry > 0
    || p1.launchStartup > 0
    || p1.launchActive > 0
    || p1.dunkStartup > 0
    || p1.dunkActive > 0
    || p1.specialStartup > 0
    || p1.specialActive > 0;
  const p2InCommit = p2.parryStartup > 0 || p2.parry > 0
    || p2.launchStartup > 0
    || p2.launchActive > 0
    || p2.dunkStartup > 0
    || p2.dunkActive > 0
    || p2.specialStartup > 0
    || p2.specialActive > 0;
  const responseMultiplier = p1InCommit || p2InCommit
    ? state.tuning.closeRangeCommitSeparationMultiplier
    : 1;
  if (responseMultiplier <= 0) {
    return;
  }

  const dx = p2.pos.x - p1.pos.x;
  const dy = p2.pos.y - p1.pos.y;
  const distance = Math.hypot(dx, dy);
  const minimumDistance = p1.radius
    + p2.radius
    + state.tuning.closeRangeSeparationPadding * responseMultiplier;
  if (distance >= minimumDistance) {
    return;
  }

  const dir = distance > 0.001 ? { x: dx / distance, y: dy / distance } : { x: 1, y: 0 };
  const overlap = minimumDistance - distance;
  const separation = overlap * 0.5;

  p1.pos.x -= dir.x * separation;
  p1.pos.y -= dir.y * separation;
  p2.pos.x += dir.x * separation;
  p2.pos.y += dir.y * separation;

  const impulse = (state.tuning.closeRangeSeparationImpulse + overlap * 2.2) * responseMultiplier;
  p1.vel.x -= dir.x * impulse;
  p1.vel.y -= dir.y * impulse;
  p2.vel.x += dir.x * impulse;
  p2.vel.y += dir.y * impulse;
}

function applyDefensiveReset(
  state: GameState,
  defender: PlayerState,
  attacker: PlayerState,
  multiplier = 1,
): void {
  const minimumDistance = state.tuning.defensiveResetDistance * multiplier;
  const impulse = state.tuning.defensiveResetImpulse * multiplier;
  if (minimumDistance <= 0 && impulse <= 0) {
    return;
  }

  const dx = attacker.pos.x - defender.pos.x;
  const dy = attacker.pos.y - defender.pos.y;
  const distance = Math.hypot(dx, dy);
  const fallbackDirection = defender.id === 'P1' ? { x: 1, y: 0 } : { x: -1, y: 0 };
  const dir = distance > 0.001 ? { x: dx / distance, y: dy / distance } : fallbackDirection;

  if (minimumDistance > 0 && distance < minimumDistance) {
    const midpointX = (defender.pos.x + attacker.pos.x) * 0.5;
    const midpointY = (defender.pos.y + attacker.pos.y) * 0.5;
    defender.pos.x = midpointX - dir.x * minimumDistance * 0.5;
    defender.pos.y = midpointY - dir.y * minimumDistance * 0.5;
    attacker.pos.x = midpointX + dir.x * minimumDistance * 0.5;
    attacker.pos.y = midpointY + dir.y * minimumDistance * 0.5;
  }

  defender.vel.x -= dir.x * impulse;
  defender.vel.y -= dir.y * impulse;
  attacker.vel.x += dir.x * impulse;
  attacker.vel.y += dir.y * impulse;
}

function resolveNaturalControlReturns(
  state: GameState,
  launchedBy: PlayersById<PlayerId | null>,
  observer?: SimulationStepObserver,
): void {
  const globalMultiplier = state.tuning.naturalRecoveryResetMultiplier;
  let resetApplied = false;
  const returningPlayers = (['P1', 'P2'] as const).flatMap((playerId) => {
    const attackerId = launchedBy[playerId];
    return attackerId
      ? [{
          playerId,
          preResetDistance: distanceVec2(
            state.players[playerId].pos,
            state.players[attackerId].pos,
          ),
        }]
      : [];
  });

  for (const playerId of ['P1', 'P2'] as const) {
    const attackerId = launchedBy[playerId];
    if (!attackerId) {
      continue;
    }

    const defender = state.players[playerId];
    const attacker = state.players[attackerId];
    const characterMultiplier = getCharacterStats(state, defender).naturalRecoveryResetMultiplier;
    const multiplier = globalMultiplier * characterMultiplier;
    const minimumDistance = state.tuning.defensiveResetDistance * multiplier;
    resetChain(attacker);

    if (
      !resetApplied
      && minimumDistance > 0
      && defender.fuel >= defender.maxFuel * 0.2
      && distanceVec2(defender.pos, attacker.pos) < minimumDistance
    ) {
      applyDefensiveReset(state, defender, attacker, multiplier);
      resetApplied = true;
    }

    defender.lastLaunchedBy = null;
  }
  for (const returned of returningPlayers) {
    observer?.onControlReturnReset?.({
      playerId: returned.playerId,
      kind: 'natural',
      preResetDistance: returned.preResetDistance,
      postResetDistance: distanceVec2(
        state.players[returned.playerId].pos,
        state.players[OPPONENT_BY_ID[returned.playerId]].pos,
      ),
    });
  }
}

function updateProjectiles(state: GameState, dt: number): void {
  for (let i = state.projectiles.length - 1; i >= 0; i -= 1) {
    const projectile = state.projectiles[i];
    projectile.life = decrementSimulationTimer(projectile.life, dt);
    projectile.pos.x += projectile.vel.x * dt;
    projectile.pos.y += projectile.vel.y * dt;

    const target = state.players[OPPONENT_BY_ID[projectile.ownerId]];
    // A parry lets a projectile pass; a guard only from the front it faces (from where the
    // projectile is), and one from outside its arc breaks it. A fighter climbing out of
    // the Well after a dunk is skipped, as the Reel skips it.
    if (
      distanceVec2(projectile.pos, target.pos) < target.radius + projectile.hitRadius
      && target.recovering <= 0
      && !inVoid(state, target)
      && !defenceHolds(state, target, projectile)
    ) {
      setStunned(state, target, projectile.stunSeconds);
      if (target.helpless <= 0) {
        target.fuel = Math.max(0, target.fuel - projectile.fuelDamage);
      }
      projectile.life = 0;
    }

    if (Math.hypot(projectile.pos.x, projectile.pos.y) > PROJECTILE_CULL_RADIUS) {
      projectile.life = 0;
    }

    if (projectile.life <= 0) {
      state.projectiles.splice(i, 1);
    }
  }
}

export function step(
  state: GameState,
  input: FrameInput,
  dt: number,
  observer?: SimulationStepObserver,
): GameState {
  state.gameTime += dt;

  if (!state.winner) {
    const combatBoostStepState: PlayersById<CombatBoostStepState> = {
      P1: { cancelledActiveBoost: false },
      P2: { cancelledActiveBoost: false },
    };
    advanceParryStartup(state, state.players.P1, dt);
    advanceParryStartup(state, state.players.P2, dt);
    startParryAttempt(state, 'P1', input.p1, combatBoostStepState.P1, observer);
    startParryAttempt(state, 'P2', input.p2, combatBoostStepState.P2, observer);
    const launchFrameStart: PlayersById<LaunchAttemptFrameState> = {
      P1: {
        startup: state.players.P1.launchStartup,
        active: state.players.P1.launchActive,
      },
      P2: {
        startup: state.players.P2.launchStartup,
        active: state.players.P2.launchActive,
      },
    };
    const p1BrokeLaunch = tryLaunchBreak(
      state,
      'P1',
      input.p1,
      combatBoostStepState.P1,
      observer,
    );
    const p2BrokeLaunch = tryLaunchBreak(
      state,
      'P2',
      input.p2,
      combatBoostStepState.P2,
      observer,
    );
    const brokeLaunch: PlayersById<boolean> = { P1: p1BrokeLaunch, P2: p2BrokeLaunch };
    // A reel that catches resolves first in the same way, so the fighter it catches drops
    // its own special from either seat; two that would catch each other at once tangle,
    // and both miss.
    const p1Reels = !p1BrokeLaunch && reelResolvesNow(state, state.players.P1)
      && reelCatches(state, state.players.P1, state.players.P2);
    const p2Reels = !p2BrokeLaunch && reelResolvesNow(state, state.players.P2)
      && reelCatches(state, state.players.P2, state.players.P1);
    if (p1Reels && p2Reels) {
      state.players.P1.specialDidResolve = true;
      state.players.P2.specialDidResolve = true;
    }
    // Two Void Steps that would go on the same frame tangle in the same way, and both miss.
    if (
      !p1BrokeLaunch && !p2BrokeLaunch
      && voidStepResolvesNow(state, state.players.P1) && voidStepReaches(state, state.players.P1, state.players.P2)
      && voidStepResolvesNow(state, state.players.P2) && voidStepReaches(state, state.players.P2, state.players.P1)
    ) {
      state.players.P1.specialDidResolve = true;
      state.players.P2.specialDidResolve = true;
    }
    for (const id of p2Reels && !p1Reels ? (['P2', 'P1'] as const) : (['P1', 'P2'] as const)) {
      if (!brokeLaunch[id]) {
        advanceCommittedSpecial(state, id, dt);
      }
    }
    // The launch that lands resolves first, so the fighter it launches drops its own attempt
    // the same way from either seat; fighters' reaches differ, so only one may land.
    const p2LandsAlone = launchConnectsNow(state, state.players.P2, state.players.P1)
      && !launchConnectsNow(state, state.players.P1, state.players.P2);
    for (const id of p2LandsAlone ? (['P2', 'P1'] as const) : (['P1', 'P2'] as const)) {
      if (!brokeLaunch[id]) {
        advanceCommittedLaunch(state, input, id, launchFrameStart[OPPONENT_BY_ID[id]], dt, observer);
      }
    }
    if (!p1BrokeLaunch) {
      advanceCommittedDunk(state, 'P1', dt);
    }
    if (!p2BrokeLaunch) {
      advanceCommittedDunk(state, 'P2', dt);
    }
    if (!p1BrokeLaunch) {
      movement(state, 'P1', input.p1, dt, combatBoostStepState.P1, observer);
    }
    if (!p2BrokeLaunch) {
      movement(state, 'P2', input.p2, dt, combatBoostStepState.P2, observer);
    }
    emitCombatBoostLockFrame(state, 'P1', input.p1, combatBoostStepState.P1, observer);
    emitCombatBoostLockFrame(state, 'P2', input.p2, combatBoostStepState.P2, observer);
  }

  const naturalControlReturns: PlayersById<PlayerId | null> = {
    P1: updatePlayer(state, 'P1', dt),
    P2: updatePlayer(state, 'P2', dt),
  };
  resolveNaturalControlReturns(state, naturalControlReturns, observer);
  resolveCloseRangeSeparation(state);
  updateProjectiles(state, dt);

  // Well captures happen after movement; settle both fighters even on that exit.
  if (state.winner) {
    finishSuperBoost(state, state.players.P1);
    finishSuperBoost(state, state.players.P2);
  }

  return state;
}

function getStatusText(state: GameState): string {
  if (state.winner) {
    return `${state.winner} executed the Rite-ending Dunk!`;
  }
  if (state.players.P1.helpless > 0 || state.players.P2.helpless > 0) {
    return STATUS_TEXT.launch;
  }
  return STATUS_TEXT.neutral;
}

function getPlayerPresentationState(player: PlayerState): {
  presentationAction: PlayerPresentationAction;
  presentationPhase: PlayerPresentationPhase;
} {
  if (player.recovering > 0) {
    return { presentationAction: 'recover', presentationPhase: 'recovery' };
  }
  if (player.helpless > 0) {
    return { presentationAction: 'helpless', presentationPhase: 'sustain' };
  }
  if (player.dunkStartup > 0) {
    return { presentationAction: 'dunk', presentationPhase: 'startup' };
  }
  if (player.dunkActive > 0) {
    return { presentationAction: 'dunk', presentationPhase: 'active' };
  }
  if (player.launchStartup > 0) {
    return { presentationAction: 'launch', presentationPhase: 'startup' };
  }
  if (player.launchActive > 0) {
    return { presentationAction: 'launch', presentationPhase: 'active' };
  }
  if (player.specialStartup > 0) {
    return { presentationAction: 'special', presentationPhase: 'startup' };
  }
  if (player.specialActive > 0) {
    return { presentationAction: 'special', presentationPhase: 'active' };
  }
  if (player.parry > 0) {
    return { presentationAction: 'parry', presentationPhase: 'active' };
  }
  if (player.parryStartup > 0) {
    return { presentationAction: 'parry', presentationPhase: 'startup' };
  }
  if (player.breakFlash > 0) {
    return { presentationAction: 'break', presentationPhase: 'active' };
  }
  if (player.endLag > 0) {
    return { presentationAction: 'attack_recovery', presentationPhase: 'recovery' };
  }
  if (player.superBoost > 0 || player.boostActive) {
    return { presentationAction: 'boost', presentationPhase: 'sustain' };
  }
  return { presentationAction: 'idle', presentationPhase: 'none' };
}

function getPlayerPresentation(state: GameState, player: PlayerState) {
  const presentation = getPlayerPresentationState(player);
  const moves = getCharacterMoves(state, player);
  let elapsed: number | undefined;
  const { presentationAction: action, presentationPhase: phase } = presentation;
  if (action === 'launch' || action === 'dunk') {
    elapsed = phase === 'startup'
      ? framesToSeconds(moves[action].startupFrames) - player[`${action}Startup`]
      : framesToSeconds(moves[action].activeFrames) - player[`${action}Active`];
  } else if (action === 'special') {
    elapsed = phase === 'startup'
      ? framesToSeconds(moves.special.timing.startupFrames) - player.specialStartup
      : framesToSeconds(moves.special.timing.activeFrames) - player.specialActive;
  } else if (action === 'parry') {
    if (phase === 'startup') {
      elapsed = framesToSeconds(moves.parry.startupFrames) - player.parryStartup;
    } else if (!moves.special.block) {
      elapsed = framesToSeconds(moves.parry.activeFrames) - player.parry;
    }
  } else if (action === 'recover') {
    elapsed = player.recoveryDuration - player.recovering;
  } else if (action === 'break') {
    elapsed = BREAK_FLASH_SECONDS - player.breakFlash;
  } else if (action === 'helpless') {
    elapsed = state.tuning.launchHelplessSeconds
      * getCharacterStats(state, player).launchDurationTakenMultiplier - player.helpless;
  } else if (action === 'boost') {
    elapsed = player.superBoost > 0 ? player.superTime : player.boostHeldTime;
  }
  // End-lag and block guard do not retain their originating phase duration.
  return elapsed === undefined
    ? presentation
    : { ...presentation, presentationElapsedSeconds: Math.max(0, elapsed) };
}

function guardPresentation(player: PlayerState): { guardDir?: Vec2 } {
  return guardUp(player) ? { guardDir: cloneVec2(player.guardDir!) } : {};
}

function reelPresentation(state: GameState, player: PlayerState): Pick<PlayerRenderSnapshot, 'reel'> {
  if (
    getCharacterMoves(state, player).special.behaviorId !== 'special.reel_grab.v1'
    || (player.specialStartup <= 0 && player.specialActive <= 0)
  ) {
    return {};
  }
  return { reel: { dir: cloneVec2(player.specialDir), caught: player.specialDidConnect ?? false } };
}

function voidStepPresentation(state: GameState, player: PlayerState): Pick<PlayerRenderSnapshot, 'voidStep'> {
  if (getCharacterMoves(state, player).special.behaviorId !== VOID_STEP_BEHAVIOR_ID) {
    return {};
  }
  if (player.specialStartup > 0) {
    return { voidStep: { phase: 'tell', dir: cloneVec2(player.specialDir) } };
  }
  if (inVoid(state, player)) {
    return { voidStep: { phase: 'void', dir: cloneVec2(player.specialDir) } };
  }
  if (voidStepArriving(state, player)) {
    return { voidStep: { phase: 'arrive', dir: cloneVec2(player.specialDir) } };
  }
  return {};
}

export function getRenderSnapshot(state: GameState): RenderSnapshot {
  const p1RecoveryProgress = state.players.P1.recovering > 0 && state.players.P1.recoveryDuration > 0
    ? 1 - (state.players.P1.recovering / state.players.P1.recoveryDuration)
    : 0;
  const p2RecoveryProgress = state.players.P2.recovering > 0 && state.players.P2.recoveryDuration > 0
    ? 1 - (state.players.P2.recovering / state.players.P2.recoveryDuration)
    : 0;

  return {
    gameTime: state.gameTime,
    winner: state.winner,
    statusText: getStatusText(state),
    players: {
      P1: {
        id: 'P1',
        characterId: state.players.P1.characterId,
        pos: { x: state.players.P1.pos.x, y: state.players.P1.pos.y },
        maxFuel: state.players.P1.maxFuel,
        fuel: state.players.P1.fuel,
        launchBreaks: state.players.P1.launchBreaks,
        boostActive: state.players.P1.boostActive,
        superBoost: state.players.P1.superBoost,
        helpless: state.players.P1.helpless,
        parry: state.players.P1.parry,
        launchFlash: state.players.P1.launchFlash,
        parryFlash: state.players.P1.parryFlash,
        specialFlash: state.players.P1.specialFlash,
        breakFlash: state.players.P1.breakFlash,
        dunkFlash: state.players.P1.dunkFlash,
        recovering: state.players.P1.recovering,
        recoveryProgress: p1RecoveryProgress,
        ...getPlayerPresentation(state, state.players.P1),
        ...guardPresentation(state.players.P1),
        ...reelPresentation(state, state.players.P1),
        ...voidStepPresentation(state, state.players.P1),
      },
      P2: {
        id: 'P2',
        characterId: state.players.P2.characterId,
        pos: { x: state.players.P2.pos.x, y: state.players.P2.pos.y },
        maxFuel: state.players.P2.maxFuel,
        fuel: state.players.P2.fuel,
        launchBreaks: state.players.P2.launchBreaks,
        boostActive: state.players.P2.boostActive,
        superBoost: state.players.P2.superBoost,
        helpless: state.players.P2.helpless,
        parry: state.players.P2.parry,
        launchFlash: state.players.P2.launchFlash,
        parryFlash: state.players.P2.parryFlash,
        specialFlash: state.players.P2.specialFlash,
        breakFlash: state.players.P2.breakFlash,
        dunkFlash: state.players.P2.dunkFlash,
        recovering: state.players.P2.recovering,
        recoveryProgress: p2RecoveryProgress,
        ...getPlayerPresentation(state, state.players.P2),
        ...guardPresentation(state.players.P2),
        ...reelPresentation(state, state.players.P2),
        ...voidStepPresentation(state, state.players.P2),
      },
    },
    projectiles: state.projectiles.map((projectile) => ({
      id: projectile.id,
      ownerId: projectile.ownerId,
      visualId: projectile.visualId,
      pos: { x: projectile.pos.x, y: projectile.pos.y },
    })),
  };
}
