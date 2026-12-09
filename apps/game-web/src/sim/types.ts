import type { CharacterId } from './characters';
import type { CharacterBalanceOverrides } from './characterBalance';

export type PlayerId = 'P1' | 'P2';

export interface PlayersById<T> {
  P1: T;
  P2: T;
}

export interface Vec2 {
  x: number;
  y: number;
}

export interface PlayerFrameInput {
  moveX: number;
  moveY: number;
  boost: boolean;
  superBoost: boolean;
  special: boolean;
  launch: boolean;
  dunk: boolean;
  parry: boolean;
  breakLaunch: boolean;
}

export interface FrameInput {
  p1: PlayerFrameInput;
  p2: PlayerFrameInput;
}

export interface Cooldowns {
  special: number;
  launch: number;
  dunk: number;
  boost: number;
}

export interface GameTuning {
  chainWindowSeconds: number;
  playerMoveAccel: number;
  playerVelocityDamping: number;
  actionRecoveryControlMultiplier: number;
  combatBoostReacquireDelaySeconds: number;
  committedLocomotionInputAuthority: number;
  helplessVelocityDamping: number;
  helplessReleaseSpeedRatio: number;
  /**
   * Seconds a launched fighter stays stunned after the launch's momentum runs out, before
   * control returns: a short punish window, so a chase can still end in a dunk.
   */
  launchReleaseStaggerSeconds: number;
  /** Share of max fuel a landed launch costs the launched fighter (the concept's launch fuel penalty). */
  launchFuelDamageFraction: number;
  boostHoldSpeed: number;
  ordinaryBoostAccelerationSeconds: number;
  superBoostHoldSpeed: number;
  superBoostSteerLerp: number;
  superBoostVelocityBlend: number;
  superBoostWaveAmplitude: number;
  superBoostFuelMultiplier: number;
  launchBasePower: number;
  launchChainBonus: number;
  launchInputInfluence: number;
  launchHelplessSeconds: number;
  startupClashGraceSeconds: number;
  postControlCounterLaunchClashGraceSeconds: number;
  launchClashSeparationPadding: number;
  launchClashRecoilMultiplier: number;
  closeRangeSeparationPadding: number;
  closeRangeSeparationImpulse: number;
  closeRangeCommitSeparationMultiplier: number;
  defensiveResetDistance: number;
  defensiveResetImpulse: number;
  launchBreakResetMultiplier: number;
  naturalRecoveryResetMultiplier: number;
  dunkRecoveryDurationSeconds: number;
  dunkRecoveryMoveSpeed: number;
  dunkRecoveryFuelFraction: number;
  /**
   * Share of the dunked fighter's recovery the dunker is held for afterwards, without
   * control; at 1 both come back together and the fight restarts from neutral.
   */
  dunkHitHoldShare: number;
  wellCoreRadius: number;
  wellCoronaRadius: number;
  wellCoronaDrainPerSecond: number;
  wellHelplessPull: number;
  launchMissingFuelPowerScale: number;
  superBoostMinDistance: number;
}

export interface GameRules {
  allowDunkWin: boolean;
}

export interface PlayerState {
  id: PlayerId;
  characterId: CharacterId;
  pos: Vec2;
  vel: Vec2;
  boostActive: boolean;
  boostDir: Vec2;
  boostHeldTime: number;
  combatBoostLockRemaining: number;
  radius: number;
  maxFuel: number;
  fuel: number;
  launchBreaks: number;
  stunned: number;
  helpless: number;
  parry: number;
  parryStartup: number;
  endLag: number;
  chain: number;
  chainTimer: number;
  superBoost: number;
  superDir: Vec2;
  superTime: number;
  superDistance: number;
  superTurnPenalty: number;
  didCommitAttackDuringSuperBoost: boolean;
  lastLaunchedBy: PlayerId | null;
  recovering: number;
  recoveryDuration: number;
  recoveryDir: Vec2;
  launchFlash: number;
  parryFlash: number;
  specialFlash: number;
  breakFlash: number;
  dunkFlash: number;
  launchStartup: number;
  launchActive: number;
  launchDidConnect: boolean;
  launchAttemptSerial: number;
  postControlCounterPending: boolean;
  postControlCounterWindow: number;
  postControlCounterOpponentLaunchSerialAtReturn: number;
  postControlCounterLaunchEligible: boolean;
  dunkStartup: number;
  dunkActive: number;
  dunkDidConnect: boolean;
  specialStartup: number;
  specialActive: number;
  specialDidResolve: boolean;
  specialDir: Vec2;
  /**
   * A ranged grab special (the Abyssal Reel) caught its target and is hauling it in, or a
   * Void Step found its target and went, until the special's active frames end. Older saved
   * states may lack it.
   */
  specialDidConnect?: boolean;
  /**
   * The way a block special's guard (Guard Bastion) faces, fixed as it rises; zero when no
   * such guard is up. Older saved states may lack it.
   */
  guardDir?: Vec2;
  cool: Cooldowns;
}

export interface ProjectileState {
  id: number;
  ownerId: PlayerId;
  pos: Vec2;
  vel: Vec2;
  life: number;
  hitRadius: number;
  stunSeconds: number;
  fuelDamage: number;
  visualId: string;
}

export interface GameState {
  loadout: PlayersById<CharacterId>;
  characterBalanceOverrides: CharacterBalanceOverrides;
  rules: GameRules;
  seed: number;
  rngState: number;
  players: PlayersById<PlayerState>;
  projectiles: ProjectileState[];
  winner: PlayerId | null;
  gameTime: number;
  nextProjectileId: number;
  tuning: GameTuning;
}

export type PlayerPresentationAction =
  | 'idle'
  | 'boost'
  | 'launch'
  | 'parry'
  | 'break'
  | 'special'
  | 'dunk'
  | 'helpless'
  | 'attack_recovery'
  | 'recover';

export type PlayerPresentationPhase = 'none' | 'startup' | 'active' | 'sustain' | 'recovery';

export interface PlayerRenderSnapshot {
  id: PlayerId;
  characterId: CharacterId;
  pos: Vec2;
  maxFuel: number;
  fuel: number;
  launchBreaks: number;
  boostActive: boolean;
  superBoost: number;
  helpless: number;
  parry: number;
  launchFlash: number;
  parryFlash: number;
  specialFlash: number;
  breakFlash: number;
  dunkFlash: number;
  recovering: number;
  recoveryProgress: number;
  presentationAction: PlayerPresentationAction;
  presentationPhase: PlayerPresentationPhase;
  presentationElapsedSeconds?: number;
  /**
   * Presentation only, never set by the simulation: how far (0..1) a fighter has fallen
   * into the well after losing the round (src/view/roundCeremony.ts).
   */
  wellFall?: number;
  /**
   * Presentation only, never set by the simulation: the fighter is completely at rest (the
   * round's countdown), so a rig with a rest pose holds it instead of its fighting stance.
   */
  atRest?: boolean;
  /** Where a block special's guard faces while it is up (Guard Bastion); absent otherwise. */
  guardDir?: Vec2;
  /**
   * A ranged grab special under way (the Abyssal Reel), through its startup and active
   * frames: the way its arms aim, and whether they caught and are hauling the opponent in.
   */
  reel?: { dir: Vec2; caught: boolean };
  /**
   * A Void Step under way (the Void Seer): its tell (startup), the void (gone: unseen and
   * untouchable, held behind the target) and its arrival behind the target. `dir` is the way
   * it went through the target, fixed as it vanished; zero during the tell.
   */
  voidStep?: { phase: 'tell' | 'void' | 'arrive'; dir: Vec2 };
}

export interface ProjectileRenderSnapshot {
  id: number;
  ownerId: PlayerId;
  visualId: string;
  pos: Vec2;
}

export interface RenderSnapshot {
  gameTime: number;
  winner: PlayerId | null;
  statusText: string;
  players: PlayersById<PlayerRenderSnapshot>;
  projectiles: ProjectileRenderSnapshot[];
  /**
   * Presentation only, never set by the simulation: seconds since a fighter was lost to
   * the well at the round's end, for the flash it leaves (src/view/wellPulse.ts).
   */
  wellPulseSeconds?: number;
}
