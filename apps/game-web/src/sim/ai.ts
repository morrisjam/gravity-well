import { resolveCharacterBalanceConfig } from './characterBalance';
import { canInterceptFinish, finishChaseInput } from './aiFinish';
import {
  estimateBoostBrakeTravel,
  forecastLaunchContact,
  forecastReelCatch,
  planLaunchIntercept,
  predictLaunchFlight,
  resolveAiNeutralGeometry,
  resolveNeutralPositioning,
} from './aiNeutral';
import { ARENA_RADIUS } from './constants';
import { fingerprintDeterministicValue } from './fingerprint';
import { cosDegrees, framesToSeconds, secondsToFrames, voidStepGone } from './moveData';
import { nextRngState, rngStateToUnitFloat, sanitiseSeed } from './rng';
import type { FrameInput, GameState, PlayerFrameInput, PlayerId, PlayerState } from './types';

export type AiDifficultyId = 'rookie' | 'cadet' | 'veteran' | 'ace';
/**
 * Facing a Void Step: frames before its arrival at which a fighter rolls to read it with a
 * parry, and the share of its whiff-read chance that reads it.
 */
const VOID_STEP_READ_LEAD_FRAMES = 2;
const VOID_STEP_READ_SHARE = 0.6;

export const AI_POLICY_REVISION = 'flow-v30';
export const AI_RECOVERY_POLICY_IDS = ['legacy', 'spacing', 'evasive'] as const;
export type AiRecoveryPolicyId = (typeof AI_RECOVERY_POLICY_IDS)[number];
export const DEFAULT_AI_RECOVERY_POLICY: AiRecoveryPolicyId = 'legacy';
export const AI_CLASH_POLICY_IDS = ['legacy', 'spacing'] as const;
export type AiClashPolicyId = (typeof AI_CLASH_POLICY_IDS)[number];
export const DEFAULT_AI_CLASH_POLICY: AiClashPolicyId = 'legacy';
export const AI_PURSUIT_POLICY_IDS = ['legacy', 'neutral_hold'] as const;
export type AiPursuitPolicyId = (typeof AI_PURSUIT_POLICY_IDS)[number];
export const DEFAULT_AI_PURSUIT_POLICY: AiPursuitPolicyId = 'legacy';

export const AI_BEHAVIOR_TUNING_SCHEMA_VERSION = 'gw.ai-behavior-tuning.v15';

const LEGACY_FINISH_PURSUIT_REACH_SCALE = 0.25;
const DEFAULT_FINISH_PURSUIT_REACH_SCALE = 0.7;
const POST_CONTROL_COUNTERSTEP_OPPORTUNITY_FRAMES = 60;
const POST_CONTROL_COUNTERSTEP_ACTIVE_FRAMES = 24;
const POST_CONTROL_FIRST_CHOICE_WINDOW_FRAMES = 60;

export interface AiBehaviorTuning {
  schemaVersion: typeof AI_BEHAVIOR_TUNING_SCHEMA_VERSION;
  engagementDistanceScale: number;
  neutralApproachScale: number;
  neutralBoostDistanceOffset: number;
  reactionDelayScale: number;
  postCommitmentDecisionScale: number;
  errorRateScale: number;
  riskAppetiteOffset: number;
  neutralHoldFrames: number;
  neutralHoldDistance: number;
  commitmentObserveFrames: number;
  commitmentPressFrames: number;
  commitmentResetFrames: number;
  opponentControlReturnObserveFrames: number;
  postClashSpacingFrames: number;
  postRecoverySpacingFrames: number;
  postControlSteeringFrames: number;
  postControlCounterstepScale: number;
  postControlChaseLockFrames: number;
  postControlRepeatDashWeightScale: number;
  postEventRetreatChanceOffset: number;
  postRecoverySuperBoostChance: number;
  postRecoveryDefenseFrames: number;
  postRecoveryDefensiveSpecialChance: number;
  postRecoveryThreatParryChance: number;
  committedLaunchGuardChance: number;
  /** @deprecated Retained for replay/draft compatibility; flow-v26 uses a timing forecast. */
  finishPursuitReachScale: number;
  repositionWeightScale: number;
  exchangeRepositionWeightScale: number;
  launchWeightScale: number;
  specialWeightScale: number;
  dunkWeightScale: number;
  parryWeightScale: number;
  launchBreakWeightScale: number;
}

const DEFAULT_AI_BEHAVIOR_TUNING: AiBehaviorTuning = {
  schemaVersion: AI_BEHAVIOR_TUNING_SCHEMA_VERSION,
  engagementDistanceScale: 1,
  neutralApproachScale: 1,
  neutralBoostDistanceOffset: 0,
  reactionDelayScale: 1,
  postCommitmentDecisionScale: 0,
  errorRateScale: 1,
  riskAppetiteOffset: 0,
  neutralHoldFrames: 0,
  neutralHoldDistance: 30,
  commitmentObserveFrames: 0,
  commitmentPressFrames: 0,
  commitmentResetFrames: 0,
  opponentControlReturnObserveFrames: 0,
  postClashSpacingFrames: 0,
  postRecoverySpacingFrames: 0,
  postControlSteeringFrames: 0,
  postControlCounterstepScale: 0,
  postControlChaseLockFrames: 0,
  postControlRepeatDashWeightScale: 1,
  postEventRetreatChanceOffset: 0,
  postRecoverySuperBoostChance: 0,
  postRecoveryDefenseFrames: 0,
  postRecoveryDefensiveSpecialChance: 0,
  postRecoveryThreatParryChance: 0,
  committedLaunchGuardChance: 0,
  finishPursuitReachScale: DEFAULT_FINISH_PURSUIT_REACH_SCALE,
  repositionWeightScale: 0,
  exchangeRepositionWeightScale: 0,
  launchWeightScale: 1,
  specialWeightScale: 1,
  dunkWeightScale: 1,
  parryWeightScale: 1,
  launchBreakWeightScale: 1,
};

function clamp(value: number, minimum: number, maximum: number): number {
  return Math.max(minimum, Math.min(maximum, value));
}

function finiteTuningValue(
  value: unknown,
  fallback: number,
  minimum: number,
  maximum: number,
): number {
  return typeof value === 'number' && Number.isFinite(value)
    ? clamp(value, minimum, maximum)
    : fallback;
}

export function createDefaultAiBehaviorTuning(): AiBehaviorTuning {
  return { ...DEFAULT_AI_BEHAVIOR_TUNING };
}

export function sanitiseAiBehaviorTuning(value: unknown): AiBehaviorTuning {
  const inputRecord = value && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {};
  const input = inputRecord as Partial<AiBehaviorTuning>;
  const finishPursuitReachFallback = inputRecord.schemaVersion === 'gw.ai-behavior-tuning.v5'
    || inputRecord.schemaVersion === 'gw.ai-behavior-tuning.v6'
    ? LEGACY_FINISH_PURSUIT_REACH_SCALE
    : DEFAULT_FINISH_PURSUIT_REACH_SCALE;
  return {
    schemaVersion: AI_BEHAVIOR_TUNING_SCHEMA_VERSION,
    engagementDistanceScale: finiteTuningValue(input.engagementDistanceScale, 1, 0.25, 3),
    neutralApproachScale: finiteTuningValue(input.neutralApproachScale, 1, 0, 2),
    neutralBoostDistanceOffset: finiteTuningValue(
      input.neutralBoostDistanceOffset,
      0,
      0,
      60,
    ),
    reactionDelayScale: finiteTuningValue(input.reactionDelayScale, 1, 0.25, 4),
    postCommitmentDecisionScale: finiteTuningValue(
      input.postCommitmentDecisionScale,
      0,
      0,
      4,
    ),
    errorRateScale: finiteTuningValue(input.errorRateScale, 1, 0, 4),
    riskAppetiteOffset: finiteTuningValue(input.riskAppetiteOffset, 0, -0.8, 0.8),
    neutralHoldFrames: Math.round(finiteTuningValue(input.neutralHoldFrames, 0, 0, 240)),
    neutralHoldDistance: finiteTuningValue(input.neutralHoldDistance, 30, 8, 80),
    commitmentObserveFrames: Math.round(
      finiteTuningValue(input.commitmentObserveFrames, 0, 0, 120),
    ),
    commitmentPressFrames: Math.round(
      finiteTuningValue(input.commitmentPressFrames, 0, 0, 180),
    ),
    commitmentResetFrames: Math.round(
      finiteTuningValue(input.commitmentResetFrames, 0, 0, 120),
    ),
    opponentControlReturnObserveFrames: Math.round(
      finiteTuningValue(input.opponentControlReturnObserveFrames, 0, 0, 120),
    ),
    postClashSpacingFrames: Math.round(
      finiteTuningValue(input.postClashSpacingFrames, 0, 0, 240),
    ),
    postRecoverySpacingFrames: Math.round(
      finiteTuningValue(input.postRecoverySpacingFrames, 0, 0, 240),
    ),
    postControlSteeringFrames: Math.round(
      finiteTuningValue(input.postControlSteeringFrames, 0, 0, 120),
    ),
    postControlCounterstepScale: finiteTuningValue(
      input.postControlCounterstepScale,
      0,
      0,
      1,
    ),
    postControlChaseLockFrames: Math.round(
      finiteTuningValue(input.postControlChaseLockFrames, 0, 0, 120),
    ),
    postControlRepeatDashWeightScale: finiteTuningValue(
      input.postControlRepeatDashWeightScale,
      1,
      0,
      1,
    ),
    postEventRetreatChanceOffset: finiteTuningValue(
      input.postEventRetreatChanceOffset,
      0,
      -1,
      1,
    ),
    postRecoverySuperBoostChance: finiteTuningValue(
      input.postRecoverySuperBoostChance,
      0,
      0,
      1,
    ),
    postRecoveryDefenseFrames: Math.round(finiteTuningValue(
      input.postRecoveryDefenseFrames,
      0,
      0,
      120,
    )),
    postRecoveryDefensiveSpecialChance: finiteTuningValue(
      input.postRecoveryDefensiveSpecialChance,
      0,
      0,
      1,
    ),
    postRecoveryThreatParryChance: finiteTuningValue(
      input.postRecoveryThreatParryChance,
      0,
      0,
      1,
    ),
    committedLaunchGuardChance: finiteTuningValue(
      input.committedLaunchGuardChance,
      0,
      0,
      1,
    ),
    finishPursuitReachScale: finiteTuningValue(
      input.finishPursuitReachScale,
      finishPursuitReachFallback,
      0,
      2,
    ),
    repositionWeightScale: finiteTuningValue(input.repositionWeightScale, 0, 0, 4),
    exchangeRepositionWeightScale: finiteTuningValue(
      input.exchangeRepositionWeightScale,
      0,
      0,
      4,
    ),
    launchWeightScale: finiteTuningValue(input.launchWeightScale, 1, 0, 4),
    specialWeightScale: finiteTuningValue(input.specialWeightScale, 1, 0, 4),
    dunkWeightScale: finiteTuningValue(input.dunkWeightScale, 1, 0, 4),
    parryWeightScale: finiteTuningValue(input.parryWeightScale, 1, 0, 4),
    launchBreakWeightScale: finiteTuningValue(input.launchBreakWeightScale, 1, 0, 4),
  };
}

export function fingerprintAiBehaviorTuning(value: AiBehaviorTuning): string {
  return fingerprintDeterministicValue(sanitiseAiBehaviorTuning(value));
}

/**
 * Neutral-game skill. Each chance is rolled on the controller's separate
 * neutral RNG stream, so spacing play never reorders the main decision stream.
 */
export interface AiNeutralGameProfile {
  /** Chance a neutral re-plan uses spacing play rather than a direct approach. */
  spacingChance: number;
  /** Shortest and longest hold before the strafe direction may change. */
  strafeHoldMinFrames: number;
  strafeHoldMaxFrames: number;
  /** Relative weight of stepping into the opponent's reach to draw a commitment. */
  probeWeight: number;
  /** Relative weight of a boost approach that aborts before committing. */
  feintWeight: number;
  /** Relative weight of a boost approach that commits to a launch. */
  rushWeight: number;
  /**
   * Chance to read an opponent's launch as out of reach and step out of it
   * rather than parry. At 0.5 or above the fighter also holds pressure and
   * recovery-chase launches that its forecast says would whiff.
   */
  whiffReadChance: number;
  /** Chance to recognise and attack an opponent's recovery window. */
  punishChance: number;
  /** Weight on arena boundary and well positioning when choosing an orbit direction. */
  positioningWeight: number;
  /** Weight of fuel and launch-break counts in risk/reward choices. */
  resourceAwareness: number;
  /**
   * Use of super boost maneuvers (escapes, wraps, zigzags, punish closes),
   * scaled down as fuel nears the reserve. Wraps also scale with
   * `positioningWeight` and zigzags with `feintWeight`. Above 0.3 the older
   * straight-line chase and pressure rules may also spend super boost.
   */
  superBoostChance: number;
}

export interface AiDifficultyProfile {
  id: AiDifficultyId;
  label: string;
  reactionDelayFrames: number;
  errorRate: number;
  riskAppetite: number;
  approachDistance: number;
  postRecoveryDecisionFrames: number;
  postRecoveryRetreatChance: number;
  postRecoverySuperBoostChance: number;
  actionWeights: {
    launch: number;
    special: number;
    dunk: number;
    parry: number;
    breakLaunch: number;
  };
  neutralGame: AiNeutralGameProfile;
}

export const AI_DIFFICULTY_ORDER: AiDifficultyId[] = ['rookie', 'cadet', 'veteran', 'ace'];

export const AI_DIFFICULTY_PROFILES: Record<AiDifficultyId, AiDifficultyProfile> = {
  rookie: {
    id: 'rookie',
    label: 'Rookie',
    reactionDelayFrames: 18,
    errorRate: 0.28,
    riskAppetite: 0.28,
    approachDistance: 10.8,
    postRecoveryDecisionFrames: 28,
    postRecoveryRetreatChance: 0.72,
    postRecoverySuperBoostChance: 0.25,
    actionWeights: {
      launch: 0.7,
      special: 0.55,
      dunk: 0.6,
      parry: 0.45,
      breakLaunch: 0.55,
    },
    neutralGame: {
      spacingChance: 0.15,
      strafeHoldMinFrames: 40,
      strafeHoldMaxFrames: 84,
      probeWeight: 0.3,
      feintWeight: 0,
      rushWeight: 0.2,
      whiffReadChance: 0.1,
      punishChance: 0.2,
      positioningWeight: 0,
      resourceAwareness: 0.2,
      superBoostChance: 0.03,
    },
  },
  cadet: {
    id: 'cadet',
    label: 'Cadet',
    reactionDelayFrames: 13,
    errorRate: 0.18,
    riskAppetite: 0.46,
    approachDistance: 9.8,
    postRecoveryDecisionFrames: 22,
    postRecoveryRetreatChance: 0.65,
    postRecoverySuperBoostChance: 0.38,
    actionWeights: {
      launch: 0.9,
      special: 0.8,
      dunk: 0.78,
      parry: 0.72,
      breakLaunch: 0.76,
    },
    neutralGame: {
      spacingChance: 0.45,
      strafeHoldMinFrames: 26,
      strafeHoldMaxFrames: 62,
      probeWeight: 0.5,
      feintWeight: 0.15,
      rushWeight: 0.3,
      whiffReadChance: 0.4,
      punishChance: 0.5,
      positioningWeight: 0.3,
      resourceAwareness: 0.5,
      superBoostChance: 0.12,
    },
  },
  veteran: {
    id: 'veteran',
    label: 'Veteran',
    reactionDelayFrames: 9,
    errorRate: 0.1,
    riskAppetite: 0.62,
    approachDistance: 9,
    postRecoveryDecisionFrames: 16,
    postRecoveryRetreatChance: 0.56,
    postRecoverySuperBoostChance: 0.5,
    actionWeights: {
      launch: 1.15,
      special: 1.02,
      dunk: 0.92,
      parry: 0.95,
      breakLaunch: 0.94,
    },
    neutralGame: {
      spacingChance: 0.75,
      strafeHoldMinFrames: 16,
      strafeHoldMaxFrames: 46,
      probeWeight: 0.6,
      feintWeight: 0.45,
      rushWeight: 0.4,
      whiffReadChance: 0.72,
      punishChance: 0.8,
      positioningWeight: 0.6,
      resourceAwareness: 0.8,
      superBoostChance: 0.45,
    },
  },
  ace: {
    id: 'ace',
    label: 'Ace',
    reactionDelayFrames: 6,
    errorRate: 0.04,
    riskAppetite: 0.8,
    approachDistance: 8.4,
    postRecoveryDecisionFrames: 12,
    postRecoveryRetreatChance: 0.46,
    postRecoverySuperBoostChance: 0.62,
    actionWeights: {
      launch: 1.35,
      special: 1.2,
      dunk: 1.05,
      parry: 1.2,
      breakLaunch: 1.08,
    },
    neutralGame: {
      spacingChance: 0.9,
      strafeHoldMinFrames: 9,
      strafeHoldMaxFrames: 32,
      probeWeight: 0.65,
      feintWeight: 0.6,
      rushWeight: 0.45,
      whiffReadChance: 0.92,
      punishChance: 0.95,
      positioningWeight: 0.85,
      resourceAwareness: 1,
      superBoostChance: 0.8,
    },
  },
};

export const DEFAULT_AI_DIFFICULTY: AiDifficultyId = 'cadet';

export interface CreateAiControllerOptions {
  seed?: number;
  profileId?: AiDifficultyId;
  recoveryPolicyId?: AiRecoveryPolicyId;
  clashPolicyId?: AiClashPolicyId;
  pursuitPolicyId?: AiPursuitPolicyId;
  behaviorTuning?: AiBehaviorTuning;
}

// Keep what the bot has seen in the controller, outside the deterministic match state.
interface ParryRun {
  count: number;
  contest: boolean;
}

function observeEmptyDefence(defender: PlayerState, attacker: PlayerState, last?: ParryRun): ParryRun | undefined {
  if (defender.fuel > 0 || defender.helpless > 0 || defender.recovering > 0 || defender.stunned > 0) return;
  const caught = last?.contest && defender.parry <= 0 && attacker.stunned > 0;
  const contest = defender.parry > 0 && attacker.stunned <= 0
    && (attacker.launchStartup > 0 || attacker.launchActive > 0);
  const count = Math.min(2, (last?.count ?? 0) + (caught ? 1 : 0));
  return contest || count ? { count, contest } : undefined;
}

export interface AiControllerState {
  emptyDefence?: ParryRun;
  launchReadSpent?: boolean;
  rngState: number;
  recoveryRngState: number;
  decisionLockFrames: number;
  reactionFramesRemaining: number;
  postCommitmentDecisionFramesRemaining: number;
  profileId: AiDifficultyId;
  maneuverFramesRemaining: number;
  strafeSign: -1 | 1;
  superBoostRecommitFrames: number;
  superBoostStartsSinceTacticalAction: number;
  wasHelpless: boolean;
  launchBreakDelayFramesRemaining: number;
  launchBreakPlanned: boolean;
  postRecoveryFramesRemaining: number;
  postControlSteeringFramesRemaining: number;
  postControlCounterstepOpportunityFramesRemaining: number;
  postControlCounterstepFramesRemaining: number;
  postControlCounterstepSeparatedFrames: number;
  postControlCounterstepActionRequested: boolean;
  postControlChaseLockPending: boolean;
  postControlChaseLockFramesRemaining: number;
  postControlFirstChoiceFramesRemaining: number;
  lastPostControlFirstChoiceWasDash: boolean;
  tacticalRepositionOpportunityFramesRemaining: number;
  exchangeRepositionOpportunityFramesRemaining: number;
  tacticalRepositionFramesRemaining: number;
  postRecoveryMode: 'retreat' | 'orbit';
  postRecoveryUseSuperBoost: boolean;
  postRecoveryDefenseFramesRemaining: number;
  postRecoveryThreatParryAttempted: boolean;
  observedOpponentLaunchCommitment: boolean;
  observedClashFlash: boolean;
  recoveryPolicyId: AiRecoveryPolicyId;
  clashPolicyId: AiClashPolicyId;
  neutralHoldFramesRemaining: number;
  neutralHoldPending: boolean;
  wasInPressureBand: boolean;
  commitmentMode: 'legacy' | 'observe' | 'press' | 'reset';
  commitmentFramesRemaining: number;
  commitmentInitiativeOwner: PlayerId | null;
  opponentControlReturnObserveFramesRemaining: number;
  wasStrikeCommitted: boolean;
  wasOpponentStrikeCommitted: boolean;
  wasPlayerWithoutControl: boolean;
  wasOpponentWithoutControl: boolean;
  pursuitPolicyId: AiPursuitPolicyId;
  behaviorTuning: AiBehaviorTuning;
  neutralRngState: number;
  neutralPlan: AiNeutralPlan;
  neutralPlanFramesRemaining: number;
  neutralTargetDistance: number;
  neutralStrafeSign: -1 | 1;
  neutralStrafeFramesRemaining: number;
  neutralBoostFramesRemaining: number;
  neutralApproachStarted: boolean;
  neutralPatience: number;
  opponentLaunchWhiffRead: boolean;
  wasOpponentRushing: boolean;
  opponentRushRead: boolean;
  punishWindowFrames: number;
  punishAccepted: boolean;
  launchBreakAwaitsThreat: boolean;
  wasOpponentHelpless: boolean;
  opponentReleaseStaggered: boolean;
  chaseSkilled: boolean;
  superBoostPlan: AiSuperBoostPlan;
  superBoostPlanFrames: number;
  superBoostSide: -1 | 1;
  punishSuperBoost: boolean;
}

/**
 * Super boost maneuvers, each held for its whole length: `escape` slips out
 * sideways from a rush or a corner, `retreat` backs out of a close control
 * return, `wrap` leaves a corner through the boundary to the far side, and
 * `zigzag` swings across the opponent's line and back at the edge of its
 * reach to bait a commitment, then out.
 */
export type AiSuperBoostPlan = 'none' | 'escape' | 'retreat' | 'wrap' | 'zigzag';

/**
 * Neutral plans: `direct` keeps the original approach-and-launch navigation,
 * `space` strafes just outside the opponent's launch reach, `probe` steps into
 * that reach to draw a commitment, `feint` starts a boost approach and aborts
 * it, and `rush` starts the same boost approach and commits to a launch.
 */
export type AiNeutralPlan = 'none' | 'direct' | 'space' | 'probe' | 'feint' | 'rush';

export const AI_DECISION_TRACE_SCHEMA_VERSION = 'gw.ai-decision-trace.v4';

export const AI_MOVEMENT_INTENTS = [
  'uncontrolled',
  'projectile_evade',
  'post_event_spacing',
  'post_control_counterstep',
  'tactical_reposition',
  'neutral_hold',
  'commitment_observe',
  'commitment_press',
  'commitment_reset',
  'finish_chase',
  'recovery_chase',
  'depleted_target_pressure',
  'low_fuel_retreat',
  'projectile_spacing',
  'long_range_approach',
  'mid_range_orbit',
  'close_range_orbit',
  'whiff_punish',
  'bait_evade',
  'neutral_spacing',
  'neutral_probe',
  'neutral_feint',
  'neutral_rush',
  'super_boost_escape',
  'super_boost_zigzag',
  'mistake_drift',
  'scripted_passive',
  'scripted_defend',
  'scripted_evade',
] as const;
export type AiMovementIntent = (typeof AI_MOVEMENT_INTENTS)[number];

export const AI_TACTICAL_ACTIONS = [
  'launch',
  'special',
  'dunk',
  'parry',
  'launch_break',
] as const;
export type AiTacticalAction = (typeof AI_TACTICAL_ACTIONS)[number];

export const AI_DECISION_CANDIDATES = [
  ...AI_TACTICAL_ACTIONS,
  'reposition',
] as const;
export type AiDecisionCandidate = (typeof AI_DECISION_CANDIDATES)[number];

export interface AiActionCandidateTrace {
  eligible: boolean;
  weight: number;
  reason: string;
}

export interface AiDecisionTrace {
  schemaVersion: typeof AI_DECISION_TRACE_SCHEMA_VERSION;
  playerId: PlayerId;
  profileId: AiDifficultyId;
  controllerRoleId: 'adaptive' | 'passive' | 'defensive' | 'evasive';
  gameTimeSeconds: number;
  movementIntent: AiMovementIntent;
  selectedAction: AiTacticalAction | null;
  selectedReason: string;
  selectionRoll: number | null;
  mistakeRoll: number;
  context: {
    distance: number;
    fuelRatio: number;
    opponentFuelRatio: number;
    incomingProjectileDistance: number | null;
    finishOpportunity: boolean;
  };
  gates: {
    hasControl: boolean;
    canChooseTacticalAction: boolean;
    decisionLockFrames: number;
    reactionFramesRemaining: number;
    neutralHoldActive: boolean;
    postEventSpacingActive: boolean;
    deliberateError: boolean;
  };
  candidates: Record<AiDecisionCandidate, AiActionCandidateTrace>;
}

export interface AiTickResult {
  input: PlayerFrameInput;
  next: AiControllerState;
  decision: AiDecisionTrace;
  diagnostics: {
    postControlChaseLockPending: boolean;
    postControlChaseLockActive: boolean;
    postControlBoostSuppressed: boolean;
    postControlDashSuppressed: boolean;
    postControlChaseLockConsumed: boolean;
    postControlRepeatDashPending: boolean;
    postControlRepeatDashWeightApplied: boolean;
    postControlRepeatDashConsumed: boolean;
    postControlRepeatDashSelected: boolean;
  };
}

interface ProjectileThreatSummary {
  friendlyProjectileCount: number;
  incomingProjectileDistance: number;
  incomingDirX: number;
  incomingDirY: number;
}

function createNeutralInput(): PlayerFrameInput {
  return {
    moveX: 0,
    moveY: 0,
    boost: false,
    superBoost: false,
    special: false,
    launch: false,
    dunk: false,
    parry: false,
    breakLaunch: false,
  };
}

function clampAxis(value: number): number {
  if (value > 1) {
    return 1;
  }
  if (value < -1) {
    return -1;
  }
  return value;
}

function toOpponent(playerId: PlayerId): PlayerId {
  return playerId === 'P1' ? 'P2' : 'P1';
}

function clamp01(value: number): number {
  if (value <= 0) {
    return 0;
  }
  if (value >= 1) {
    return 1;
  }
  return value;
}

export function resolveAiDifficultyProfile(
  profileId: AiDifficultyId | undefined,
  behaviorTuning: AiBehaviorTuning = createDefaultAiBehaviorTuning(),
): AiDifficultyProfile {
  const base = profileId
    ? AI_DIFFICULTY_PROFILES[profileId] ?? AI_DIFFICULTY_PROFILES[DEFAULT_AI_DIFFICULTY]
    : AI_DIFFICULTY_PROFILES[DEFAULT_AI_DIFFICULTY];
  const tuning = sanitiseAiBehaviorTuning(behaviorTuning);
  return {
    ...base,
    reactionDelayFrames: Math.max(0, Math.round(base.reactionDelayFrames * tuning.reactionDelayScale)),
    errorRate: clamp01(base.errorRate * tuning.errorRateScale),
    riskAppetite: clamp01(base.riskAppetite + tuning.riskAppetiteOffset),
    approachDistance: base.approachDistance * tuning.engagementDistanceScale,
    actionWeights: {
      launch: base.actionWeights.launch * tuning.launchWeightScale,
      special: base.actionWeights.special * tuning.specialWeightScale,
      dunk: base.actionWeights.dunk * tuning.dunkWeightScale,
      parry: base.actionWeights.parry * tuning.parryWeightScale,
      breakLaunch: base.actionWeights.breakLaunch * tuning.launchBreakWeightScale,
    },
  };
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

function getCharacterMoves(state: GameState, player: GameState['players']['P1']) {
  return resolveCharacterBalanceConfig(player.characterId, state.characterBalanceOverrides).moves;
}

/** How far past its reach a guard user still lances a zoner (it closes as the lance starts). */
const ZONER_REACH_SLACK = 0.5;

function nextAiRoll(rngState: number): { rngState: number; roll: number } {
  const nextState = nextRngState(rngState);
  return {
    rngState: nextState,
    roll: rngStateToUnitFloat(nextState),
  };
}

function summariseProjectileThreat(
  state: GameState,
  playerId: PlayerId,
  player: GameState['players']['P1'],
): ProjectileThreatSummary {
  let friendlyProjectileCount = 0;
  let incomingProjectileDistance = Number.POSITIVE_INFINITY;
  let incomingDirX = 0;
  let incomingDirY = 0;

  for (const projectile of state.projectiles) {
    if (projectile.ownerId === playerId) {
      friendlyProjectileCount += 1;
      continue;
    }

    const dx = player.pos.x - projectile.pos.x;
    const dy = player.pos.y - projectile.pos.y;
    const distance = Math.hypot(dx, dy);
    if (distance >= incomingProjectileDistance) {
      continue;
    }

    incomingProjectileDistance = distance;
    const velocityLength = Math.hypot(projectile.vel.x, projectile.vel.y);
    if (velocityLength > 0.001) {
      incomingDirX = projectile.vel.x / velocityLength;
      incomingDirY = projectile.vel.y / velocityLength;
    } else if (distance > 0.001) {
      incomingDirX = -dx / distance;
      incomingDirY = -dy / distance;
    } else {
      incomingDirX = 0;
      incomingDirY = 0;
    }
  }

  return {
    friendlyProjectileCount,
    incomingProjectileDistance,
    incomingDirX,
    incomingDirY,
  };
}

export function listAiDifficultyProfiles(): AiDifficultyProfile[] {
  return AI_DIFFICULTY_ORDER.map((id) => AI_DIFFICULTY_PROFILES[id]);
}

export function createAiController(seedOrOptions?: number | CreateAiControllerOptions): AiControllerState {
  const options = typeof seedOrOptions === 'number'
    ? { seed: seedOrOptions }
    : (seedOrOptions ?? {});
  const behaviorTuning = sanitiseAiBehaviorTuning(options.behaviorTuning);
  const profile = resolveAiDifficultyProfile(options.profileId, behaviorTuning);
  const rngState = sanitiseSeed(options.seed);
  return {
    rngState,
    recoveryRngState: sanitiseSeed((rngState ^ 0x9e3779b9) >>> 0),
    decisionLockFrames: 0,
    reactionFramesRemaining: profile.reactionDelayFrames,
    postCommitmentDecisionFramesRemaining: 0,
    profileId: profile.id,
    maneuverFramesRemaining: 0,
    strafeSign: 1,
    superBoostRecommitFrames: 0,
    superBoostStartsSinceTacticalAction: 0,
    wasHelpless: false,
    launchBreakDelayFramesRemaining: 0,
    launchBreakPlanned: false,
    postRecoveryFramesRemaining: 0,
    postControlSteeringFramesRemaining: 0,
    postControlCounterstepOpportunityFramesRemaining: 0,
    postControlCounterstepFramesRemaining: 0,
    postControlCounterstepSeparatedFrames: 0,
    postControlCounterstepActionRequested: false,
    postControlChaseLockPending: false,
    postControlChaseLockFramesRemaining: 0,
    postControlFirstChoiceFramesRemaining: 0,
    lastPostControlFirstChoiceWasDash: false,
    tacticalRepositionOpportunityFramesRemaining: 0,
    exchangeRepositionOpportunityFramesRemaining: 0,
    tacticalRepositionFramesRemaining: 0,
    postRecoveryMode: 'orbit',
    postRecoveryUseSuperBoost: false,
    postRecoveryDefenseFramesRemaining: 0,
    postRecoveryThreatParryAttempted: false,
    observedOpponentLaunchCommitment: false,
    observedClashFlash: false,
    recoveryPolicyId: options.recoveryPolicyId ?? DEFAULT_AI_RECOVERY_POLICY,
    clashPolicyId: options.clashPolicyId ?? DEFAULT_AI_CLASH_POLICY,
    neutralHoldFramesRemaining: 0,
    neutralHoldPending: false,
    wasInPressureBand: false,
    commitmentMode: 'legacy',
    commitmentFramesRemaining: 0,
    commitmentInitiativeOwner: null,
    opponentControlReturnObserveFramesRemaining: 0,
    wasStrikeCommitted: false,
    wasOpponentStrikeCommitted: false,
    wasPlayerWithoutControl: false,
    wasOpponentWithoutControl: false,
    pursuitPolicyId: options.pursuitPolicyId ?? DEFAULT_AI_PURSUIT_POLICY,
    behaviorTuning,
    neutralRngState: deriveNeutralRngState(rngState),
    neutralPlan: 'none',
    neutralPlanFramesRemaining: 0,
    neutralTargetDistance: 0,
    neutralStrafeSign: 1,
    neutralStrafeFramesRemaining: 0,
    neutralBoostFramesRemaining: 0,
    neutralApproachStarted: false,
    neutralPatience: 0,
    opponentLaunchWhiffRead: false,
    wasOpponentRushing: false,
    opponentRushRead: false,
    punishWindowFrames: 0,
    punishAccepted: false,
    launchBreakAwaitsThreat: false,
    wasOpponentHelpless: false,
    opponentReleaseStaggered: false,
    chaseSkilled: false,
    superBoostPlan: 'none',
    superBoostPlanFrames: 0,
    superBoostSide: 1,
    punishSuperBoost: false,
  };
}

function deriveNeutralRngState(rngState: number): number {
  return sanitiseSeed((rngState ^ 0x85ebca6b) >>> 0);
}

export function tickAiController(state: GameState, playerId: PlayerId, controller: AiControllerState): AiTickResult {
  const player = state.players[playerId];
  const opponent = state.players[toOpponent(playerId)];
  const behaviorTuning = sanitiseAiBehaviorTuning(controller.behaviorTuning);
  const profile = resolveAiDifficultyProfile(controller.profileId, behaviorTuning);
  const playerBalance = resolveCharacterBalanceConfig(
    player.characterId,
    state.characterBalanceOverrides,
  );
  const playerStats = playerBalance.stats;
  const playerMoves = getCharacterMoves(state, player);
  const opponentMoves = getCharacterMoves(state, opponent);
  const specialMove = playerMoves.special;
  const specialCreatesStrikeCommitment = specialMove.behaviorId === 'special.projectile.v1'
    || specialMove.behaviorId === 'special.command_grab.v1'
    || specialMove.behaviorId === 'special.reel_grab.v1'
    || specialMove.behaviorId === 'special.void_step.v1';
  const specialFuelCost = specialMove.fuelCost * playerStats.specialFuelCostMultiplier;
  let rngState = controller.rngState;
  let recoveryRngState = controller.recoveryRngState
    ?? sanitiseSeed((controller.rngState ^ 0x9e3779b9) >>> 0);
  const recoveryPolicyId = controller.recoveryPolicyId ?? DEFAULT_AI_RECOVERY_POLICY;
  const clashPolicyId = controller.clashPolicyId ?? DEFAULT_AI_CLASH_POLICY;
  const pursuitPolicyId = controller.pursuitPolicyId ?? DEFAULT_AI_PURSUIT_POLICY;
  let decisionLockFrames = Math.max(0, controller.decisionLockFrames - 1);
  let reactionFramesRemaining = Math.max(0, controller.reactionFramesRemaining - 1);
  let postCommitmentDecisionFramesRemaining = Math.max(
    0,
    Math.floor(controller.postCommitmentDecisionFramesRemaining ?? 0),
  );
  let maneuverFramesRemaining = Math.max(0, controller.maneuverFramesRemaining - 1);
  let strafeSign = controller.strafeSign;
  let superBoostRecommitFrames = Math.max(0, (controller.superBoostRecommitFrames ?? 0) - 1);
  let superBoostStartsSinceTacticalAction = Math.max(
    0,
    Math.floor(controller.superBoostStartsSinceTacticalAction ?? 0),
  );
  let wasHelpless = controller.wasHelpless ?? false;
  let launchBreakDelayFramesRemaining = Math.max(
    0,
    Math.floor(controller.launchBreakDelayFramesRemaining ?? 0),
  );
  let launchBreakPlanned = controller.launchBreakPlanned ?? false;
  let postRecoveryFramesRemaining = Math.max(
    0,
    Math.floor(controller.postRecoveryFramesRemaining ?? 0) - 1,
  );
  let postControlSteeringFramesRemaining = Math.max(
    0,
    Math.floor(controller.postControlSteeringFramesRemaining ?? 0) - 1,
  );
  let postControlCounterstepOpportunityFramesRemaining = Math.max(
    0,
    Math.floor(controller.postControlCounterstepOpportunityFramesRemaining ?? 0) - 1,
  );
  let postControlCounterstepFramesRemaining = Math.max(
    0,
    Math.floor(controller.postControlCounterstepFramesRemaining ?? 0) - 1,
  );
  let postControlCounterstepSeparatedFrames = Math.max(
    0,
    Math.floor(controller.postControlCounterstepSeparatedFrames ?? 0),
  );
  let postControlCounterstepActionRequested = controller.postControlCounterstepActionRequested
    ?? false;
  let postControlChaseLockPending = controller.postControlChaseLockPending ?? false;
  let postControlChaseLockFramesRemaining = Math.max(
    0,
    Math.floor(controller.postControlChaseLockFramesRemaining ?? 0),
  );
  let postControlFirstChoiceFramesRemaining = Math.max(
    0,
    Math.floor(controller.postControlFirstChoiceFramesRemaining ?? 0) - 1,
  );
  let lastPostControlFirstChoiceWasDash = controller.lastPostControlFirstChoiceWasDash
    ?? false;
  if (postControlCounterstepFramesRemaining <= 0) {
    postControlCounterstepSeparatedFrames = 0;
    postControlCounterstepActionRequested = false;
  }
  let tacticalRepositionOpportunityFramesRemaining = Math.max(
    0,
    Math.floor(controller.tacticalRepositionOpportunityFramesRemaining ?? 0) - 1,
  );
  let exchangeRepositionOpportunityFramesRemaining = Math.max(
    0,
    Math.floor(controller.exchangeRepositionOpportunityFramesRemaining ?? 0) - 1,
  );
  let tacticalRepositionFramesRemaining = Math.max(
    0,
    Math.floor(controller.tacticalRepositionFramesRemaining ?? 0) - 1,
  );
  let postRecoveryMode = controller.postRecoveryMode ?? 'orbit';
  let postRecoveryUseSuperBoost = controller.postRecoveryUseSuperBoost ?? false;
  let postRecoveryDefenseFramesRemaining = Math.max(
    0,
    Math.floor(controller.postRecoveryDefenseFramesRemaining ?? 0) - 1,
  );
  let postRecoveryThreatParryAttempted = controller.postRecoveryThreatParryAttempted ?? false;
  let observedOpponentLaunchCommitment = controller.observedOpponentLaunchCommitment ?? false;
  let neutralHoldFramesRemaining = Math.max(
    0,
    Math.floor(controller.neutralHoldFramesRemaining ?? 0) - 1,
  );
  let neutralHoldPending = controller.neutralHoldPending ?? false;
  let wasInPressureBand = controller.wasInPressureBand ?? false;
  let commitmentMode = controller.commitmentMode ?? 'legacy';
  let commitmentFramesRemaining = Math.max(
    0,
    Math.floor(controller.commitmentFramesRemaining ?? 0),
  );
  let commitmentInitiativeOwner = controller.commitmentInitiativeOwner ?? null;
  let opponentControlReturnObserveFramesRemaining = Math.max(
    0,
    Math.floor(controller.opponentControlReturnObserveFramesRemaining ?? 0) - 1,
  );
  let wasStrikeCommitted = controller.wasStrikeCommitted ?? false;
  let wasOpponentStrikeCommitted = controller.wasOpponentStrikeCommitted ?? false;
  let wasPlayerWithoutControl = controller.wasPlayerWithoutControl ?? false;
  let wasOpponentWithoutControl = controller.wasOpponentWithoutControl ?? false;
  const neutralGame = profile.neutralGame;
  let neutralRngState = controller.neutralRngState ?? deriveNeutralRngState(controller.rngState);
  let neutralPlan: AiNeutralPlan = controller.neutralPlan ?? 'none';
  let neutralPlanFramesRemaining = Math.max(
    0,
    Math.floor(controller.neutralPlanFramesRemaining ?? 0) - 1,
  );
  let neutralTargetDistance = controller.neutralTargetDistance ?? 0;
  let neutralStrafeSign = controller.neutralStrafeSign ?? controller.strafeSign;
  let neutralStrafeFramesRemaining = Math.max(
    0,
    Math.floor(controller.neutralStrafeFramesRemaining ?? 0) - 1,
  );
  let neutralBoostFramesRemaining = Math.max(
    0,
    Math.floor(controller.neutralBoostFramesRemaining ?? 0) - 1,
  );
  let neutralApproachStarted = controller.neutralApproachStarted ?? false;
  let neutralPatience = Math.max(0, Math.floor(controller.neutralPatience ?? 0));
  let opponentLaunchWhiffRead = controller.opponentLaunchWhiffRead ?? false;
  let wasOpponentRushing = controller.wasOpponentRushing ?? false;
  let opponentRushRead = controller.opponentRushRead ?? false;
  let punishWindowFrames = Math.max(0, Math.floor(controller.punishWindowFrames ?? 0));
  let punishAccepted = controller.punishAccepted ?? false;
  let launchBreakAwaitsThreat = controller.launchBreakAwaitsThreat ?? false;
  let wasOpponentHelpless = controller.wasOpponentHelpless ?? false;
  let opponentReleaseStaggered = controller.opponentReleaseStaggered ?? false;
  let chaseSkilled = controller.chaseSkilled ?? false;
  let superBoostPlan = controller.superBoostPlan ?? 'none';
  let superBoostPlanFrames = Math.max(0, (controller.superBoostPlanFrames ?? 0) - 1);
  let superBoostSide = controller.superBoostSide ?? 1;
  let punishSuperBoost = controller.punishSuperBoost ?? false;
  const rollNeutral = (): number => {
    const sample = nextAiRoll(neutralRngState);
    neutralRngState = sample.rngState;
    return sample.roll;
  };
  const clashFlashVisible = state.players.P1.launchFlash > 0
    && state.players.P2.launchFlash > 0
    && state.players.P1.helpless <= 0
    && state.players.P2.helpless <= 0;
  const clashStartedThisFrame = clashFlashVisible && !(controller.observedClashFlash ?? false);
  const observedClashFlash = clashFlashVisible;
  const input = createNeutralInput();
  let movementIntent: AiMovementIntent = 'mid_range_orbit';
  let controlReturnedThisFrame = false;

  if (!state.winner && player.helpless > 0) {
    if (!wasHelpless) {
      const delayRoll = nextAiRoll(rngState);
      rngState = delayRoll.rngState;
      const minimumDelayFrames = Math.round(6 + (1 - profile.riskAppetite) * 6);
      const variableDelayFrames = Math.round(12 + (1 - profile.riskAppetite) * 18);
      launchBreakDelayFramesRemaining = minimumDelayFrames
        + Math.floor(delayRoll.roll * (variableDelayFrames + 1));
      const planRoll = nextAiRoll(rngState);
      rngState = planRoll.rngState;
      const fuelRisk = clamp01(1 - player.fuel / Math.max(1, player.maxFuel));
      const reserveMultiplier = player.launchBreaks >= 3
        ? 1
        : player.launchBreaks === 2
          ? 0.72
          : 0.42;
      const planChance = clamp01(
        (0.28 + profile.riskAppetite * 0.18 + fuelRisk * 0.34) * reserveMultiplier,
      );
      launchBreakPlanned = planRoll.roll < planChance;
      // A resource-aware fighter holds its break for a chase that can actually
      // cost fuel or the round, instead of spending it on a timer.
      launchBreakAwaitsThreat = rollNeutral() < neutralGame.resourceAwareness;
    } else {
      launchBreakDelayFramesRemaining = Math.max(0, launchBreakDelayFramesRemaining - 1);
    }
    wasHelpless = true;
  } else {
    if (player.recovering > 0) {
      wasHelpless = false;
    } else if (player.stunned <= 0) {
      controlReturnedThisFrame = wasHelpless;
      wasHelpless = false;
    }
    launchBreakDelayFramesRemaining = 0;
    launchBreakPlanned = false;
    launchBreakAwaitsThreat = false;
  }

  const deltaX = opponent.pos.x - player.pos.x;
  const deltaY = opponent.pos.y - player.pos.y;
  const distance = Math.hypot(deltaX, deltaY);
  const dirX = distance > 0.001 ? deltaX / distance : 0;
  const dirY = distance > 0.001 ? deltaY / distance : 0;
  const tangentX = -dirY * strafeSign;
  const tangentY = dirX * strafeSign;
  const centerDistance = Math.hypot(player.pos.x, player.pos.y);
  const toCenterX = centerDistance > 0.001 ? -player.pos.x / centerDistance : 0;
  const toCenterY = centerDistance > 0.001 ? -player.pos.y / centerDistance : 0;
  const pressureDistance = profile.approachDistance;
  const neutralApproachScale = behaviorTuning.neutralApproachScale
    * playerBalance.ai.neutralApproachMultiplier;
  const neutralApproachReduction = clamp01(1 - neutralApproachScale);
  const neutralBoostDistance = pressureDistance
    + 5.5
    + behaviorTuning.neutralBoostDistanceOffset
    + playerBalance.ai.neutralBoostDistanceOffset;
  const packagePostControlSpacingFrames = playerBalance.ai.postControlSpacingFrames;
  const effectivePostControlSteeringFrames = Math.max(
    behaviorTuning.postControlSteeringFrames,
    packagePostControlSpacingFrames,
  );
  const opponentNearDepleted = opponent.fuel <= opponent.maxFuel * 0.08;
  const finishOpportunity = opponent.fuel <= 0 && (
    opponent.helpless > 0
    || Math.max(opponent.endLag, opponent.stunned)
      >= framesToSeconds(playerMoves.dunk.startupFrames + 1)
  );
  const targetSpeed = Math.hypot(opponent.vel.x, opponent.vel.y);
  const separationSpeed = distance > 0.001
    ? ((opponent.vel.x - player.vel.x) * deltaX + (opponent.vel.y - player.vel.y) * deltaY) / distance
    : 0;
  const maximumDunkClosingSpeed = 36 + profile.riskAppetite * 12;
  const maximumDunkTargetSpeed = 72 + profile.riskAppetite * 10;
  const dunkStartupSeconds = framesToSeconds(playerMoves.dunk.startupFrames);
  const authoredPursuitReach = playerMoves.dunk.startupPursuitSpeed * dunkStartupSeconds;
  const standardPursuitReach = Math.min(8, authoredPursuitReach * 0.25);
  const dunkCommitRange = playerMoves.dunk.hitRange + 0.8 + standardPursuitReach;
  const playerHasControl = player.helpless <= 0
    && player.stunned <= 0
    && player.recovering <= 0
    && !state.winner;
  const canChooseTacticalAction = playerHasControl
    && player.endLag <= 0
    && !hasAttackCommitment(player);
  let dunkCommitReady = canChooseTacticalAction
    && player.cool.dunk <= 0
    && (opponent.helpless > 0 || finishOpportunity)
    && (finishOpportunity || distance < dunkCommitRange)
    && (
      finishOpportunity
      || (
        separationSpeed >= -maximumDunkClosingSpeed
        && targetSpeed <= maximumDunkTargetSpeed
      )
    );
  const dunkStartupLead = player.dunkStartup > 0 ? player.dunkStartup + 0.08 : 0;
  const leadSeconds = finishOpportunity
    ? Math.min(0.65, Math.max(0.08, distance / 110, dunkStartupLead))
    : 0;
  const chaseDeltaX = opponent.pos.x + opponent.vel.x * leadSeconds - player.pos.x;
  const chaseDeltaY = opponent.pos.y + opponent.vel.y * leadSeconds - player.pos.y;
  const chaseDistance = Math.hypot(chaseDeltaX, chaseDeltaY);
  const chaseDirX = chaseDistance > 0.001 ? chaseDeltaX / chaseDistance : dirX;
  const chaseDirY = chaseDistance > 0.001 ? chaseDeltaY / chaseDistance : dirY;
  const projectileThreat = summariseProjectileThreat(state, playerId, player);
  const hasIncomingProjectile = Number.isFinite(projectileThreat.incomingProjectileDistance);
  const incomingProjectileClose = hasIncomingProjectile && projectileThreat.incomingProjectileDistance < 16;
  const incomingProjectileUrgent = hasIncomingProjectile && projectileThreat.incomingProjectileDistance < 9;
  const friendlyProjectileCount = projectileThreat.friendlyProjectileCount;
  const lowFuel = player.fuel < player.maxFuel * (0.22 + (1 - profile.riskAppetite) * 0.08);
  const fuelRatio = player.fuel / Math.max(1, player.maxFuel);
  const opponentFuelRatio = opponent.fuel / Math.max(1, opponent.maxFuel);
  // Low fuel is a reason to retreat only while behind on fuel; a level
  // low-fuel fight stays contested. The fighter with the fuel lead presses.
  const lowFuelRetreat = lowFuel && fuelRatio < opponentFuelRatio - 0.03;
  const pressLowFuelOpponent = !lowFuel
    && opponentFuelRatio < 0.3
    && fuelRatio >= opponentFuelRatio + 0.08;
  const opponentOpen = opponent.endLag > 0
    || opponent.stunned > 0
    || opponent.recovering > 0
    || opponent.helpless > 0
    || opponent.launchStartup > 0
    || opponent.dunkStartup > 0
    || opponent.specialStartup > 0;
  const opponentCommittedAttack = opponent.launchStartup > 0
    || opponent.launchActive > 0
    || opponent.dunkStartup > 0
    || opponent.dunkActive > 0
    || opponent.specialStartup > 0
    || opponent.specialActive > 0;
  const opponentHasNeutralControl = opponent.helpless <= 0
    && opponent.stunned <= 0
    && opponent.recovering <= 0
    && opponent.endLag <= 0
    && !opponentCommittedAttack;
  const sharedActionReady = canChooseTacticalAction
    && player.parry <= 0
    && opponentHasNeutralControl
    && opponent.parry <= 0;
  const opponentThreatRange = Math.max(10, opponentMoves.dunk.hitRange + 2.5);
  const opponentThreatening = opponentCommittedAttack && distance < opponentThreatRange;
  const opponentLaunchCommitted = opponent.launchStartup > 0 || opponent.launchActive > 0;
  const opponentLaunchStartedThisFrame = opponent.launchStartup > 0
    && !observedOpponentLaunchCommitment;
  const opponentLaunchThreatening = opponent.launchStartup > 0 && distance < opponentThreatRange;
  const opponentParryableThreatening = opponentLaunchCommitted && distance < opponentThreatRange;
  observedOpponentLaunchCommitment = opponentLaunchCommitted;
  const neutralGeometry = resolveAiNeutralGeometry(state, playerId);
  // The Abyssal Reel (sim.ts reelCatches) is thrown only where the forecast says it
  // catches, since a whiff is long; a riskier fighter throws it nearer the edge of its range.
  const reelMove = specialMove.behaviorId === 'special.reel_grab.v1' ? specialMove.reel : undefined;
  const reelLands = reelMove !== undefined
    && player.cool.special <= 0
    && player.fuel >= specialFuelCost
    && profile.actionWeights.special > 0
    && forecastReelCatch(player, opponent, {
      range: specialMove.size.range - (0.6 + (1 - profile.riskAppetite) * 1.6),
      arcCos: cosDegrees(Math.max(0, reelMove.arcDegrees - 8)),
      aimX: dirX,
      aimY: dirY,
      frames: specialMove.timing.startupFrames + 1,
    });
  // Facing an Abyssal: its Reel goes where it aimed as it started and no parry or guard
  // stops it. A telegraphed one that would catch is stepped out of, once it is seen; a
  // ready one is respected by spacing play, which holds outside its range.
  const opponentReelMove = opponentMoves.special.behaviorId === 'special.reel_grab.v1'
    ? opponentMoves.special
    : null;
  const opponentReelFramesLeft = opponentReelMove && opponent.specialStartup > 0
    ? secondsToFrames(opponent.specialStartup)
    : 0;
  const opponentReelThreat = opponentReelMove !== null
    && opponentReelMove.reel !== undefined
    && opponentReelFramesLeft > 0
    && playerHasControl
    && forecastReelCatch(opponent, player, {
      range: opponentReelMove.size.range + 1.5,
      arcCos: cosDegrees(Math.min(180, opponentReelMove.reel.arcDegrees + 10)),
      aimX: opponent.specialDir.x,
      aimY: opponent.specialDir.y,
      frames: opponentReelFramesLeft + 1,
    });
  const opponentReelSeen = opponentReelThreat
    && opponentReelMove!.timing.startupFrames - opponentReelFramesLeft >= profile.reactionDelayFrames;
  const reelRespectDistance = opponentReelMove !== null
    && opponent.cool.special <= 0
    && neutralGame.whiffReadChance >= 0.4
    ? opponentReelMove.size.range + 2
    : 0;
  // The Void Step (sim.ts voidStepReaches) goes only where the forecast says the target is
  // still in reach as the tell ends, since a step that finds no one recovers long; a riskier
  // fighter steps nearer the edge of its range. It is a punish: once it is back behind the
  // target, its follow-up launch needs the target unable to parry it.
  const voidStepMove = specialMove.behaviorId === 'special.void_step.v1' ? specialMove.voidStep : undefined;
  const voidStepTellFrames = specialMove.timing.startupFrames + 1;
  const voidStepLands = voidStepMove !== undefined
    && player.cool.special <= 0
    && player.fuel >= specialFuelCost
    && profile.actionWeights.special > 0
    && forecastReelCatch(player, opponent, {
      range: specialMove.size.range - (0.6 + (1 - profile.riskAppetite) * 1.6),
      arcCos: -1,
      aimX: dirX,
      aimY: dirY,
      frames: voidStepTellFrames,
    });
  /** Frames from pressing the Void Step to its follow-up launch landing, straight out of the arrival. */
  const voidStepStrikeFrames = voidStepMove
    ? voidStepTellFrames + voidStepMove.voidFrames + playerMoves.launch.startupFrames + 1
    : Number.POSITIVE_INFINITY;
  // Back from its own Void Step, in its arrival: the weapon is drawn and a launch cancels it.
  const ownVoidStepArriving = voidStepMove !== undefined
    && player.specialDidConnect === true
    && player.specialActive > 0
    && !voidStepGone(specialMove, player.specialActive);
  // Facing a Void Seer: gone into its Void Step it can't be struck, and it comes back just
  // behind on a beat that can be read; `opponentVoidFramesLeft` counts down to its arrival.
  const opponentVoidMove = opponentMoves.special.behaviorId === 'special.void_step.v1'
    ? opponentMoves.special
    : null;
  const opponentInVoid = opponentVoidMove !== null
    && opponent.specialDidConnect === true
    && voidStepGone(opponentVoidMove, opponent.specialActive);
  const opponentVoidFramesLeft = opponentInVoid && opponentVoidMove.voidStep
    ? secondsToFrames(opponent.specialActive)
      - (opponentVoidMove.timing.activeFrames - opponentVoidMove.voidStep.voidFrames) + 1
    : 0;
  // A launch that runs out (not broken or dunked) leaves the opponent in a
  // short release stagger before control returns: the window a chase plays for.
  if (opponent.helpless > 0) {
    if (!wasOpponentHelpless) {
      // One read per launch of whether this chase is played for the dunk.
      chaseSkilled = rollNeutral() < 0.35 + neutralGame.punishChance * 0.65;
    }
    opponentReleaseStaggered = false;
  } else if (
    wasOpponentHelpless
    && opponent.stunned > 0
    && opponent.recovering <= 0
    && opponent.breakFlash <= 0
  ) {
    opponentReleaseStaggered = true;
  }
  if (opponent.stunned <= 0 || opponent.recovering > 0 || state.winner) {
    opponentReleaseStaggered = false;
  }
  wasOpponentHelpless = opponent.helpless > 0;
  if (opponentLaunchStartedThisFrame) {
    opponentLaunchWhiffRead = rollNeutral() < neutralGame.whiffReadChance;
  } else if (!opponentLaunchCommitted) {
    opponentLaunchWhiffRead = false;
  }
  // A read fighter steps out of a launch that cannot reach it rather than
  // spending a parry, which leaves the attacker its full whiff recovery.
  let evadingOpponentLaunch = false;
  if (
    opponentLaunchWhiffRead
    && opponentLaunchCommitted
    && playerHasControl
    && player.parry <= 0
    && !hasAttackCommitment(player)
  ) {
    const opponentFirstCheckFrames = opponent.launchStartup > 0
      ? secondsToFrames(opponent.launchStartup)
      : 0;
    const opponentLaunchForecast = forecastLaunchContact({
      distance,
      attackerClosingSpeed: neutralGeometry.opponentClosingSpeed,
      defenderOpeningSpeed: -neutralGeometry.closingSpeed,
      tangentialSpeed: neutralGeometry.tangentialSpeed,
      attacker: {
        ...neutralGeometry.opponent,
        launchStartupFrames: Math.max(0, opponentFirstCheckFrames - 1),
        launchActiveFrames: opponent.launchStartup > 0
          ? opponentMoves.launch.activeFrames
          : Math.max(1, secondsToFrames(opponent.launchActive)),
      },
      attackerMode: opponent.boostActive || opponent.superBoost > 0 ? 'boost' : 'walk',
      defender: neutralGeometry.own,
      defenderMode: 'retreat',
      contactRange: neutralGeometry.opponentContactRange + 0.75,
    });
    // A slow startup can instead be launched through before it goes active.
    const counterLaunchForecast = player.cool.launch <= 0 && player.endLag <= 0
      ? forecastLaunchContact({
        distance,
        attackerClosingSpeed: neutralGeometry.closingSpeed,
        defenderOpeningSpeed: -neutralGeometry.opponentClosingSpeed,
        tangentialSpeed: neutralGeometry.tangentialSpeed,
        attacker: neutralGeometry.own,
        attackerMode: 'walk',
        defender: neutralGeometry.opponent,
        defenderMode: 'coast',
        contactRange: neutralGeometry.contactRange - 0.3,
      })
      : null;
    const counterLandsFirst = counterLaunchForecast?.contactFrame != null
      && counterLaunchForecast.contactFrame < opponentFirstCheckFrames;
    evadingOpponentLaunch = !opponentLaunchForecast.connects && !counterLandsFirst;
  }
  const emptyDefence = observeEmptyDefence(player, opponent, controller.emptyDefence);
  // A repeated defence gets one read of each launch. Previously the reactive fallback
  // could roll on every tick of the same startup, even while waiting to react.
  let launchReadSpent = opponentLaunchCommitted && !!controller.launchReadSpent;
  let opponentLaunchNeedsAnswer = opponentParryableThreatening && !evadingOpponentLaunch;
  if (emptyDefence?.count === 2 && opponentLaunchNeedsAnswer) {
    const seenFrames = opponentMoves.launch.startupFrames - secondsToFrames(opponent.launchStartup);
    opponentLaunchNeedsAnswer = !launchReadSpent && canChooseTacticalAction
      && seenFrames >= Math.ceil(profile.reactionDelayFrames / 2);
    if (opponentLaunchNeedsAnswer) {
      launchReadSpent = true;
      const read = nextAiRoll(rngState);
      rngState = read.rngState;
      opponentLaunchNeedsAnswer = read.roll < neutralGame.whiffReadChance;
    }
  }
  // A dunk only pursues a launched target, so walking out of its range beats it.
  const evadingOpponentDunk = neutralGame.spacingChance > 0
    && opponent.dunkStartup > 0
    && opponent.helpless <= 0
    && playerHasControl
    && distance < opponentMoves.dunk.hitRange + 6;
  const strikeCommittedNow = player.launchStartup > 0
    || player.launchActive > 0
    || player.dunkStartup > 0
    || player.dunkActive > 0
    || (specialCreatesStrikeCommitment && (
      player.specialStartup > 0 || player.specialActive > 0
    ));
  const ownStrikeEndedThisFrame = wasStrikeCommitted && !strikeCommittedNow;
  wasStrikeCommitted = strikeCommittedNow;
  const opponentStrikeCommittedNow = opponent.launchStartup > 0
    || opponent.launchActive > 0
    || opponent.dunkStartup > 0
    || opponent.dunkActive > 0
    || ((
      opponentMoves.special.behaviorId === 'special.projectile.v1'
      || opponentMoves.special.behaviorId === 'special.command_grab.v1'
      || opponentMoves.special.behaviorId === 'special.reel_grab.v1'
      || opponentMoves.special.behaviorId === 'special.void_step.v1'
    ) && (
      opponent.specialStartup > 0 || opponent.specialActive > 0
    ));
  const opponentStrikeEndedThisFrame = wasOpponentStrikeCommitted
    && !opponentStrikeCommittedNow;
  wasOpponentStrikeCommitted = opponentStrikeCommittedNow;
  const playerWithoutControl = player.helpless > 0
    || player.stunned > 0
    || player.recovering > 0;
  const playerControlReturnedForCommitment = wasPlayerWithoutControl && !playerWithoutControl;
  wasPlayerWithoutControl = playerWithoutControl;
  const opponentWithoutControl = opponent.helpless > 0
    || opponent.stunned > 0
    || opponent.recovering > 0;
  const opponentControlReturnedThisFrame = wasOpponentWithoutControl && !opponentWithoutControl;
  wasOpponentWithoutControl = opponentWithoutControl;
  if (
    controlReturnedThisFrame
    && behaviorTuning.repositionWeightScale > 0
    && playerHasControl
    && !state.winner
  ) {
    tacticalRepositionOpportunityFramesRemaining = Math.max(
      18,
      profile.reactionDelayFrames + 12,
    );
  }
  if (state.winner || playerWithoutControl || opponentWithoutControl) {
    postCommitmentDecisionFramesRemaining = 0;
  } else if (
    ownStrikeEndedThisFrame
    && behaviorTuning.postCommitmentDecisionScale > 0
    && opponentHasNeutralControl
  ) {
    postCommitmentDecisionFramesRemaining = Math.max(
      postCommitmentDecisionFramesRemaining,
      Math.round(profile.reactionDelayFrames * behaviorTuning.postCommitmentDecisionScale),
    );
  }
  const postCommitmentDecisionActive = postCommitmentDecisionFramesRemaining > 0
    && canChooseTacticalAction;
  if (postCommitmentDecisionActive) {
    postCommitmentDecisionFramesRemaining -= 1;
  }
  const radialSpeed = centerDistance > 0.001
    ? (player.vel.x * player.pos.x + player.vel.y * player.pos.y) / centerDistance
    : 0;
  const lowFuelDanger = player.fuel <= player.maxFuel * 0.2;
  const boundaryRisk = lowFuelDanger
    && centerDistance > ARENA_RADIUS * 0.8
    && radialSpeed > 20;
  if (
    ownStrikeEndedThisFrame
    && behaviorTuning.exchangeRepositionWeightScale > 0
    && playerHasControl
    && !incomingProjectileClose
    && !finishOpportunity
    && !boundaryRisk
    && !state.winner
  ) {
    exchangeRepositionOpportunityFramesRemaining = Math.max(
      18,
      secondsToFrames(player.endLag) + profile.reactionDelayFrames + 12,
    );
  }
  if (
    state.winner
    || !playerHasControl
    || incomingProjectileClose
    || finishOpportunity
    || boundaryRisk
  ) {
    exchangeRepositionOpportunityFramesRemaining = 0;
  }
  const committedFinishThreat = lowFuelDanger
    && (opponent.dunkStartup > 0 || opponent.dunkActive > 0)
    && distance < opponentMoves.dunk.hitRange + 4.5;
  if (
    controlReturnedThisFrame
    && playerHasControl
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && !finishOpportunity
    && !boundaryRisk
    && distance <= 24
    && !state.winner
  ) {
    postControlFirstChoiceFramesRemaining = POST_CONTROL_FIRST_CHOICE_WINDOW_FRAMES;
  }
  const postControlFirstChoiceCancelled = !playerHasControl
    || opponent.helpless > 0
    || opponent.recovering > 0
    || finishOpportunity
    || boundaryRisk
    || distance > 36
    || Boolean(state.winner);
  if (postControlFirstChoiceCancelled) {
    postControlFirstChoiceFramesRemaining = 0;
  }
  const postControlRepeatDashPending = postControlFirstChoiceFramesRemaining > 0
    && lastPostControlFirstChoiceWasDash
    && behaviorTuning.postControlRepeatDashWeightScale < 1
    && specialMove.behaviorId === 'special.movement_dash.v1';
  if (
    controlReturnedThisFrame
    && behaviorTuning.postControlChaseLockFrames > 0
    && playerHasControl
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && !incomingProjectileClose
    && !finishOpportunity
    && !boundaryRisk
    && distance <= 36
    && !state.winner
  ) {
    postControlChaseLockPending = true;
    postControlChaseLockFramesRemaining = 0;
  }
  const postControlChaseLockCancelled = !playerHasControl
    || opponent.helpless > 0
    || opponent.recovering > 0
    || incomingProjectileClose
    || finishOpportunity
    || boundaryRisk
    || distance > 36
    || Boolean(state.winner);
  if (postControlChaseLockCancelled) {
    postControlChaseLockPending = false;
    postControlChaseLockFramesRemaining = 0;
  } else if (postControlChaseLockPending && sharedActionReady) {
    postControlChaseLockPending = false;
    postControlChaseLockFramesRemaining = behaviorTuning.postControlChaseLockFrames;
  } else if (postControlChaseLockFramesRemaining > 0) {
    postControlChaseLockFramesRemaining = sharedActionReady
      ? Math.max(0, postControlChaseLockFramesRemaining - 1)
      : 0;
  }
  const postControlChaseLockActive = postControlChaseLockFramesRemaining > 0;
  if (
    controlReturnedThisFrame
    && behaviorTuning.postControlCounterstepScale > 0
    && playerHasControl
    && opponentHasNeutralControl
    && !opponentOpen
    && !incomingProjectileClose
    && !finishOpportunity
    && !boundaryRisk
    && distance <= 36
    && !state.winner
  ) {
    postControlCounterstepOpportunityFramesRemaining = Math.max(
      1,
      Math.round(
        POST_CONTROL_COUNTERSTEP_OPPORTUNITY_FRAMES
        * behaviorTuning.postControlCounterstepScale,
      ),
    );
  }
  const postControlCounterstepCancelled = !playerHasControl
    || !opponentHasNeutralControl
    || opponentOpen
    || incomingProjectileClose
    || finishOpportunity
    || boundaryRisk
    || Boolean(state.winner);
  if (
    postControlCounterstepCancelled
    && (
      postControlCounterstepOpportunityFramesRemaining > 0
      || postControlCounterstepFramesRemaining > 0
    )
  ) {
    postControlCounterstepOpportunityFramesRemaining = 0;
    postControlCounterstepFramesRemaining = 0;
    postControlCounterstepSeparatedFrames = 0;
    postControlCounterstepActionRequested = false;
  } else if (postControlCounterstepFramesRemaining > 0) {
    postControlCounterstepSeparatedFrames = postControlCounterstepActionRequested
      && separationSpeed >= 0
      ? postControlCounterstepSeparatedFrames + 1
      : 0;
    if (postControlCounterstepSeparatedFrames >= 2) {
      postControlCounterstepFramesRemaining = 0;
      postControlCounterstepSeparatedFrames = 0;
      postControlCounterstepActionRequested = false;
    }
  }
  const postControlCounterstepActive = postControlCounterstepFramesRemaining > 0
    && !postControlCounterstepCancelled;
  const postControlCounterstepDecisionWindow = postControlCounterstepActive
    || postControlCounterstepOpportunityFramesRemaining > 0;
  const projectileLane = specialMove.behaviorId === 'special.projectile.v1'
    && distance > 10
    && distance < specialMove.size.range * 0.82;

  const inPressureBand = distance <= 24;
  const pressureExitThisFrame = wasInPressureBand && !inPressureBand && !state.winner;
  const safeControlReturnOutsidePressure = controlReturnedThisFrame
    && !inPressureBand
    && distance <= behaviorTuning.neutralHoldDistance
    && !finishOpportunity
    && !boundaryRisk
    && !incomingProjectileClose
    && !opponentThreatening;
  wasInPressureBand = inPressureBand;
  if (inPressureBand) {
    neutralHoldFramesRemaining = 0;
    neutralHoldPending = false;
  } else if (
    (pressureExitThisFrame || safeControlReturnOutsidePressure)
    && (pursuitPolicyId === 'neutral_hold' || behaviorTuning.neutralHoldFrames > 0)
    && player.helpless <= 0
    && player.recovering <= 0
    && opponent.helpless <= 0
    && opponent.recovering <= 0
  ) {
    neutralHoldPending = true;
  }
  const playerHasNeutralControl = playerHasControl
    && player.endLag <= 0
    && !hasAttackCommitment(player);
  if (neutralHoldPending && playerHasNeutralControl && opponentHasNeutralControl) {
    neutralHoldFramesRemaining = behaviorTuning.neutralHoldFrames > 0
      ? behaviorTuning.neutralHoldFrames
      : Math.max(
        12,
        Math.round(profile.reactionDelayFrames + profile.postRecoveryDecisionFrames * 0.75),
      );
    neutralHoldPending = false;
  }
  const neutralHoldActive = neutralHoldFramesRemaining > 0
    && playerHasControl
    && opponentHasNeutralControl
    && !state.winner;

  const commitmentCycleEnabled = behaviorTuning.commitmentObserveFrames > 0
    || behaviorTuning.commitmentPressFrames > 0
    || behaviorTuning.commitmentResetFrames > 0;
  let commitmentPhaseStartedThisFrame = false;
  const seededInitiativeOwner: PlayerId = (state.seed & 1) === 0 ? 'P1' : 'P2';
  const oppositeInitiativeOwner = (owner: PlayerId): PlayerId => (
    owner === 'P1' ? 'P2' : 'P1'
  );
  const beginCommitmentRoles = (owner: PlayerId, resetFirst: boolean): void => {
    commitmentInitiativeOwner = owner;
    commitmentPhaseStartedThisFrame = true;
    if (resetFirst && behaviorTuning.commitmentResetFrames > 0) {
      commitmentMode = 'reset';
      commitmentFramesRemaining = behaviorTuning.commitmentResetFrames;
      return;
    }
    const ownsInitiative = playerId === owner;
    const phaseFrames = ownsInitiative
      ? behaviorTuning.commitmentPressFrames
      : behaviorTuning.commitmentObserveFrames;
    commitmentMode = phaseFrames > 0
      ? ownsInitiative ? 'press' : 'observe'
      : 'legacy';
    commitmentFramesRemaining = phaseFrames;
  };
  if (!commitmentCycleEnabled) {
    commitmentMode = 'legacy';
    commitmentFramesRemaining = 0;
    commitmentInitiativeOwner = null;
  } else if (
    state.winner
  ) {
    commitmentMode = 'legacy';
    commitmentFramesRemaining = 0;
  } else if (playerWithoutControl || opponentWithoutControl) {
    commitmentInitiativeOwner = playerWithoutControl && !opponentWithoutControl
      ? toOpponent(playerId)
      : opponentWithoutControl && !playerWithoutControl
        ? playerId
        : commitmentInitiativeOwner ?? seededInitiativeOwner;
    commitmentMode = 'legacy';
    commitmentFramesRemaining = 0;
  } else {
    const p1ControlReturned = playerId === 'P1'
      ? playerControlReturnedForCommitment
      : opponentControlReturnedThisFrame;
    const p2ControlReturned = playerId === 'P2'
      ? playerControlReturnedForCommitment
      : opponentControlReturnedThisFrame;
    const p1StrikeEnded = playerId === 'P1'
      ? ownStrikeEndedThisFrame
      : opponentStrikeEndedThisFrame;
    const p2StrikeEnded = playerId === 'P2'
      ? ownStrikeEndedThisFrame
      : opponentStrikeEndedThisFrame;
    const p1TargetRetainedControl = state.players.P2.helpless <= 0
      && state.players.P2.stunned <= 0
      && state.players.P2.recovering <= 0;
    const p2TargetRetainedControl = state.players.P1.helpless <= 0
      && state.players.P1.stunned <= 0
      && state.players.P1.recovering <= 0;
    const p1WhiffEnded = p1StrikeEnded && p1TargetRetainedControl;
    const p2WhiffEnded = p2StrikeEnded && p2TargetRetainedControl;
    const currentOwner = commitmentInitiativeOwner ?? seededInitiativeOwner;

    if (p1ControlReturned !== p2ControlReturned) {
      beginCommitmentRoles(p1ControlReturned ? 'P1' : 'P2', true);
    } else if (p1ControlReturned && p2ControlReturned) {
      beginCommitmentRoles(oppositeInitiativeOwner(currentOwner), true);
    } else if (clashStartedThisFrame) {
      beginCommitmentRoles(oppositeInitiativeOwner(currentOwner), true);
    } else if (p1WhiffEnded && p2WhiffEnded) {
      beginCommitmentRoles(oppositeInitiativeOwner(currentOwner), false);
    } else if (p1WhiffEnded !== p2WhiffEnded) {
      beginCommitmentRoles(p1WhiffEnded ? 'P2' : 'P1', false);
    } else if (commitmentMode === 'reset' && commitmentFramesRemaining <= 0) {
      beginCommitmentRoles(currentOwner, false);
    } else if (
      (commitmentMode === 'observe' || commitmentMode === 'press')
      && commitmentFramesRemaining <= 0
    ) {
      commitmentMode = 'legacy';
      commitmentFramesRemaining = 0;
    } else if (
      commitmentMode === 'legacy'
      && (commitmentInitiativeOwner === null || pressureExitThisFrame)
      && playerHasNeutralControl
      && opponentHasNeutralControl
    ) {
      beginCommitmentRoles(currentOwner, false);
    }
  }
  const commitmentObserveActive = commitmentMode === 'observe'
    && playerHasNeutralControl
    && !state.winner;
  const commitmentPressActive = commitmentMode === 'press'
    && playerHasControl
    && opponentHasNeutralControl
    && !state.winner;
  const commitmentResetActive = commitmentMode === 'reset'
    && playerHasControl
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && !state.winner;
  const sharedCommitmentResetDecisionFrame = commitmentResetActive
    && playerHasNeutralControl
    && opponentHasNeutralControl
    && player.parry <= 0
    && opponent.parry <= 0;
  if (
    opponentControlReturnedThisFrame
    && behaviorTuning.opponentControlReturnObserveFrames > 0
    && playerHasControl
    && !state.winner
  ) {
    opponentControlReturnObserveFramesRemaining = behaviorTuning.opponentControlReturnObserveFrames;
  }
  const opponentControlReturnObserveActive = opponentControlReturnObserveFramesRemaining > 0
    && playerHasNeutralControl
    && opponentHasNeutralControl
    && !state.winner;
  const commitmentOffenseSuppressed = commitmentObserveActive
    || commitmentResetActive
    || opponentControlReturnObserveActive;
  if (
    !commitmentPhaseStartedThisFrame
    && commitmentFramesRemaining > 0
    && (
      commitmentObserveActive
      || commitmentPressActive
      || sharedCommitmentResetDecisionFrame
    )
  ) {
    commitmentFramesRemaining -= 1;
  }

  const hasLaunchStartupDisadvantage = playerMoves.launch.startupFrames
    > opponentMoves.launch.startupFrames;
  if (
    controlReturnedThisFrame
    && behaviorTuning.postRecoveryDefenseFrames > 0
    && playerHasControl
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && distance <= 24
    && hasLaunchStartupDisadvantage
  ) {
    postRecoveryDefenseFramesRemaining = behaviorTuning.postRecoveryDefenseFrames;
    postRecoveryThreatParryAttempted = false;
  }
  const postRecoveryDefenseActive = postRecoveryDefenseFramesRemaining > 0
    && playerHasControl
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && !state.winner;

  if (
    controlReturnedThisFrame
    && effectivePostControlSteeringFrames > 0
    && playerHasControl
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && distance <= (packagePostControlSpacingFrames > 0 ? 36 : 24)
    && !state.winner
  ) {
    postControlSteeringFramesRemaining = effectivePostControlSteeringFrames;
  }

  const recoveryPostureTriggered = controlReturnedThisFrame
    && (recoveryPolicyId !== 'legacy' || behaviorTuning.postRecoverySpacingFrames > 0);
  const clashPostureTriggered = clashStartedThisFrame
    && (clashPolicyId !== 'legacy' || behaviorTuning.postClashSpacingFrames > 0);
  if (
    (recoveryPostureTriggered || clashPostureTriggered)
    && playerHasControl
    && !state.winner
  ) {
    const durationRoll = nextAiRoll(recoveryRngState);
    recoveryRngState = durationRoll.rngState;
    const modeRoll = nextAiRoll(recoveryRngState);
    recoveryRngState = modeRoll.rngState;
    const escapeRoll = nextAiRoll(recoveryRngState);
    recoveryRngState = escapeRoll.rngState;
    const configuredPostureFrames = recoveryPostureTriggered
      ? behaviorTuning.postRecoverySpacingFrames
      : behaviorTuning.postClashSpacingFrames;
    postRecoveryFramesRemaining = configuredPostureFrames > 0
      ? configuredPostureFrames
      : Math.max(
        1,
        Math.round(profile.postRecoveryDecisionFrames * (0.75 + durationRoll.roll * 0.5)),
      );
    const retreatChance = clamp01(
      profile.postRecoveryRetreatChance + behaviorTuning.postEventRetreatChanceOffset,
    );
    postRecoveryMode = distance <= 24 || modeRoll.roll < retreatChance
      ? 'retreat'
      : 'orbit';
    const escapeRangeMultiplier = distance <= 12 ? 1 : distance <= 24 ? 0.55 : 0;
    const configuredRecoveryEscape = behaviorTuning.postRecoverySpacingFrames > 0
      && behaviorTuning.postRecoverySuperBoostChance > 0;
    const recoveryEscapeChance = recoveryPolicyId === 'evasive'
      ? clamp01(
        profile.postRecoverySuperBoostChance + behaviorTuning.postRecoverySuperBoostChance,
      )
      : behaviorTuning.postRecoverySuperBoostChance;
    postRecoveryUseSuperBoost = recoveryPostureTriggered
      && (recoveryPolicyId === 'evasive' || configuredRecoveryEscape)
      && escapeRoll.roll < recoveryEscapeChance * escapeRangeMultiplier;
    reactionFramesRemaining = Math.max(reactionFramesRemaining, postRecoveryFramesRemaining);
  }
  const postRecoveryDecisionActive = postRecoveryFramesRemaining > 0
    && playerHasControl
    && opponent.helpless <= 0
    && opponent.recovering <= 0;
  // The automatic defensive read starts once recovery permits effective steering.
  if (effectivePostControlSteeringFrames === 0 && playerHasControl && player.endLag > 0) {
    postControlSteeringFramesRemaining = controller.postControlSteeringFramesRemaining ?? 0;
  }
  const postControlSteeringActive = postControlSteeringFramesRemaining > 0
    && !postRecoveryDecisionActive
    && playerHasControl
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && (effectivePostControlSteeringFrames > 0 || (
      !finishOpportunity && (!opponentOpen || distance > pressureDistance + profile.riskAppetite * 1.4)
    ))
    && !state.winner;
  const tacticalRepositionActive = tacticalRepositionFramesRemaining > 0
    && playerHasNeutralControl
    && opponentHasNeutralControl
    && !incomingProjectileClose
    && !opponentOpen
    && !finishOpportunity
    && !boundaryRisk
    && !state.winner;
  if (tacticalRepositionFramesRemaining > 0 && !tacticalRepositionActive) {
    tacticalRepositionFramesRemaining = 0;
    // Reposition owns both locks while active. Cancelling for a threat or finish
    // must not leave the fighter unable to take the action that caused the cancel.
    decisionLockFrames = 0;
    reactionFramesRemaining = 0;
  }

  if (maneuverFramesRemaining <= 0) {
    const maneuverRoll = nextAiRoll(rngState);
    rngState = maneuverRoll.rngState;
    strafeSign = maneuverRoll.roll < 0.5 ? -1 : 1;
    maneuverFramesRemaining = Math.round(18 + (1 - profile.errorRate) * 18 + maneuverRoll.roll * 12);
  }

  // Neutral game. Risk appetite is weighed against both fighters' resources:
  // press an opponent that is low on fuel or out of launch breaks, and play
  // for their commitment when this fighter's own resources are short.
  const neutralAggression = clamp01(
    profile.riskAppetite
    + neutralGame.resourceAwareness * (
      (1 - opponentFuelRatio) * 0.3
      - (1 - fuelRatio) * 0.3
      + (opponent.launchBreaks <= 0 ? 0.2 : 0)
      - (player.launchBreaks <= 0 ? 0.12 : 0)
      + (player.launchBreaks - opponent.launchBreaks) * 0.04
    ),
  );
  const ownMotion = neutralGeometry.own;
  // Ordinary boost locks its direction when it starts. A held boost that no
  // longer points at the opponent is released so the next one re-aims.
  const boostAlignment = player.boostActive
    ? player.boostDir.x * dirX + player.boostDir.y * dirY
    : 1;
  const boostReady = (player.boostActive && boostAlignment >= 0.94)
    || (!player.boostActive && player.cool.boost <= 0);
  const boostFuelled = playerMoves.boost.holdFuelPerSecond <= 0 || player.fuel > 0;
  // Keep a fuel reserve before boosting, unless holding boost costs nothing.
  const boostAffordable = (reserveRatio: number): boolean => (
    playerMoves.boost.holdFuelPerSecond <= 0 || player.fuel > player.maxFuel * reserveRatio
  );
  const opponentParryFrames = secondsToFrames(opponent.parry);
  // Super boost maneuvers. Ordinary boost locks onto the opponent, so super
  // boost is the only fast way to go anywhere else. It is paid for only above
  // a reserve of one dunk's fuel (one and a half for a resource-aware
  // fighter), and used more freely the more fuel is spare above that.
  const superBoostChaseSpeed = state.tuning.superBoostHoldSpeed
    * playerStats.superBoostSpeedMultiplier
    * playerMoves.superBoost.holdSpeedMultiplier;
  const superBoostStartCost = playerMoves.superBoost.startFuelCost
    * state.tuning.superBoostFuelMultiplier
    * playerStats.superFuelMultiplier;
  const superBoostSpareFuel = player.fuel - superBoostStartCost * 2 - player.maxFuel
    * state.tuning.dunkRecoveryFuelFraction
    * playerStats.dunkRecoveryFuelMultiplier
    * (1 + neutralGame.resourceAwareness * 0.5);
  const superBoostUse = neutralGame.superBoostChance
    * clamp01(superBoostSpareFuel / (player.maxFuel * 0.25));
  const opponentChaseable = opponent.helpless > 0 || opponent.recovering > 0 || opponentReleaseStaggered;
  // Retreats and zigzags only work if the super boost keeps pace with the
  // opponent's ordinary boost; a slower fighter is simply run down.
  const superBoostOutpaces = superBoostChaseSpeed > neutralGeometry.opponent.boostSpeed * 0.9;
  // The older straight-line chase and pressure rules spend super boost only
  // for a fighter that uses it freely. A cautious one (Rookie, Cadet) closes
  // on free ordinary boost, about as fast in a straight line; its mistakes
  // used to release those super boosts within a few frames anyway.
  const straightSuperBoost = neutralGame.superBoostChance > 0.3;
  const superBoostStartable = superBoostUse > 0
    && playerHasNeutralControl
    && player.superBoost <= 0
    && superBoostRecommitFrames <= 0
    && superBoostStartsSinceTacticalAction < 2
    && !opponentChaseable
    && !finishOpportunity
    && !incomingProjectileClose;
  // A maneuver ends when its time is up, its super boost has ended (or did not
  // start), control is lost, the opponent opens up, or a wrap has crossed.
  if (
    superBoostPlanFrames <= 0
    || player.superBoost <= 0
    || !playerHasControl
    || opponentChaseable
    || finishOpportunity
    || (superBoostPlan === 'wrap' && distance > ARENA_RADIUS)
  ) {
    superBoostPlan = 'none';
  }

  // Chase a launch for the dunk. Launches are short, so predict the flight
  // (release, release stagger, and any wrap) and steer for the earliest point
  // this fighter can reach. The chase is worth playing only if a dunk can be
  // active there before the opponent regains control.
  const chaseTargetOpen = !state.winner && (opponent.helpless > 0 || opponentReleaseStaggered);
  const chaseFlight = chaseTargetOpen
    ? predictLaunchFlight(state, toOpponent(playerId), 180)
    : null;
  const chaseDunkFrames = secondsToFrames(player.endLag) + playerMoves.dunk.startupFrames + 1;
  const planChase = (speed: number) => chaseFlight && planLaunchIntercept(
    state,
    playerId,
    chaseFlight,
    speed,
    playerMoves.dunk.hitRange - 0.5,
    chaseDunkFrames,
  );
  // Super boost costs fuel, so it joins a chase only when boost alone cannot
  // reach the dunk and the fighter can afford it.
  const boostChase = planChase(ownMotion.boostSpeed);
  const superBoostChase = boostChase && !boostChase.inTime
    && superBoostChaseSpeed > ownMotion.boostSpeed
    && fuelRatio > 0.12 + neutralGame.resourceAwareness * 0.1
    ? planChase(superBoostChaseSpeed)
    : null;
  const chaseUsesSuperBoost = superBoostChase?.inTime ?? false;
  const chaseIntercept = chaseUsesSuperBoost ? superBoostChase : boostChase;
  const chaseDunkable = chaseIntercept?.inTime ?? false;
  // Finishes are always chased this way; other launches per the chase read.
  const interceptChase = (chaseSkilled || finishOpportunity) && chaseIntercept !== null;
  // Relaunching a staggered opponent only restarts its flight, unless the
  // tuning makes each launch cost fuel.
  const relaunchIntoStagger = opponentReleaseStaggered
    && state.tuning.launchFuelDamageFraction <= 0;

  // Whiff punish: an opponent in end lag or stun after a whiff, parry, or
  // blocked commitment, or still in a slow dunk startup. One skill roll per
  // window; the response waits for the fighter's reaction delay and is taken
  // only when the launch (or a dunk on a stunned target, which no launch break
  // can escape) lands before the opponent can act again.
  const opponentDunkStartupFrames = opponent.dunkStartup > 0
    ? secondsToFrames(opponent.dunkStartup)
    : 0;
  const opponentCommittedOtherThanDunkStartup = opponent.launchStartup > 0
    || opponent.launchActive > 0
    || opponent.dunkActive > 0
    || opponent.specialStartup > 0
    || opponent.specialActive > 0;
  const opponentLockFrames = Math.max(
    secondsToFrames(Math.max(opponent.stunned, opponent.endLag)),
    opponentDunkStartupFrames,
  );
  // A parry whose window outlasts its end lag protects the whole recovery.
  // A launch break's own stun is the price of escaping, not an opening: its
  // reset already separates the fighters, so it is left alone. The release
  // stagger belongs to the launch chase, which plays it for a dunk.
  const opponentPunishable = !state.winner
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && !opponentCommittedOtherThanDunkStartup
    && !(opponent.stunned > 0 && opponent.breakFlash > 0)
    && !opponentReleaseStaggered
    && opponentLockFrames > opponentParryFrames + 1;
  if (!opponentPunishable) {
    punishWindowFrames = 0;
    punishAccepted = false;
  } else {
    punishWindowFrames += 1;
    if (punishWindowFrames === 1) {
      // The same roll also decides whether the punish may start a super boost.
      const punishRoll = rollNeutral();
      punishAccepted = punishRoll < neutralGame.punishChance;
      punishSuperBoost = punishRoll < neutralGame.punishChance * neutralGame.superBoostChance;
    }
    // A fighter always follows up its own Reel's catch.
    if (player.specialDidConnect) {
      punishAccepted = true;
    }
  }
  // A dunk has no pursuit against a target that is not launched, so it only
  // punishes a stun from inside its range.
  const punishCanStrike = profile.actionWeights.launch > 0
    || (
      profile.actionWeights.dunk > 0
      && opponent.stunned > 0
      && distance < playerMoves.dunk.hitRange + 2
    );
  const punishControl = opponentPunishable && punishAccepted && punishCanStrike;
  const punishBoost = boostReady && boostFuelled && distance > neutralGeometry.contactRange;
  // Super boost steers in on a punish: a running maneuver carries on into the
  // opening, and one may start when ordinary boost is not ready.
  const punishSuper = distance > neutralGeometry.contactRange
    && (player.superBoost > 0 || (!punishBoost && punishSuperBoost && superBoostStartable));
  const punishMotion = punishSuper ? { ...ownMotion, boostSpeed: superBoostChaseSpeed } : ownMotion;
  const punishClosingSpeed = Math.max(
    1,
    (punishBoost || punishSuper ? punishMotion.boostSpeed : ownMotion.terminalWalkSpeed)
      - (opponent.stunned > 0 ? 0 : neutralGeometry.opponent.terminalWalkSpeed),
  );
  const punishArrivalFrames = Math.max(
    ownMotion.launchStartupFrames + 1,
    Math.ceil(Math.max(0, distance - neutralGeometry.contactRange) / punishClosingSpeed * 60),
  ) + secondsToFrames(player.endLag);
  const punishActive = punishControl
    && punishWindowFrames > profile.reactionDelayFrames
    && playerHasControl
    && !hasAttackCommitment(player)
    && !finishOpportunity
    && punishArrivalFrames <= opponentLockFrames - 1;
  const punishForecast = punishActive && profile.actionWeights.launch > 0
    ? forecastLaunchContact({
      distance,
      attackerClosingSpeed: neutralGeometry.closingSpeed,
      defenderOpeningSpeed: -neutralGeometry.opponentClosingSpeed,
      tangentialSpeed: neutralGeometry.tangentialSpeed,
      attacker: punishMotion,
      attackerMode: punishBoost || punishSuper ? 'boost' : 'walk',
      attackerBoostAlignment: punishSuper ? 1 : boostAlignment,
      defender: neutralGeometry.opponent,
      defenderMode: opponent.stunned > 0 ? 'locked' : 'retreat',
      contactRange: neutralGeometry.contactRange - 0.3,
    })
    : null;
  const punishDunkReady = punishActive
    && profile.actionWeights.dunk > 0
    && opponent.stunned > 0
    && opponentLockFrames >= playerMoves.dunk.startupFrames + 2
    && distance < playerMoves.dunk.hitRange - 0.6
    && Math.hypot(opponent.vel.x - player.vel.x, opponent.vel.y - player.vel.y) < 8
    && player.cool.dunk <= 0;
  const punishLaunchReady = !punishDunkReady
    && punishForecast !== null
    && punishForecast.contactFrame !== null
    && punishForecast.contactFrame <= opponentLockFrames - 1
    && punishForecast.contactFrame >= opponentParryFrames;

  // Spacing plans run only while both fighters are free to play neutral.
  // Low fuel, a depleted target, finishes, and projectile kits keep their
  // dedicated navigation.
  const neutralSpacingContext = neutralGame.spacingChance > 0
    && !state.winner
    && playerHasControl
    && !hasAttackCommitment(player)
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && !finishOpportunity
    && !opponentNearDepleted
    && !(lowFuelRetreat && distance < pressureDistance + 4.5)
    && specialMove.behaviorId !== 'special.projectile.v1'
    && distance <= neutralGeometry.opponentBoostLaunchReach + 12;
  if (!neutralSpacingContext) {
    neutralPlan = 'none';
    neutralPlanFramesRemaining = 0;
  }
  const spacingDistance = (margin: number): number => Math.max(
    neutralGeometry.separationFloor + 1.5,
    neutralGeometry.opponentWalkLaunchReach + margin,
  );
  // Feints and rushes start their boost from the same distance, so the
  // approach alone does not reveal which is coming. A feint is sized so its
  // brake drift stops just outside the opponent's walk-in reach.
  const boostStep = ownMotion.boostSpeed / 60;
  const boostBrakeTravel = estimateBoostBrakeTravel(ownMotion);
  const feintStopDistance = spacingDistance(0.8);
  const approachStartDistance = feintStopDistance + boostBrakeTravel + boostStep * 4;
  if (
    neutralSpacingContext
    && neutralPlan === 'probe'
    && distance <= neutralTargetDistance + 0.35
    && neutralPlanFramesRemaining > 8
  ) {
    // Dwell briefly at the edge of the opponent's reach before stepping out or committing.
    neutralPlanFramesRemaining = 3 + Math.round(rollNeutral() * 5);
  }
  if (
    neutralSpacingContext
    && player.endLag > 0
    && (neutralPlan === 'probe' || neutralPlan === 'feint' || neutralPlan === 'rush')
  ) {
    // Back off while recovering from an own whiff rather than pressing in.
    neutralPlan = 'space';
    neutralTargetDistance = Math.max(neutralTargetDistance, spacingDistance(3.5));
    neutralPlanFramesRemaining = Math.max(neutralPlanFramesRemaining, secondsToFrames(player.endLag) + 6);
  }
  if (neutralSpacingContext && (neutralPlan === 'none' || neutralPlanFramesRemaining <= 0)) {
    const afterProbe = neutralPlan === 'probe';
    if (neutralPlan === 'space' || neutralPlan === 'probe' || neutralPlan === 'feint') {
      neutralPatience += 1;
    }
    const patienceBonus = Math.min(0.5, neutralPatience * 0.1);
    const spacingRoll = rollNeutral();
    if (player.endLag > 0 && spacingRoll < neutralGame.spacingChance) {
      neutralPlan = 'space';
      neutralTargetDistance = spacingDistance(3.5 + rollNeutral() * 2);
      neutralPlanFramesRemaining = secondsToFrames(player.endLag) + 6;
    } else if (
      player.endLag > 0
      || (!afterProbe && spacingRoll >= neutralGame.spacingChance * (1 - patienceBonus))
    ) {
      neutralPlan = 'direct';
      neutralPlanFramesRemaining = 45 + Math.round(rollNeutral() * 45);
    } else {
      const spaceWeight = afterProbe
        ? 1.2 - neutralAggression * 0.7
        : 1.1 - neutralAggression * 0.5;
      const probeWeight = afterProbe || distance > spacingDistance(9)
        ? 0
        : neutralGame.probeWeight * (0.6 + neutralAggression * 0.6);
      const feintWeight = afterProbe || boostStep <= 0
        ? 0
        : neutralGame.feintWeight;
      const rushWeight = distance > Math.max(neutralGeometry.boostLaunchReach, approachStartDistance) + 6
        ? 0
        : neutralGame.rushWeight
          * (0.4 + neutralAggression)
          * (1 + patienceBonus * 2)
          * (afterProbe ? 1.6 : 1);
      const planRoll = rollNeutral() * (spaceWeight + probeWeight + feintWeight + rushWeight);
      const shapeRoll = rollNeutral();
      if (planRoll < spaceWeight) {
        neutralPlan = 'space';
        neutralTargetDistance = spacingDistance(
          1.2 + shapeRoll * 3.2 + (1 - neutralAggression) * 1.5,
        );
        neutralPlanFramesRemaining = 12 + neutralGame.strafeHoldMinFrames + Math.round(
          shapeRoll * (neutralGame.strafeHoldMaxFrames - neutralGame.strafeHoldMinFrames),
        );
      } else if (planRoll < spaceWeight + probeWeight) {
        neutralPlan = 'probe';
        neutralTargetDistance = Math.max(
          neutralGeometry.separationFloor + 0.4,
          neutralGeometry.opponentWalkLaunchReach - 0.6 - shapeRoll * 1.2,
        );
        neutralPlanFramesRemaining = 30;
      } else if (planRoll < spaceWeight + probeWeight + feintWeight) {
        neutralPlan = 'feint';
        neutralApproachStarted = false;
        neutralTargetDistance = approachStartDistance + shapeRoll * 1.5;
        neutralPlanFramesRemaining = 75;
      } else {
        // Half of rushes first set up from the feint distance; the rest go now.
        neutralPlan = 'rush';
        neutralApproachStarted = shapeRoll >= 0.5 || distance >= approachStartDistance - 1;
        neutralTargetDistance = approachStartDistance;
        neutralPlanFramesRemaining = neutralApproachStarted ? 36 : 75;
      }
      if (
        neutralPlan !== 'probe'
        && superBoostStartable
        && superBoostOutpaces
        && !punishActive
        && distance > spacingDistance(1)
        && distance < approachStartDistance + 8
        && rollNeutral() < superBoostUse * (
          neutralPlan === 'space' ? neutralGame.positioningWeight * 0.25 : neutralGame.feintWeight * 2
        )
      ) {
        // Make the feint, rush or spacing a zigzag on super boost, to bait a
        // commitment and punish it. It steers in to the edge of the
        // opponent's reach, switches sides across its line, and leaves.
        neutralApproachStarted = true;
        superBoostPlan = 'zigzag';
        superBoostPlanFrames = 24 + Math.round(rollNeutral() * 6);
        superBoostSide = neutralStrafeSign;
        neutralPlanFramesRemaining = superBoostPlanFrames;
      }
    }
  }
  if (
    neutralSpacingContext
    && (neutralPlan === 'feint' || neutralPlan === 'rush')
    && !neutralApproachStarted
    && Math.abs(distance - neutralTargetDistance) <= 1.5
    && boostReady
  ) {
    neutralApproachStarted = true;
    if (neutralPlan === 'feint') {
      // The opponent's own approach shortens the room the feint has.
      const opponentApproachStep = Math.max(0, neutralGeometry.opponentClosingSpeed) / 60;
      neutralBoostFramesRemaining = boostStep > 0
        ? clamp(
          Math.floor(
            (distance - feintStopDistance - boostBrakeTravel - opponentApproachStep * 10)
              / (boostStep + opponentApproachStep),
          ),
          2,
          8,
        )
        : 0;
      neutralPlanFramesRemaining = neutralBoostFramesRemaining + 16;
    } else {
      neutralPlanFramesRemaining = 36;
    }
  }
  if (neutralSpacingContext && neutralStrafeFramesRemaining <= 0) {
    // Orbit unpredictably, but lean toward the side that keeps a retreat open
    // or, with an active well, that launches the opponent toward its core.
    const positioning = resolveNeutralPositioning(state, playerId);
    const followPosition = positioning.preferredStrafeSign !== 0
      && rollNeutral() < neutralGame.positioningWeight;
    neutralStrafeSign = followPosition
      ? positioning.preferredStrafeSign as -1 | 1
      : rollNeutral() < 0.5 ? -1 : 1;
    neutralStrafeFramesRemaining = neutralGame.strafeHoldMinFrames + Math.round(
      rollNeutral() * (neutralGame.strafeHoldMaxFrames - neutralGame.strafeHoldMinFrames),
    );
  }
  if (neutralPlan === 'space' && reelRespectDistance > neutralTargetDistance) {
    neutralTargetDistance = reelRespectDistance;
  }
  const neutralSpacingPlanActive = neutralSpacingContext
    && neutralPlan !== 'none'
    && neutralPlan !== 'direct';
  const neutralApproachSetup = neutralSpacingPlanActive
    && (neutralPlan === 'feint' || neutralPlan === 'rush')
    && !neutralApproachStarted;
  const neutralFeintBoosting = neutralSpacingPlanActive
    && neutralPlan === 'feint'
    && neutralApproachStarted
    && neutralBoostFramesRemaining > 0;
  if (neutralPlan !== 'feint' && !(player.launchStartup > 0 || player.launchActive > 0)) {
    neutralBoostFramesRemaining = 0;
  }
  const neutralRushBoosting = neutralSpacingPlanActive
    && neutralPlan === 'rush'
    && neutralApproachStarted
    && boostReady
    && boostFuelled
    && !(player.boostActive && separationSpeed > 2);
  // A rush (boost, super boost, or dash closing faster than a walk) is read
  // once as it starts. A less experienced fighter is more likely to answer it
  // early with a parry or Guard, which a feint can bait. Guard's longer
  // protected window makes that read a little safer, so Guard users take it
  // more often.
  const opponentRushing = neutralGeometry.opponentClosingSpeed
    > neutralGeometry.opponent.terminalWalkSpeed * 1.4;
  const guardAnswerReady = specialMove.behaviorId === 'special.block_guard.v1'
    && player.cool.special <= 0
    && player.fuel >= specialFuelCost
    && profile.actionWeights.special > 0;
  if (
    opponentRushing
    && !wasOpponentRushing
    && neutralGame.spacingChance > 0
    && distance <= neutralGeometry.opponentBoostLaunchReach + 10
  ) {
    opponentRushRead = rollNeutral()
      < (guardAnswerReady ? 0.3 : 0.15) + (1 - neutralGame.whiffReadChance) * 0.5;
  } else if (!opponentRushing) {
    opponentRushRead = false;
  }
  wasOpponentRushing = opponentRushing;
  // Time the answer so its protected window is centred on the rush's arrival.
  const rushAnswerLeadFrames = guardAnswerReady
    ? specialMove.timing.startupFrames + (specialMove.block?.guardFrames ?? 0) * 0.5
    : playerMoves.parry.startupFrames + playerMoves.parry.activeFrames * 0.5;
  const rushClosingSpeed = neutralGeometry.opponentClosingSpeed + neutralGeometry.closingSpeed;
  const rushArrivalFrames = rushClosingSpeed > 1
    ? Math.max(0, distance - neutralGeometry.contactRange) / rushClosingSpeed * 60
    : Number.POSITIVE_INFINITY;
  // Escape on super boost, as part of spacing play. Sidestep a rush not read
  // for a parry or Guard while there is still time to clear it; ordinary boost
  // cannot turn after it. Retreat from a close control return, if the super
  // boost outruns the opponent's boost. Slip out of a corner with the
  // opponent between this fighter and the centre, or, with positional sense,
  // wrap out of it. An opponent that is open is punished instead.
  const rushDodgeable = opponentRushing
    && !opponentRushRead
    && neutralGeometry.closingSpeed < ownMotion.terminalWalkSpeed
    && distance < neutralGeometry.opponentBoostLaunchReach + 4
    && rushArrivalFrames < 14
    && rushArrivalFrames * superBoostChaseSpeed > (neutralGeometry.contactRange + 1) * 60;
  const cornered = centerDistance > ARENA_RADIUS * 0.74
    && dirX * toCenterX + dirY * toCenterY > 0.4
    && distance > neutralGeometry.opponentWalkLaunchReach
    && distance < neutralGeometry.opponentBoostLaunchReach + 8;
  const retreatable = controlReturnedThisFrame
    && distance < neutralGeometry.opponentBoostLaunchReach + 6
    && superBoostOutpaces;
  const escapeUrgency = rushDodgeable ? 0.3 : !opponentHasNeutralControl ? 0 : retreatable ? 0.8 : cornered ? 0.05 : 0;
  if (
    superBoostPlan === 'none'
    && superBoostStartable
    && neutralSpacingPlanActive
    && !punishActive
    && escapeUrgency > 0
    && rollNeutral() < escapeUrgency * superBoostUse
  ) {
    superBoostPlan = rushDodgeable
      ? 'escape'
      : retreatable
        ? 'retreat'
        : superBoostSpareFuel > 12 && rollNeutral() < neutralGame.positioningWeight * 0.6
          ? 'wrap'
          : 'escape';
    superBoostPlanFrames = superBoostPlan === 'wrap' ? 30 : 16 + Math.round(rollNeutral() * 10);
    // Slip out toward the centre side of the opponent, or along the strafe near the centre.
    superBoostSide = centerDistance < ARENA_RADIUS * 0.4
      ? neutralStrafeSign
      : dirX * toCenterY - dirY * toCenterX < 0 ? -1 : 1;
  }
  // In spacing play a launch is pressed only when the forecast says it lands:
  // a boost rush, or a counter-poke against an opponent walking into reach. A
  // super boost maneuver presses none of its own; it leaves openings to the
  // punish, which carries the running super boost in.
  let neutralLaunchWanted = false;
  let neutralLaunchReason: string | null = null;
  if (
    neutralSpacingPlanActive
    && superBoostPlan === 'none'
    && !neutralFeintBoosting
    && !opponentCommittedAttack
    && !relaunchIntoStagger
    && profile.actionWeights.launch > 0
  ) {
    const neutralLaunchForecast = forecastLaunchContact({
      distance,
      attackerClosingSpeed: neutralGeometry.closingSpeed,
      defenderOpeningSpeed: -neutralGeometry.opponentClosingSpeed,
      tangentialSpeed: neutralGeometry.tangentialSpeed,
      attacker: ownMotion,
      attackerMode: neutralRushBoosting ? 'boost' : 'walk',
      attackerBoostAlignment: boostAlignment,
      defender: neutralGeometry.opponent,
      defenderMode: 'coast',
      contactRange: neutralGeometry.contactRange - (neutralRushBoosting ? 0.4 : 0.8),
    });
    if (
      neutralLaunchForecast.connects
      && (neutralLaunchForecast.contactFrame ?? 0) >= opponentParryFrames
    ) {
      neutralLaunchWanted = true;
      neutralLaunchReason = neutralRushBoosting ? 'boost_rush' : 'counter_poke';
    }
  }
  // A dunk-recovery target is still carried away from the attacker; a
  // whiff-aware fighter launches at it only when the forecast reaches.
  const recoveryLaunchWhiffs = opponent.recovering > 0
    && neutralGame.whiffReadChance >= 0.5
    && !forecastLaunchContact({
      distance,
      attackerClosingSpeed: neutralGeometry.closingSpeed,
      defenderOpeningSpeed: -neutralGeometry.opponentClosingSpeed,
      tangentialSpeed: neutralGeometry.tangentialSpeed,
      attacker: ownMotion,
      attackerMode: 'walk',
      defender: neutralGeometry.opponent,
      defenderMode: 'carried',
      contactRange: neutralGeometry.contactRange - 0.3,
    }).connects;
  // Spacing play owns the launch decision in neutral, including an opening
  // the fighter did not recognise; an accepted punish owns it against an
  // opening. The original reactive rules still answer a committed launch that
  // is not being stepped out of.
  const neutralLaunchControl = punishControl
    || superBoostPlan !== 'none'
    || (neutralSpacingPlanActive && !(opponentLaunchCommitted && !evadingOpponentLaunch));
  // Designer-enabled commitment probes keep their own navigation.
  const experimentalCommitmentWindowActive = opponentControlReturnObserveActive
    || commitmentResetActive
    || commitmentObserveActive
    || commitmentPressActive;
  const launchCarryActive = neutralBoostFramesRemaining > 0
    && (player.launchStartup > 0 || player.launchActive > 0)
    && playerHasControl
    && opponent.helpless <= 0;
  const neutralPositioning = neutralSpacingPlanActive
    || superBoostPlan !== 'none'
    || evadingOpponentLaunch
    || evadingOpponentDunk
    ? resolveNeutralPositioning(state, playerId)
    : null;
  const neutralTangentX = -dirY * neutralStrafeSign;
  const neutralTangentY = dirX * neutralStrafeSign;
  const anticipateRush = neutralLaunchControl
    && !punishControl
    && !opponentReelThreat
    && opponentRushRead
    && opponentRushing
    && !opponentLaunchCommitted
    && rushArrivalFrames <= rushAnswerLeadFrames;

  // A telegraphed Reel can be launched through when the launch lands before the arms do
  // (specials resolve first in a frame, so it must land a frame earlier); otherwise it is
  // stepped out of.
  const reelCounterLaunch = opponentReelSeen
    && player.cool.launch <= 0
    && player.endLag <= 0
    && !hasAttackCommitment(player)
    && profile.actionWeights.launch > 0
    && (forecastLaunchContact({
      distance,
      attackerClosingSpeed: neutralGeometry.closingSpeed,
      defenderOpeningSpeed: -neutralGeometry.opponentClosingSpeed,
      tangentialSpeed: neutralGeometry.tangentialSpeed,
      attacker: ownMotion,
      attackerMode: 'walk',
      defender: neutralGeometry.opponent,
      defenderMode: 'coast',
      contactRange: neutralGeometry.contactRange - 0.3,
    }).contactFrame ?? Number.POSITIVE_INFINITY) < opponentReelFramesLeft;
  const reelEvasionActive = opponentReelSeen && !reelCounterLaunch && !hasAttackCommitment(player);

  const applyTacticalRepositionMovement = (): void => {
    movementIntent = 'tactical_reposition';
    const targetDistance = Math.max(28, pressureDistance + 17);
    const rangeBias = clampAxis((distance - targetDistance) / 10) * 0.52;
    const centerBias = centerDistance > ARENA_RADIUS * 0.72 ? 0.82 : 0.16;
    input.moveX = clampAxis(
      dirX * rangeBias + tangentX * 0.9 + toCenterX * centerBias,
    );
    input.moveY = clampAxis(
      dirY * rangeBias + tangentY * 0.9 + toCenterY * centerBias,
    );
    input.boost = false;
    input.superBoost = false;
  };

  if (incomingProjectileClose) {
    movementIntent = 'projectile_evade';
    input.moveX = clampAxis(-projectileThreat.incomingDirY * strafeSign + toCenterX * 0.55);
    input.moveY = clampAxis(projectileThreat.incomingDirX * strafeSign + toCenterY * 0.55);
    input.boost = incomingProjectileUrgent && player.fuel > player.maxFuel * 0.08;
  } else if (reelEvasionActive) {
    // Out of the Reel's arc: across its aim on the side already taken, and back out of its
    // range. Ordinary boost locks onto the opponent, so only a super boost gets clear
    // faster than a walk; a fighter that uses it freely does.
    movementIntent = 'bait_evade';
    const aimX = opponent.specialDir.x;
    const aimY = opponent.specialDir.y;
    const across = aimY * dirX - aimX * dirY;
    const side = Math.abs(across) > 0.02 ? Math.sign(across) : neutralStrafeSign;
    const centerBias = centerDistance > ARENA_RADIUS * 0.72 ? 0.5 : 0;
    input.moveX = clampAxis(-aimY * side * 0.9 - dirX * 0.45 + toCenterX * centerBias);
    input.moveY = clampAxis(aimX * side * 0.9 - dirY * 0.45 + toCenterY * centerBias);
    input.boost = false;
    input.superBoost = neutralGame.superBoostChance >= 0.3
      && (player.superBoost > 0 || superBoostStartable);
  } else if (launchCarryActive) {
    // Keep a boosted launch travelling through startup so the forecast holds.
    // A super boost carries on, since ordinary boost cannot restart at once.
    movementIntent = punishWindowFrames > 0 ? 'whiff_punish' : 'neutral_rush';
    input.moveX = dirX;
    input.moveY = dirY;
    input.superBoost = player.superBoost > 0;
    input.boost = !input.superBoost && boostFuelled;
  } else if (postRecoveryDecisionActive) {
    movementIntent = 'post_event_spacing';
    const retreatBias = postRecoveryMode === 'retreat' ? -1 : -0.18;
    const orbitBias = postRecoveryMode === 'retreat' ? 0.28 : 0.94;
    const centerBias = centerDistance > ARENA_RADIUS * 0.72 ? 0.72 : 0.28;
    input.moveX = clampAxis(
      dirX * retreatBias + tangentX * orbitBias + toCenterX * centerBias,
    );
    input.moveY = clampAxis(
      dirY * retreatBias + tangentY * orbitBias + toCenterY * centerBias,
    );
    input.superBoost = postRecoveryUseSuperBoost
      && player.superBoost <= 0
      && player.fuel > player.maxFuel * 0.3;
  } else if (postControlSteeringActive) {
    movementIntent = 'post_event_spacing';
    const retreatBias = distance < 18 ? -0.92 : -0.62;
    const orbitBias = distance < 18 ? 0.46 : 0.7;
    const centerBias = centerDistance > ARENA_RADIUS * 0.72 ? 1.05 : 0.24;
    input.moveX = clampAxis(
      dirX * retreatBias + tangentX * orbitBias + toCenterX * centerBias,
    );
    input.moveY = clampAxis(
      dirY * retreatBias + tangentY * orbitBias + toCenterY * centerBias,
    );
  } else if (tacticalRepositionActive) {
    applyTacticalRepositionMovement();
  } else if (neutralHoldActive) {
    movementIntent = 'neutral_hold';
    const rangeBias = clampAxis((distance - behaviorTuning.neutralHoldDistance) / 12) * 0.34;
    const centerBias = centerDistance > ARENA_RADIUS * 0.72 ? 0.72 : 0;
    input.moveX = clampAxis(dirX * rangeBias + tangentX * 0.94 + toCenterX * centerBias);
    input.moveY = clampAxis(dirY * rangeBias + tangentY * 0.94 + toCenterY * centerBias);
  } else if (interceptChase && chaseIntercept && chaseFlight) {
    if (chaseDunkable) {
      // Steer for the predicted intercept. Ordinary boost locks onto the
      // opponent's current position, so it is held only while that lines up
      // with the intercept; super boost steers.
      movementIntent = 'finish_chase';
      const aimX = chaseIntercept.aimX - player.pos.x;
      const aimY = chaseIntercept.aimY - player.pos.y;
      const aimDistance = Math.hypot(aimX, aimY);
      const aimDirX = aimDistance > 0.001 ? aimX / aimDistance : dirX;
      const aimDirY = aimDistance > 0.001 ? aimY / aimDistance : dirY;
      const stillClosing = aimDistance > playerMoves.dunk.hitRange - 1;
      input.moveX = clampAxis(aimDirX);
      input.moveY = clampAxis(aimDirY);
      // Holding boost costs a fraction of a unit of fuel a second, so any
      // fuel left is worth spending on a chase that can end the round.
      input.boost = stillClosing
        && aimDirX * dirX + aimDirY * dirY > 0.9
        && boostFuelled;
      input.superBoost = chaseUsesSuperBoost
        && stillClosing
        && aimDistance > playerMoves.dunk.hitRange + 3;
    } else {
      // A launch that cannot be reached is not chased: wait just outside the
      // opponent's reach from where it will recover, ready for neutral.
      movementIntent = 'neutral_spacing';
      const settle = chaseFlight.path[chaseFlight.path.length - 1] ?? opponent.pos;
      const toSettleX = settle.x - player.pos.x;
      const toSettleY = settle.y - player.pos.y;
      const toSettle = Math.hypot(toSettleX, toSettleY);
      // Close in or back off along the line to it, easing over the last few units.
      const approach = toSettle > 0.001
        ? clampAxis((toSettle - neutralGeometry.opponentWalkLaunchReach - 2.5) / 3) / toSettle
        : 0;
      input.moveX = clampAxis(toSettleX * approach + toCenterX * 0.1);
      input.moveY = clampAxis(toSettleY * approach + toCenterY * 0.1);
    }
  } else if (opponent.helpless > 0 || finishOpportunity) {
    movementIntent = 'finish_chase';
    input.moveX = clampAxis(chaseDirX * 0.96 + toCenterX * 0.08);
    input.moveY = clampAxis(chaseDirY * 0.96 + toCenterY * 0.08);
    input.boost = distance > playerMoves.dunk.hitRange + 1.5
      && boostAffordable(finishOpportunity ? 0.03 : 0.1);
    input.superBoost = straightSuperBoost
      && distance > playerMoves.dunk.hitRange + (finishOpportunity ? 3 : 7)
      && player.fuel > player.maxFuel * (finishOpportunity ? 0.12 : 0.34)
      && (finishOpportunity || !lowFuel);
  } else if (opponent.recovering > 0) {
    movementIntent = 'recovery_chase';
    input.moveX = clampAxis(dirX * 0.92 + toCenterX * 0.15);
    input.moveY = clampAxis(dirY * 0.92 + toCenterY * 0.15);
    input.boost = distance > playerMoves.dunk.hitRange + 2 && boostAffordable(0.1);
  } else if (punishActive && !experimentalCommitmentWindowActive) {
    movementIntent = 'whiff_punish';
    input.moveX = dirX;
    input.moveY = dirY;
    input.superBoost = punishSuper;
    input.boost = punishBoost && !punishSuper && player.fuel > player.maxFuel * 0.02;
  } else if (superBoostPlan !== 'none') {
    // Steer the maneuver around the opponent: an escape slips out sideways, a
    // wrap heads straight out through the boundary, and a zigzag swings in to
    // the edge of the opponent's walk-in reach, across its line and back, then
    // out. The zigzag baits a launch, parry or Guard; any whiff is punished
    // with the super boost still running.
    const zigzag = superBoostPlan === 'zigzag';
    const zigzagLeg = zigzag && superBoostPlanFrames > 8;
    movementIntent = zigzag ? 'super_boost_zigzag' : 'super_boost_escape';
    const side = zigzagLeg && superBoostPlanFrames <= 16 ? -superBoostSide : superBoostSide;
    const inward = zigzagLeg
      ? clampAxis((distance - neutralGeometry.opponentWalkLaunchReach - 1.5) / 4)
      : superBoostPlan === 'escape' ? -0.35 : -1;
    const wrap = superBoostPlan === 'wrap';
    input.moveX = clampAxis(wrap
      ? -toCenterX
      : dirX * inward - dirY * side + (neutralPositioning?.hazardBiasX ?? 0));
    input.moveY = clampAxis(wrap
      ? -toCenterY
      : dirY * inward + dirX * side + (neutralPositioning?.hazardBiasY ?? 0));
    input.superBoost = true;
  } else if ((evadingOpponentLaunch || evadingOpponentDunk) && !experimentalCommitmentWindowActive) {
    // Step straight out of a strike that cannot reach, keeping a little drift.
    // Momentum toward the opponent bleeds off fastest with no input at all.
    movementIntent = 'bait_evade';
    if (neutralGeometry.closingSpeed <= ownMotion.terminalWalkSpeed) {
      const hazardX = neutralPositioning?.hazardBiasX ?? 0;
      const hazardY = neutralPositioning?.hazardBiasY ?? 0;
      input.moveX = clampAxis(-dirX * 0.94 + neutralTangentX * 0.3 + hazardX * 0.5);
      input.moveY = clampAxis(-dirY * 0.94 + neutralTangentY * 0.3 + hazardY * 0.5);
    }
  } else if (opponentNearDepleted || (pressLowFuelOpponent && !neutralSpacingPlanActive)) {
    movementIntent = 'depleted_target_pressure';
    input.moveX = clampAxis(dirX * 0.9 + tangentX * 0.18 + toCenterX * 0.12);
    input.moveY = clampAxis(dirY * 0.9 + tangentY * 0.18 + toCenterY * 0.12);
    // Boosting into the opponent during own end lag only bounces off it.
    input.boost = distance > pressureDistance * 0.78
      && player.endLag <= 0
      && boostAffordable(0.04);
    input.superBoost = straightSuperBoost
      && distance > pressureDistance + 8
      && player.fuel > player.maxFuel * 0.16;
  } else if (lowFuelRetreat && distance < pressureDistance + 4.5) {
    movementIntent = 'low_fuel_retreat';
    input.moveX = clampAxis(-dirX * 0.82 + tangentX * 0.45 + toCenterX * 0.3);
    input.moveY = clampAxis(-dirY * 0.82 + tangentY * 0.45 + toCenterY * 0.3);
    // Ordinary boost locks onto the opponent unless tuning lets held movement
    // steer it, so it only helps this retreat when that steering points away.
    const retreatInputLength = Math.hypot(input.moveX, input.moveY);
    const boostSteerAuthority = clamp01(state.tuning.committedLocomotionInputAuthority);
    const escapeBoostInward = (1 - boostSteerAuthority) + boostSteerAuthority * (
      retreatInputLength > 0
        ? (input.moveX * dirX + input.moveY * dirY) / retreatInputLength
        : 0
    );
    input.boost = escapeBoostInward < 0 && player.fuel > player.maxFuel * 0.07;
  } else if (opponentControlReturnObserveActive) {
    movementIntent = 'commitment_observe';
    const targetDistance = Math.max(24, pressureDistance + 12);
    const retreatBias = distance < targetDistance
      ? -clamp01((targetDistance - distance) / 12) * 0.55
      : 0;
    const centerBias = centerDistance > ARENA_RADIUS * 0.72 ? 0.72 : 0.18;
    input.moveX = clampAxis(
      dirX * retreatBias + tangentX * 0.88 + toCenterX * centerBias,
    );
    input.moveY = clampAxis(
      dirY * retreatBias + tangentY * 0.88 + toCenterY * centerBias,
    );
  } else if (commitmentResetActive) {
    movementIntent = 'commitment_reset';
    const resetDistance = Math.max(27, pressureDistance + 17);
    const retreatBias = distance < resetDistance || separationSpeed < 0 ? -0.82 : 0;
    const centerBias = centerDistance > ARENA_RADIUS * 0.72 ? 0.72 : 0;
    input.moveX = clampAxis(
      dirX * retreatBias + tangentX * 0.72 + toCenterX * centerBias,
    );
    input.moveY = clampAxis(
      dirY * retreatBias + tangentY * 0.72 + toCenterY * centerBias,
    );
  } else if (commitmentObserveActive) {
    movementIntent = 'commitment_observe';
    const targetDistance = Math.max(27, pressureDistance + 17);
    const deepPressure = distance < 24;
    const rangeBias = clampAxis((distance - targetDistance) / 10) * (deepPressure ? 0.82 : 0.34);
    const orbitBias = deepPressure ? 0.58 : 0.9;
    const centerBias = centerDistance > ARENA_RADIUS * 0.72 ? 0.72 : 0;
    input.moveX = clampAxis(
      dirX * rangeBias + tangentX * orbitBias + toCenterX * centerBias,
    );
    input.moveY = clampAxis(
      dirY * rangeBias + tangentY * orbitBias + toCenterY * centerBias,
    );
  } else if (commitmentPressActive) {
    movementIntent = 'commitment_press';
    input.moveX = clampAxis(dirX * 0.82 + tangentX * 0.34 + toCenterX * 0.12);
    input.moveY = clampAxis(dirY * 0.82 + tangentY * 0.34 + toCenterY * 0.12);
    input.boost = distance > pressureDistance + 8
      && player.fuel > player.maxFuel * (0.12 - profile.riskAppetite * 0.05);
  } else if (neutralSpacingPlanActive) {
    const hazardX = neutralPositioning?.hazardBiasX ?? 0;
    const hazardY = neutralPositioning?.hazardBiasY ?? 0;
    if ((neutralPlan === 'rush' && !neutralApproachSetup) || neutralFeintBoosting) {
      // Feints and rushes share the same boost approach until a rush commits.
      movementIntent = neutralPlan === 'rush' ? 'neutral_rush' : 'neutral_feint';
      input.moveX = dirX;
      input.moveY = dirY;
      input.boost = neutralPlan === 'rush' ? neutralRushBoosting : boostFuelled;
    } else if (
      neutralPlan === 'feint'
      && !neutralApproachSetup
      && neutralGeometry.closingSpeed > ownMotion.terminalWalkSpeed
    ) {
      // An aborted boost stops fastest with no input, before stepping back out.
      movementIntent = 'neutral_feint';
    } else {
      if (neutralPlan === 'feint' && !neutralApproachSetup) {
        // Step back out after the aborted approach.
        neutralTargetDistance = spacingDistance(4.5);
      }
      movementIntent = neutralPlan === 'probe'
        ? 'neutral_probe'
        : neutralPlan === 'feint' && !neutralApproachSetup
          ? 'neutral_feint'
          : 'neutral_spacing';
      // Give extra room to an opponent that is rushing in rather than walking.
      const targetDistance = neutralPlan === 'probe'
        ? neutralTargetDistance
        : neutralTargetDistance + (opponentRushing ? 3 : 0);
      const rangeBias = clampAxis((distance - targetDistance) / 2.5)
        * (neutralPlan === 'probe' ? 0.95 : 0.8);
      const orbitBias = neutralPlan === 'probe' ? 0.35 : 0.85;
      input.moveX = clampAxis(dirX * rangeBias + neutralTangentX * orbitBias + hazardX * 0.6);
      input.moveY = clampAxis(dirY * rangeBias + neutralTangentY * orbitBias + hazardY * 0.6);
    }
  } else if (specialMove.behaviorId === 'special.projectile.v1' && friendlyProjectileCount > 0) {
    movementIntent = 'projectile_spacing';
    input.moveX = clampAxis(-dirX * 0.28 + tangentX * 0.82 + toCenterX * 0.25);
    input.moveY = clampAxis(-dirY * 0.28 + tangentY * 0.82 + toCenterY * 0.25);
  } else if (distance > pressureDistance + 5.5) {
    movementIntent = 'long_range_approach';
    const inwardBias = 0.92 * neutralApproachScale;
    const orbitBias = 0.16 + neutralApproachReduction * 0.76;
    input.moveX = clampAxis(dirX * inwardBias + tangentX * orbitBias);
    input.moveY = clampAxis(dirY * inwardBias + tangentY * orbitBias);
    // Ordinary boost is free and about as fast in a straight line, so the
    // approach does not pay for super boost; zigzags use it from closer in.
    input.boost = distance > neutralBoostDistance
      && player.fuel > player.maxFuel * (0.12 - profile.riskAppetite * 0.05);
  } else if (distance > pressureDistance * 0.64) {
    movementIntent = 'mid_range_orbit';
    const inwardBias = 0.55 * neutralApproachScale;
    const orbitBias = 0.6 + neutralApproachReduction * 0.32;
    input.moveX = clampAxis(dirX * inwardBias + tangentX * orbitBias + toCenterX * 0.15);
    input.moveY = clampAxis(dirY * inwardBias + tangentY * orbitBias + toCenterY * 0.15);
  } else {
    movementIntent = 'close_range_orbit';
    const closeRangeRetreat = specialMove.behaviorId === 'special.projectile.v1' || lowFuel || opponent.parry > 0;
    const closeRangeBias = closeRangeRetreat
      ? -0.42
      : 0.1 * neutralApproachScale;
    input.moveX = clampAxis(dirX * closeRangeBias + tangentX * 0.92 + toCenterX * 0.22);
    input.moveY = clampAxis(dirY * closeRangeBias + tangentY * 0.92 + toCenterY * 0.22);
  }

  // A maneuver another branch has taken over from is dropped.
  const superBoostCommitted = movementIntent.startsWith('super_boost');
  if (!superBoostCommitted) {
    superBoostPlan = 'none';
  }

  const mistakeSample = nextAiRoll(rngState);
  rngState = mistakeSample.rngState;
  const shouldMakeMistake = !finishOpportunity && mistakeSample.roll < profile.errorRate;
  if (shouldMakeMistake) {
    // A mistake wobbles a maneuver's or punish's steering but does not let go
    // of its paid super boost: a release ends the boost at once, wasting the
    // start cost (the older approach and chase rules still let go).
    input.superBoost &&= player.superBoost > 0
      && (superBoostCommitted || movementIntent === 'whiff_punish');
    movementIntent = 'mistake_drift';
    const driftSample = nextAiRoll(rngState);
    rngState = driftSample.rngState;
    const drift = driftSample.roll < 0.5 ? -1 : 1;
    input.moveX = clampAxis(input.moveX * 0.3 + tangentX * drift * 0.7 - dirX * 0.25);
    input.moveY = clampAxis(input.moveY * 0.3 + tangentY * drift * 0.7 - dirY * 0.25);
    input.boost = false;
  }

  if (!playerHasControl) {
    movementIntent = 'uncontrolled';
    input.moveX = 0;
    input.moveY = 0;
    input.boost = false;
    input.superBoost = false;
  }

  // A committed dunk on a launched or staggered target keeps the steering its
  // forecast assumed; an intercept chase steers itself until then.
  const ownDunkCommitted = player.dunkStartup > 0 || player.dunkActive > 0;
  if (playerHasControl && (
    (opponent.fuel <= 0 && finishOpportunity && movementIntent === 'finish_chase' && !interceptChase)
    || (ownDunkCommitted && (opponent.fuel <= 0 || chaseTargetOpen))
  )) {
    movementIntent = 'finish_chase';
    Object.assign(input, finishChaseInput(state, playerId,
      superBoostRecommitFrames <= 0 && superBoostStartsSinceTacticalAction < 2));
  }
  if (dunkCommitReady && finishOpportunity) {
    dunkCommitReady = canInterceptFinish(state, playerId, input);
  } else if (!finishOpportunity && chaseSkilled && chaseTargetOpen) {
    // A played chase dunks when a forecast of the real simulation lands it
    // before the opponent recovers, in flight or during the release stagger.
    // The forecast only runs once the intercept is within a dunk's timing.
    dunkCommitReady = canChooseTacticalAction
      && player.cool.dunk <= 0
      && profile.actionWeights.dunk > 0
      && chaseDunkable
      && (chaseIntercept?.interceptFrame ?? Number.POSITIVE_INFINITY)
        <= playerMoves.dunk.startupFrames + playerMoves.dunk.activeFrames + 2
      && canInterceptFinish(state, playerId, input);
  }
  const unsafePostControlDash = postControlFirstChoiceFramesRemaining > 0
    && distance <= 24
    && ((opponentHasNeutralControl && opponent.cool.launch <= 0) || opponentLaunchCommitted)
    && opponent.endLag <= 0 && opponent.stunned <= 0
    && !finishOpportunity
    && input.moveX * dirX + input.moveY * dirY > 0.05
    && specialMove.behaviorId === 'special.movement_dash.v1'
    && player.cool.special <= 0 && player.fuel >= specialFuelCost;

  let naturalRecoveryImminent = false;
  let urgentBreak = false;
  let plannedBreak = false;
  let breakSelectionRoll: number | null = null;
  let breakWeight = 0;
  if (!state.winner && player.helpless > 0 && player.launchBreaks > 0) {
    const helplessSpeed = Math.hypot(player.vel.x, player.vel.y);
    const naturalReleaseSpeed = state.tuning.boostHoldSpeed
      * playerStats.boostSpeedMultiplier
      * playerMoves.boost.holdSpeedMultiplier
      * state.tuning.helplessReleaseSpeedRatio;
    naturalRecoveryImminent = player.helpless <= 0.45
      || helplessSpeed <= naturalReleaseSpeed * 1.12;
    urgentBreak = boundaryRisk || committedFinishThreat;
    if (launchBreakAwaitsThreat) {
      // Spend the break only into a committed dunk or relaunch that can reach:
      // the break then also leaves that commitment to whiff. The last break is
      // kept for a dunk that would empty the tank.
      const chaseThreat = (
        (opponent.dunkStartup > 0 || opponent.dunkActive > 0)
        && distance < opponentMoves.dunk.hitRange
          + opponentMoves.dunk.startupPursuitSpeed * opponent.dunkStartup + 3
      ) || (opponentLaunchCommitted && distance < opponentThreatRange);
      const dunkRecoveryCost = player.maxFuel
        * state.tuning.dunkRecoveryFuelFraction
        * playerStats.dunkRecoveryFuelMultiplier;
      plannedBreak = chaseThreat
        && (launchBreakPlanned || player.fuel <= dunkRecoveryCost * 2)
        && (player.launchBreaks >= 2 || player.fuel <= dunkRecoveryCost * 1.25);
    } else {
      plannedBreak = launchBreakPlanned
        && launchBreakDelayFramesRemaining <= 0
        && !naturalRecoveryImminent;
    }
    if (urgentBreak || plannedBreak) {
      const breakRoll = nextAiRoll(rngState);
      rngState = breakRoll.rngState;
      breakSelectionRoll = breakRoll.roll;
      const urgencyMultiplier = boundaryRisk
        ? 1.1
        : committedFinishThreat
          ? 1
          : 0.72 + profile.riskAppetite * 0.18;
      breakWeight = clamp01(profile.actionWeights.breakLaunch * urgencyMultiplier);
      if (breakRoll.roll < breakWeight) {
        input.breakLaunch = true;
      }
    }
  }

  if (dunkCommitReady) {
    input.dunk = true;
  }

  const decisionLockAtDecision = decisionLockFrames;
  const reactionFramesAtDecision = reactionFramesRemaining;
  if (
    reelCounterLaunch
    && !shouldMakeMistake
    && !input.dunk
    && canChooseTacticalAction
  ) {
    input.launch = true;
    decisionLockFrames = Math.max(2, Math.round(2 + (1 - profile.riskAppetite) * 3));
    reactionFramesRemaining = profile.reactionDelayFrames;
  }
  // Back from its own Void Step behind the opponent, a fighter launches straight out of the
  // arrival, unless a parry, or a guard that faces it, would turn the launch aside: that it
  // waits out.
  let voidStepFollowUp = false;
  if (ownVoidStepArriving && player.cool.launch <= 0 && profile.actionWeights.launch > 0) {
    const toPlayerX = -dirX;
    const toPlayerY = -dirY;
    const guardDir = opponent.guardDir;
    const guarded = guardDir !== undefined && (guardDir.x !== 0 || guardDir.y !== 0);
    const defenceFaces = opponent.parry > 0 && (
      !guarded
      || guardDir!.x * toPlayerX + guardDir!.y * toPlayerY
        >= cosDegrees(opponentMoves.special.block?.arcDegrees ?? 180)
    );
    if (
      !defenceFaces
      && opponent.helpless <= 0
      && opponent.recovering <= 0
      && distance <= neutralGeometry.contactRange + 1.2
    ) {
      voidStepFollowUp = true;
      input.launch = true;
      input.special = false;
      input.dunk = false;
      input.parry = false;
      input.moveX = clampAxis(dirX);
      input.moveY = clampAxis(dirY);
    }
  }
  // A zoner's slow launch is a read, not a poke: it meets a rush so the launch goes active
  // as the rusher arrives in its reach (one roll as the rush crosses that line).
  const slowLaunchZoner = specialMove.behaviorId === 'special.projectile.v1'
    && playerMoves.launch.startupFrames >= 12;
  const tollArrivalFrames = rushClosingSpeed > 1
    ? Math.max(0, distance - (player.radius + opponent.radius + playerMoves.launch.reach)) / rushClosingSpeed * 60
    : Number.POSITIVE_INFINITY;
  // It only takes an opening the launch reaches before the opponent can act again.
  const slowLaunchLands = opponentLockFrames >= playerMoves.launch.startupFrames + 1
    && distance <= player.radius + opponent.radius + playerMoves.launch.reach + 0.5;
  if (
    slowLaunchZoner
    && opponentRushing
    && !shouldMakeMistake
    && canChooseTacticalAction
    && player.cool.launch <= 0
    && player.endLag <= 0
    && !hasAttackCommitment(player)
    && profile.actionWeights.launch > 0
    && opponent.helpless <= 0
    && opponent.recovering <= 0
    && tollArrivalFrames <= playerMoves.launch.startupFrames + 1
    && tollArrivalFrames > playerMoves.launch.startupFrames - 1
    && !input.special
    && !input.parry
    && rollNeutral() < neutralGame.whiffReadChance
  ) {
    input.launch = true;
    input.dunk = false;
    decisionLockFrames = Math.max(2, Math.round(2 + (1 - profile.riskAppetite) * 3));
    reactionFramesRemaining = profile.reactionDelayFrames;
  }
  // Facing a Void Step, a fighter free to act may read its arrival: one roll per step, as the
  // void is about to end, for a parry that covers the arrival and the launch out of it.
  if (
    opponentInVoid
    && opponentVoidFramesLeft === VOID_STEP_READ_LEAD_FRAMES
    && !shouldMakeMistake
    && canChooseTacticalAction
    && player.parry <= 0
    && profile.actionWeights.parry > 0
    && !input.launch
    && !input.special
    && !input.dunk
  ) {
    if (rollNeutral() < neutralGame.whiffReadChance * VOID_STEP_READ_SHARE) {
      input.parry = true;
      decisionLockFrames = Math.max(2, Math.round(2 + (1 - profile.riskAppetite) * 3));
      reactionFramesRemaining = profile.reactionDelayFrames;
    }
  }
  let committedLaunchGuardRoll: number | null = null;
  let committedLaunchGuardTriggered = false;
  if (
    opponentLaunchStartedThisFrame
    && opponentLaunchThreatening
    && behaviorTuning.committedLaunchGuardChance > 0
    && opponent.launchStartup + Number.EPSILON >= framesToSeconds(specialMove.timing.startupFrames)
    && !shouldMakeMistake
    && !input.dunk
    && canChooseTacticalAction
    && specialMove.behaviorId === 'special.block_guard.v1'
    && player.cool.special <= 0
    && player.fuel >= specialFuelCost
  ) {
    const guardSample = nextAiRoll(recoveryRngState);
    recoveryRngState = guardSample.rngState;
    committedLaunchGuardRoll = guardSample.roll;
    committedLaunchGuardTriggered = guardSample.roll < behaviorTuning.committedLaunchGuardChance;
    if (committedLaunchGuardTriggered) {
      input.special = true;
      input.launch = false;
      input.dunk = false;
      input.parry = false;
      decisionLockFrames = Math.max(2, Math.round(2 + (1 - profile.riskAppetite) * 3));
      reactionFramesRemaining = profile.reactionDelayFrames;
    }
  }
  let postRecoveryDefensiveSpecialRoll: number | null = null;
  let postRecoveryDefensiveSpecialTriggered = false;
  if (
    controlReturnedThisFrame
    && postRecoveryDefenseActive
    && behaviorTuning.postRecoveryDefensiveSpecialChance > 0
    && !shouldMakeMistake
    && !input.dunk
    && !input.special
    && canChooseTacticalAction
    && decisionLockFrames <= 0
    && reactionFramesRemaining <= 0
    && specialMove.behaviorId === 'special.block_guard.v1'
    && player.cool.special <= 0
    && player.fuel >= specialFuelCost
    && !opponentThreatening
  ) {
    const defensiveSpecialSample = nextAiRoll(recoveryRngState);
    recoveryRngState = defensiveSpecialSample.rngState;
    postRecoveryDefensiveSpecialRoll = defensiveSpecialSample.roll;
    postRecoveryDefensiveSpecialTriggered = defensiveSpecialSample.roll
      < behaviorTuning.postRecoveryDefensiveSpecialChance;
    if (postRecoveryDefensiveSpecialTriggered) {
      input.special = true;
      decisionLockFrames = Math.max(2, Math.round(2 + (1 - profile.riskAppetite) * 3));
      reactionFramesRemaining = profile.reactionDelayFrames;
    }
  }
  let postRecoveryThreatParryRoll: number | null = null;
  let postRecoveryThreatParryTriggered = false;
  if (
    postRecoveryDefenseActive
    && !postRecoveryThreatParryAttempted
    && behaviorTuning.postRecoveryThreatParryChance > 0
    && !shouldMakeMistake
    && !input.dunk
    && !input.special
    && canChooseTacticalAction
    && decisionLockFrames <= 0
    && reactionFramesRemaining <= 0
    && player.parry <= 0
    && (opponentParryableThreatening || incomingProjectileUrgent)
  ) {
    const threatParrySample = nextAiRoll(recoveryRngState);
    recoveryRngState = threatParrySample.rngState;
    postRecoveryThreatParryAttempted = true;
    postRecoveryThreatParryRoll = threatParrySample.roll;
    postRecoveryThreatParryTriggered = threatParrySample.roll
      < behaviorTuning.postRecoveryThreatParryChance;
    if (postRecoveryThreatParryTriggered) {
      input.parry = true;
      decisionLockFrames = Math.max(2, Math.round(2 + (1 - profile.riskAppetite) * 3));
      reactionFramesRemaining = profile.reactionDelayFrames;
    }
  }

  let launchReady = false;
  let specialReady = false;
  let dunkReady = dunkCommitReady;
  let parryReady = false;
  let repositionReady = false;
  let launchWeight = 0;
  let specialWeight = 0;
  let dunkWeight = dunkCommitReady
    ? profile.actionWeights.dunk * (0.9 + profile.riskAppetite * 0.45)
    : 0;
  let parryWeight = 0;
  let repositionWeight = 0;
  let repositionSelected = false;
  let exchangeRepositionDeclined = false;
  let selectionRoll: number | null = null;
  let postControlRepeatDashWeightApplied = false;
  const exchangeRepositionDecisionActive = exchangeRepositionOpportunityFramesRemaining > 0
    && tacticalRepositionOpportunityFramesRemaining <= 0;
  const repositionOpportunityWeightScale = Math.max(
    tacticalRepositionOpportunityFramesRemaining > 0
      ? behaviorTuning.repositionWeightScale
      : 0,
    exchangeRepositionOpportunityFramesRemaining > 0
      ? behaviorTuning.exchangeRepositionWeightScale
      : 0,
  );

  // A guard user facing a zoner (Vanguard v the Bell) lances only in reach: one thrown from
  // outside it whiffs into the zoner's parry. In reach it goes in while the zoner is busy (a
  // shot's startup, an end lag), and otherwise gambles on beating the parry each frame with
  // chance 1 - whiffReadChance, so the better it reads, the longer it waits for the opening.
  const guardVersusZoner = specialMove.behaviorId === 'special.block_guard.v1'
    && opponentMoves.special.behaviorId === 'special.projectile.v1';
  const zonerInReach = guardVersusZoner
    && distance <= neutralGeometry.contactRange + ZONER_REACH_SLACK;
  let zonerGamble = false;
  if (zonerInReach && !opponentOpen) {
    const gambleRoll = nextAiRoll(rngState);
    rngState = gambleRoll.rngState;
    zonerGamble = gambleRoll.roll < (1 - neutralGame.whiffReadChance);
  }

  // Pressing a low-fuel opponent keeps the original approach, but a
  // whiff-aware fighter launches when the forecast lands (including at the
  // end of a boost) rather than whenever it is inside pressure range.
  const pressureLaunchForecast = !neutralLaunchControl
    && neutralGame.whiffReadChance >= 0.5
    && (opponentNearDepleted || pressLowFuelOpponent);
  const pressureLaunchLands = pressureLaunchForecast
    && opponent.helpless <= 0
    && forecastLaunchContact({
      distance,
      attackerClosingSpeed: neutralGeometry.closingSpeed,
      defenderOpeningSpeed: -neutralGeometry.opponentClosingSpeed,
      tangentialSpeed: neutralGeometry.tangentialSpeed,
      // Assume boost speed only for a boost that is actually running or able
      // to start; a running super boost is carried through the launch.
      attacker: player.superBoost > 0
        ? { ...ownMotion, boostSpeed: superBoostChaseSpeed }
        : ownMotion,
      attackerMode: player.superBoost > 0 || (input.boost && boostReady) ? 'boost' : 'walk',
      attackerBoostAlignment: player.superBoost > 0 ? 1 : boostAlignment,
      defender: neutralGeometry.opponent,
      defenderMode: 'coast',
      contactRange: neutralGeometry.contactRange - 0.5,
    }).connects;
  if (
    !shouldMakeMistake
    && !input.dunk
    && !input.parry
    && !input.special
    && decisionLockFrames <= 0
    && reactionFramesRemaining <= 0
    && canChooseTacticalAction
    && !postCommitmentDecisionActive
    && !postRecoveryDecisionActive
    && !neutralHoldActive
    && !commitmentOffenseSuppressed
  ) {
    launchReady = player.cool.launch <= 0
      && opponent.helpless <= 0
      && (
        neutralLaunchControl
          ? punishControl ? punishLaunchReady : neutralLaunchWanted
          : (
            guardVersusZoner
              ? zonerInReach && (opponentOpen || zonerGamble)
              : pressureLaunchForecast
                ? pressureLaunchLands
                : distance < pressureDistance + profile.riskAppetite * 1.4
          )
            && opponent.parry <= 0
            && !recoveryLaunchWhiffs
            && !relaunchIntoStagger
      )
      && !incomingProjectileUrgent
      && !postRecoveryDefenseActive
      && (!postControlSteeringActive || opponentLaunchThreatening)
      && !opponentInVoid;
    // Boost outpaces the dash, whose recovery would also stall a chase.
    const movementDashSuppressed = (
      postControlSteeringActive
      || unsafePostControlDash
      || postControlChaseLockActive
      || postControlCounterstepDecisionWindow
      || neutralLaunchControl
      || chaseTargetOpen
    ) && specialMove.behaviorId === 'special.movement_dash.v1';
    specialReady = player.cool.special <= 0
      && player.fuel >= specialFuelCost
      && !movementDashSuppressed;
    dunkReady = dunkCommitReady || (punishControl && punishDunkReady);
    parryReady = player.parry <= 0
      && (opponentLaunchNeedsAnswer || incomingProjectileUrgent);
    if (anticipateRush && !parryReady) {
      // Answer the read rush now; a feint leaves this answer to whiff. A guard
      // that roots him is kept for what is surely coming; the parry reads.
      if (guardAnswerReady && (specialMove.block?.moveMultiplier ?? 1) >= 1) {
        input.special = true;
      } else if (player.parry <= 0 && profile.actionWeights.parry > 0) {
        input.parry = true;
      }
      if (input.special || input.parry) {
        launchReady = false;
        specialReady = false;
        parryReady = false;
        decisionLockFrames = Math.max(2, Math.round(2 + (1 - profile.riskAppetite) * 3));
        reactionFramesRemaining = profile.reactionDelayFrames;
      }
    }
    const repositionTargetDistance = Math.max(28, pressureDistance + 17);
    repositionReady = repositionOpportunityWeightScale > 0
      && opponentHasNeutralControl
      && !opponentOpen
      && !incomingProjectileClose
      && !finishOpportunity
      && !boundaryRisk
      && distance <= repositionTargetDistance + 12;

    // A guard rises too slowly for a projectile this close, so a guard user parries it too.
    if (parryReady && incomingProjectileUrgent) {
      input.parry = true;
      decisionLockFrames = Math.max(2, Math.round(2 + (1 - profile.riskAppetite) * 3));
      reactionFramesRemaining = profile.reactionDelayFrames;
    } else {
      const distancePressure = clamp01(1 - distance / (pressureDistance + 4));
      launchWeight = launchReady
        ? profile.actionWeights.launch
          * (0.28 + distancePressure + profile.riskAppetite * 0.22)
          * (opponentOpen ? 1.18 : 1)
          * (opponentNearDepleted ? 2.4 : 1)
          * (slowLaunchZoner ? (slowLaunchLands ? 1.2 : 0) : 1)
        : 0;

      specialWeight = 0;
      if (specialReady) {
        switch (specialMove.behaviorId) {
          case 'special.projectile.v1': {
            // A projectile flies at where the target is as it spawns and never homes, so it
            // is fired where the target can't step out of its line in the flight time: held
            // in a commitment, or moving mostly along the line (still, or coming in).
            const shot = specialMove.projectile;
            const flightFrames = specialMove.timing.startupFrames + 1
              + (shot && shot.speed > 0 ? (Math.max(0, distance - player.radius) / shot.speed) * 60 : 0);
            const sideways = Math.abs(opponent.vel.y * dirX - opponent.vel.x * dirY) * (flightFrames / 60);
            const shotLands = shot !== undefined && (
              opponentLockFrames >= flightFrames
              || sideways < (opponent.radius + shot.hitRadius) * 0.8
            );
            specialWeight = profile.actionWeights.special
              * (projectileLane ? 1.15 : 0.2)
              * (friendlyProjectileCount === 0 ? 1 : 0.18)
              * (incomingProjectileClose ? 0.25 : 1)
              * (shotLands ? 1 : 0);
            break;
          }
          case 'special.movement_dash.v1':
            specialWeight = profile.actionWeights.special
              * ((distance > 7 && distance < specialMove.size.range + 4) ? 0.82 : 0.18)
              * (opponentOpen ? 1.35 : 1)
              * (lowFuel ? 0.45 : 1)
              * (commitmentPressActive && launchReady ? 0.18 : 1);
            if (postControlRepeatDashPending && specialWeight > 0) {
              specialWeight *= behaviorTuning.postControlRepeatDashWeightScale;
              postControlRepeatDashWeightApplied = true;
            }
            break;
          case 'special.block_guard.v1':
            if (opponent.helpless <= 0 && !opponentNearDepleted) {
              // Spacing play reads an approach once, when it starts, instead
              // of guarding every frame the opponent stands in range. A guard
              // that roots him is never a guess: a wasted one leaves him planted
              // while the opponent waits it out. Nor does it answer a launch it
              // cannot rise in time for; the parry takes that.
              const guardRoots = (specialMove.block?.moveMultiplier ?? 1) < 1;
              const opponentLaunchFramesLeft = opponent.launchStartup > 0
                ? secondsToFrames(opponent.launchStartup)
                : opponent.launchActive > 0 ? 0 : Number.POSITIVE_INFINITY;
              const guardInTime = !opponentLaunchCommitted
                || opponentLaunchFramesLeft > specialMove.timing.startupFrames + 2;
              const guardReadMultiplier = (opponentLaunchNeedsAnswer && guardInTime) || incomingProjectileClose
                ? 1.28
                : !guardRoots
                  && !commitmentPressActive
                  && !neutralLaunchControl
                  && !opponentPunishable
                  && opponent.recovering <= 0
                  && distance < pressureDistance + 2
                  ? 0.38
                  : 0;
              specialWeight = profile.actionWeights.special * guardReadMultiplier;
            }
            break;
          case 'special.command_grab.v1':
            specialWeight = profile.actionWeights.special
              * ((distance < specialMove.size.range) ? 1.1 : 0.1)
              * (opponentOpen ? 1.25 : 0.7);
            break;
          case 'special.reel_grab.v1':
            // Thrown only where it catches: through a raised guard or a parry, which can't
            // stop it; as a punish (one read per opening, as for a launch) on a held opponent
            // beyond launch reach; or, in spacing play, on one drifting slowly at range. A
            // rush would launch it first, and a forecast launch is still preferred.
            if (reelLands) {
              const opponentDefending = opponent.parry > 0 || opponent.parryStartup > 0;
              const beyondLaunchReach = distance > neutralGeometry.walkLaunchReach;
              const opponentHeld = punishAccepted && opponentLockFrames > specialMove.timing.startupFrames + 1;
              const opponentDrifting = neutralSpacingPlanActive
                && neutralPlan === 'space'
                && !opponentRushing
                && targetSpeed < neutralGeometry.opponent.terminalWalkSpeed * 0.8
                && Math.abs(neutralGeometry.tangentialSpeed) < ownMotion.terminalWalkSpeed * 0.5;
              specialWeight = profile.actionWeights.special * (
                opponentDefending
                  ? 2.2
                  : opponentHeld && beyondLaunchReach
                    ? 1.5
                    : beyondLaunchReach && opponentDrifting ? 0.25 : 0
              );
            }
            break;
          case 'special.void_step.v1':
            // Stepped only where its follow-up lands: as a punish (one read per opening, as for
            // a launch) on an opponent held past the step and its launch, where no launch
            // gets there in time.
            if (voidStepLands && voidStepMove) {
              const opponentHeldForStep = punishAccepted
                && punishWindowFrames > profile.reactionDelayFrames
                && opponentLockFrames >= voidStepStrikeFrames + 1;
              specialWeight = opponentHeldForStep && !punishLaunchReady
                ? profile.actionWeights.special * 1.6
                : 0;
            }
            break;
          default:
            specialWeight = 0;
            break;
        }
        if (opponentNearDepleted && opponent.helpless <= 0) {
          specialWeight *= 0.2;
        }
        if (neutralLaunchControl && (launchReady || dunkReady)) {
          // A forecast launch or punish is the decision; do not dilute it.
          specialWeight = 0;
        }
      }

      dunkWeight = dunkReady
        ? profile.actionWeights.dunk * (0.9 + profile.riskAppetite * 0.45)
        : 0;
      parryWeight = parryReady
        ? profile.actionWeights.parry
          * ((incomingProjectileUrgent || opponentLaunchNeedsAnswer) ? 1.2 : 0.65)
          * (specialMove.behaviorId === 'special.block_guard.v1' ? 0.7 : 1)
        : 0;
      if (opponentReelThreat) {
        // Neither a parry nor a guard stops a reel.
        parryWeight = 0;
        if (specialMove.behaviorId === 'special.block_guard.v1') {
          specialWeight = 0;
        }
      }
      if (repositionReady) {
        const crowding = clamp01((repositionTargetDistance - distance) / 18);
        const closingPressure = clamp01(-separationSpeed / 36);
        repositionWeight = repositionOpportunityWeightScale
          * (0.42 + crowding * 0.9 + closingPressure * 0.28)
          * (1.12 - profile.riskAppetite * 0.28)
          * (controlReturnedThisFrame ? 1.25 : 1)
          * (lowFuel ? 1.18 : 1)
          * (opponentNearDepleted ? 0.45 : 1);
      }
      const exchangeRepositionPassWeight = repositionReady && exchangeRepositionDecisionActive
        ? 1
        : 0;
      const totalWeight = launchWeight
        + specialWeight
        + dunkWeight
        + parryWeight
        + repositionWeight
        + exchangeRepositionPassWeight;

      // A safety veto must not reroll the following reaction/error decisions.
      // The dash would otherwise consume this choice sample even as the sole candidate.
      if (totalWeight <= 0 && unsafePostControlDash && profile.actionWeights.special > 0
        && (!postControlRepeatDashPending || behaviorTuning.postControlRepeatDashWeightScale > 0)) {
        rngState = nextAiRoll(rngState).rngState;
      }

      if (totalWeight > 0) {
        const pickSample = nextAiRoll(rngState);
        rngState = pickSample.rngState;
        selectionRoll = pickSample.roll;
        let pick = pickSample.roll * totalWeight;
        if (pick < launchWeight) {
          input.launch = true;
        } else {
          pick -= launchWeight;
          if (pick < specialWeight) {
            input.special = true;
          } else {
            pick -= specialWeight;
            if (pick < dunkWeight) {
              input.dunk = true;
            } else {
              pick -= dunkWeight;
              if (pick < parryWeight) {
                input.parry = true;
              } else {
                pick -= parryWeight;
                if (pick < repositionWeight) {
                  repositionSelected = true;
                } else if (exchangeRepositionPassWeight > 0) {
                  exchangeRepositionDeclined = true;
                  exchangeRepositionOpportunityFramesRemaining = 0;
                }
              }
            }
          }
        }
        if (repositionSelected) {
          const repositionFrames = Math.max(
            8,
            Math.round(10 + (1 - profile.riskAppetite) * 12),
          );
          tacticalRepositionFramesRemaining = repositionFrames;
          tacticalRepositionOpportunityFramesRemaining = 0;
          exchangeRepositionOpportunityFramesRemaining = 0;
          decisionLockFrames = repositionFrames;
          reactionFramesRemaining = Math.max(profile.reactionDelayFrames, repositionFrames);
          applyTacticalRepositionMovement();
        } else if (input.launch || input.special || input.dunk || input.parry) {
          decisionLockFrames = Math.max(2, Math.round(2 + (1 - profile.riskAppetite) * 4));
          reactionFramesRemaining = profile.reactionDelayFrames;
        }
      }
    }
  }

  if (
    !shouldMakeMistake
    && !committedLaunchGuardTriggered
    && opponentLaunchNeedsAnswer
    && player.parry <= 0
    && canChooseTacticalAction
    && !input.special
  ) {
    const parrySample = nextAiRoll(rngState);
    rngState = parrySample.rngState;
    const parryRoll = parrySample.roll;
    if (!input.parry && parryRoll > 1 - clamp01(profile.actionWeights.parry * 0.45)) {
      selectionRoll = parryRoll;
      input.parry = true;
      input.launch = false;
      input.special = false;
      input.dunk = false;
      if (player.superBoost <= 0) {
        input.superBoost = false;
      }
    }
  }

  // A parry or guard also turns a dunk aside (sim.ts advanceDunkAttempt): answer one about
  // to go active within reach, with the guard when it is ready.
  const opponentDunkFramesToActive = opponent.dunkActive > 0
    ? 0
    : opponent.dunkStartup > 0 ? secondsToFrames(opponent.dunkStartup) : Number.POSITIVE_INFINITY;
  const dunkAnswerLeadFrames = guardAnswerReady
    ? specialMove.timing.startupFrames + Math.round((specialMove.block?.guardFrames ?? 0) * 0.5)
    : Math.max(1, playerMoves.parry.activeFrames - 4);
  if (
    !shouldMakeMistake
    && opponentDunkFramesToActive <= dunkAnswerLeadFrames
    && distance < opponentMoves.dunk.hitRange
      + opponentMoves.dunk.startupPursuitSpeed * opponentDunkFramesToActive / 60 + 2
    && playerHasControl
    && player.parry <= 0
    && canChooseTacticalAction
    && !input.parry
    && !input.special
  ) {
    const answerSample = nextAiRoll(rngState);
    rngState = answerSample.rngState;
    if (answerSample.roll > 1 - clamp01(profile.actionWeights.parry * 0.45)) {
      selectionRoll = answerSample.roll;
      if (guardAnswerReady) {
        input.special = true;
      } else {
        input.parry = true;
      }
      input.launch = false;
      input.dunk = false;
    }
  }

  const requestedCounterstepAction = input.launch
    || input.special
    || input.dunk
    || input.parry;
  const inwardMovementInput = input.moveX * dirX + input.moveY * dirY;
  const counterstepAttempted = postControlCounterstepOpportunityFramesRemaining > 0
    && (
      input.boost
      || input.superBoost
      || requestedCounterstepAction
      || inwardMovementInput > 0.05
    );
  if (counterstepAttempted) {
    postControlCounterstepOpportunityFramesRemaining = 0;
    postControlCounterstepFramesRemaining = Math.max(
      1,
      Math.round(
        POST_CONTROL_COUNTERSTEP_ACTIVE_FRAMES
        * behaviorTuning.postControlCounterstepScale,
      ),
    );
    postControlCounterstepSeparatedFrames = 0;
    postControlCounterstepActionRequested = requestedCounterstepAction;
  } else if (postControlCounterstepFramesRemaining > 0 && requestedCounterstepAction) {
    postControlCounterstepActionRequested = true;
  }
  if (postControlCounterstepFramesRemaining > 0 && !postControlCounterstepCancelled) {
    movementIntent = 'post_control_counterstep';
    const scale = behaviorTuning.postControlCounterstepScale;
    const currentInwardInput = input.moveX * dirX + input.moveY * dirY;
    const inwardVelocity = Math.max(0, player.vel.x * dirX + player.vel.y * dirY);
    const velocityCorrection = clamp01(
      inwardVelocity / Math.max(1, state.tuning.boostHoldSpeed * playerStats.boostSpeedMultiplier),
    ) * 0.7 * scale;
    const inputCorrection = Math.max(0, currentInwardInput) * (1 + scale);
    input.moveX = clampAxis(input.moveX - dirX * (inputCorrection + velocityCorrection));
    input.moveY = clampAxis(input.moveY - dirY * (inputCorrection + velocityCorrection));
    input.boost = false;
    input.superBoost = false;
  }

  const hasMovementIntent = input.moveX * input.moveX + input.moveY * input.moveY > 0;
  if (
    input.superBoost
    && player.superBoost <= 0
    && (
      !playerHasControl
      || player.endLag > 0
      || !hasMovementIntent
      || player.fuel < superBoostStartCost
    )
  ) {
    input.superBoost = false;
  }
  const requestedTacticalAction = input.launch
    || input.special
    || input.dunk
    || input.parry
    || input.breakLaunch;
  if (requestedTacticalAction) {
    superBoostStartsSinceTacticalAction = 0;
    tacticalRepositionOpportunityFramesRemaining = 0;
    exchangeRepositionOpportunityFramesRemaining = 0;
    const boostedLaunch = input.launch
      && (input.boost || input.superBoost || player.superBoost > 0)
      && (neutralRushBoosting || punishControl || pressureLaunchForecast || superBoostPlan !== 'none');
    neutralBoostFramesRemaining = boostedLaunch
      ? ownMotion.launchStartupFrames + ownMotion.launchActiveFrames + 1
      : 0;
    neutralPlan = 'none';
    neutralPlanFramesRemaining = 0;
    neutralPatience = 0;
    // A maneuver gives way to the action; one that has not started yet is not paid for.
    if (!input.launch && superBoostPlan !== 'none' && player.superBoost <= 0) {
      input.superBoost = false;
    }
    superBoostPlan = 'none';
  }
  const startingSuperBoost = input.superBoost && player.superBoost <= 0;
  if (
    startingSuperBoost
    && (superBoostRecommitFrames > 0 || superBoostStartsSinceTacticalAction >= 2)
  ) {
    input.superBoost = false;
  }
  if (input.superBoost && player.superBoost <= 0) {
    superBoostStartsSinceTacticalAction += 1;
    superBoostRecommitFrames = Math.max(
      superBoostRecommitFrames,
      Math.round(18 + (1 - profile.riskAppetite) * 18),
    );
  }
  const inwardMovement = input.moveX * dirX + input.moveY * dirY;
  const postControlBoostSuppressed = postControlChaseLockActive
    && input.boost
    && !input.superBoost
    && inwardMovement > 0.05
    && (
      movementIntent === 'long_range_approach'
      || movementIntent === 'depleted_target_pressure'
      || movementIntent === 'commitment_press'
      || movementIntent === 'neutral_feint'
      || movementIntent === 'neutral_rush'
    );
  if (postControlBoostSuppressed) {
    input.boost = false;
  }
  if (input.superBoost) {
    input.boost = false;
  } else if (input.boost && !player.boostActive && player.cool.boost > 0) {
    input.boost = false;
  }
  const postControlChaseLockConsumed = postControlChaseLockActive
    && (requestedTacticalAction || input.superBoost);
  if (
    (postControlChaseLockActive || postControlChaseLockPending)
    && (requestedTacticalAction || input.superBoost)
  ) {
    postControlChaseLockPending = false;
    postControlChaseLockFramesRemaining = 0;
  }

  const tacticalGateReason = state.winner
    ? 'match_complete'
    : !playerHasControl
      ? player.helpless > 0
        ? 'helpless'
        : player.stunned > 0
          ? 'stunned'
          : 'recovering'
      : player.endLag > 0
        ? 'end_lag'
      : hasAttackCommitment(player)
          ? 'action_committed'
          : shouldMakeMistake
            ? 'deliberate_error'
            : decisionLockAtDecision > 0
              ? 'decision_lock'
              : postCommitmentDecisionActive
                ? 'post_commitment_read'
              : reactionFramesAtDecision > 0
                ? 'reaction_delay'
                : commitmentOffenseSuppressed
                  ? opponentControlReturnObserveActive
                    ? 'opponent_control_return_observe'
                    : commitmentMode === 'reset'
                      ? 'commitment_reset'
                      : 'commitment_observe'
                : postRecoveryDecisionActive
                  ? 'post_event_spacing'
                  : neutralHoldActive
                    ? 'neutral_hold'
                    : postRecoveryThreatParryTriggered
                      ? 'post_control_threat_parry_priority'
                      : postRecoveryDefensiveSpecialTriggered
                        ? 'post_control_defensive_special_priority'
                      : input.dunk
                        ? 'finish_dunk_priority'
                        : null;
  const intrinsicLaunchReady = player.cool.launch <= 0
    && opponent.helpless <= 0
    && (
      neutralLaunchControl
        ? punishControl ? punishLaunchReady : neutralLaunchWanted
        : (
          pressureLaunchForecast
            ? pressureLaunchLands
            : distance < pressureDistance + profile.riskAppetite * 1.4
        )
          && opponent.parry <= 0
          && !recoveryLaunchWhiffs
          && !relaunchIntoStagger
    )
    && !incomingProjectileUrgent
    && !postRecoveryDefenseActive
    && (!postControlSteeringActive || opponentLaunchThreatening);
  const postControlDashSuppressed = postControlChaseLockActive
    && tacticalGateReason === null
    && specialMove.behaviorId === 'special.movement_dash.v1'
    && player.cool.special <= 0
    && player.fuel >= specialFuelCost
    && !postControlSteeringActive
    && !postControlCounterstepDecisionWindow;
  const intrinsicSpecialReady = player.cool.special <= 0
    && player.fuel >= specialFuelCost
    && !(
      (
        postControlSteeringActive
        || unsafePostControlDash
        || postControlChaseLockActive
        || postControlCounterstepDecisionWindow
      )
      && specialMove.behaviorId === 'special.movement_dash.v1'
    );
  const intrinsicParryReady = player.parry <= 0
    && (opponentParryableThreatening || incomingProjectileUrgent);
  const roundTraceNumber = (value: number): number => Math.round(value * 1_000) / 1_000;
  const tacticalCandidate = (
    ready: boolean,
    weight: number,
    unavailableReason: string,
  ): AiActionCandidateTrace => ({
    eligible: tacticalGateReason === null && ready,
    weight: roundTraceNumber(weight),
    reason: tacticalGateReason ?? (ready ? 'ready' : unavailableReason),
  });
  const launchUnavailableReason = player.cool.launch > 0
    ? 'cooldown'
    : opponent.helpless > 0
      ? 'target_helpless'
      : postRecoveryDefenseActive
        ? 'post_control_defense'
      : postControlSteeringActive && !opponentLaunchThreatening
        ? 'post_control_bait'
      : punishControl
        ? punishActive ? 'punish_timing' : 'punish_reaction'
      : neutralLaunchControl || pressureLaunchForecast
        ? 'neutral_forecast_whiff'
      : distance >= pressureDistance + profile.riskAppetite * 1.4
        ? 'out_of_range'
        : opponent.parry > 0
          ? 'target_parry_active'
          : recoveryLaunchWhiffs
            ? 'recovery_forecast_whiff'
            : 'projectile_threat';
  const specialUnavailableReason = player.cool.special > 0
    ? 'cooldown'
    : player.fuel < specialFuelCost
      ? 'insufficient_fuel'
      : (
        postControlSteeringActive
        || unsafePostControlDash
        || postControlChaseLockActive
        || postControlCounterstepDecisionWindow
      )
        && specialMove.behaviorId === 'special.movement_dash.v1'
        ? postControlChaseLockActive
          ? 'post_control_chase_lock_dash_suppressed'
          : postControlCounterstepDecisionWindow
            ? 'post_control_counterstep_dash_suppressed'
            : postControlSteeringActive
              ? 'post_control_dash_suppressed'
              : 'post_control_unsafe_inward_dash'
      : 'unsupported_context';
  const dunkUnavailableReason = player.cool.dunk > 0
    ? 'cooldown'
    : opponent.helpless <= 0
      ? 'target_not_helpless'
      : finishOpportunity
        ? 'no_safe_intercept'
      : distance >= dunkCommitRange
        ? 'out_of_range'
        : 'target_moving_too_fast';
  const parryUnavailableReason = player.parry > 0 ? 'already_active' : 'no_immediate_threat';
  const repositionUnavailableReason = behaviorTuning.repositionWeightScale <= 0
    && behaviorTuning.exchangeRepositionWeightScale <= 0
    ? 'disabled'
    : tacticalRepositionOpportunityFramesRemaining <= 0
      && exchangeRepositionOpportunityFramesRemaining <= 0
      ? 'no_transition_opportunity'
    : finishOpportunity
      ? 'finish_opportunity'
      : boundaryRisk
        ? 'boundary_risk'
      : !opponentHasNeutralControl || opponentOpen
        ? 'opponent_not_neutral'
        : incomingProjectileClose
          ? 'projectile_threat'
          : 'outside_reposition_range';
  const breakEligible = !state.winner
    && player.helpless > 0
    && player.launchBreaks > 0
    && (urgentBreak || plannedBreak);
  const breakReason = state.winner
    ? 'match_complete'
    : player.helpless <= 0
      ? 'not_launched'
      : player.launchBreaks <= 0
        ? 'no_breaks_remaining'
        : breakEligible
          ? 'ready'
          : naturalRecoveryImminent
            ? 'natural_recovery_imminent'
            : launchBreakDelayFramesRemaining > 0
              ? 'bait_delay'
              : !urgentBreak && !launchBreakPlanned
                ? 'not_planned'
                : 'held_for_later';
  const selectedAction: AiTacticalAction | null = input.breakLaunch
    ? 'launch_break'
    : input.dunk
      ? 'dunk'
      : input.parry
        ? 'parry'
        : input.special
          ? 'special'
          : input.launch
            ? 'launch'
            : null;
  const postControlRepeatDashConsumed = postControlRepeatDashPending
    && selectedAction !== null;
  const postControlRepeatDashSelected = postControlRepeatDashConsumed
    && selectedAction === 'special'
    && specialMove.behaviorId === 'special.movement_dash.v1';
  if (postControlFirstChoiceFramesRemaining > 0 && selectedAction !== null) {
    if (unsafePostControlDash && selectedAction === 'parry') {
      postControlSteeringFramesRemaining = playerMoves.parry.activeFrames
        + playerMoves.parry.counterStunFrames + profile.reactionDelayFrames;
    }
    lastPostControlFirstChoiceWasDash = selectedAction === 'special'
      && specialMove.behaviorId === 'special.movement_dash.v1';
    postControlFirstChoiceFramesRemaining = 0;
  }
  const selectedReason = selectedAction === 'launch_break'
    ? urgentBreak
      ? 'urgent_survival_break'
      : launchBreakAwaitsThreat ? 'threat_timed_break' : 'planned_delayed_break'
    : selectedAction === 'dunk'
      ? finishOpportunity
        ? 'zero_fuel_finish_window'
        : opponent.helpless > 0 ? 'helpless_follow_up' : 'whiff_punish'
      : selectedAction === 'parry'
        ? postRecoveryThreatParryTriggered
          ? 'post_control_threat_parry'
          : incomingProjectileUrgent
            ? 'incoming_projectile'
            : anticipateRush && !opponentLaunchCommitted
              ? 'rush_read'
              : 'opponent_commitment'
        : selectedAction === 'special'
          ? committedLaunchGuardTriggered
            ? 'committed_launch_guard'
            : postRecoveryDefensiveSpecialTriggered
              ? 'post_control_defensive_special'
              : anticipateRush && guardAnswerReady
                ? 'rush_read'
                : specialMove.behaviorId
          : selectedAction === 'launch'
            ? voidStepFollowUp
              ? 'void_step_follow_up'
              : punishControl
              ? 'whiff_punish'
              : neutralLaunchControl && neutralLaunchReason
                ? neutralLaunchReason
                : opponentOpen ? 'punish_opening' : 'weighted_pressure_choice'
              : repositionSelected
              ? 'weighted_reposition_choice'
              : exchangeRepositionDeclined
                ? 'weighted_reposition_declined'
            : breakEligible && breakSelectionRoll !== null
              ? 'launch_break_roll_failed'
              : tacticalGateReason
                ?? (postControlBoostSuppressed
                  ? 'post_control_chase_lock_boost_suppressed'
                  : postControlChaseLockActive
                    ? 'post_control_chase_lock'
                  : postControlSteeringActive
                    ? 'post_control_steering'
                    : 'movement_only');
  const decision: AiDecisionTrace = {
    schemaVersion: AI_DECISION_TRACE_SCHEMA_VERSION,
    playerId,
    profileId: profile.id,
    controllerRoleId: 'adaptive',
    gameTimeSeconds: roundTraceNumber(state.gameTime),
    movementIntent,
    selectedAction,
    selectedReason,
    selectionRoll: selectionRoll
      ?? breakSelectionRoll
      ?? committedLaunchGuardRoll
      ?? postRecoveryThreatParryRoll
      ?? postRecoveryDefensiveSpecialRoll,
    mistakeRoll: roundTraceNumber(mistakeSample.roll),
    context: {
      distance: roundTraceNumber(distance),
      fuelRatio: roundTraceNumber(player.fuel / Math.max(1, player.maxFuel)),
      opponentFuelRatio: roundTraceNumber(opponent.fuel / Math.max(1, opponent.maxFuel)),
      incomingProjectileDistance: Number.isFinite(projectileThreat.incomingProjectileDistance)
        ? roundTraceNumber(projectileThreat.incomingProjectileDistance)
        : null,
      finishOpportunity,
    },
    gates: {
      hasControl: playerHasControl,
      canChooseTacticalAction,
      decisionLockFrames: decisionLockAtDecision,
      reactionFramesRemaining: reactionFramesAtDecision,
      neutralHoldActive,
      postEventSpacingActive: postRecoveryDecisionActive
        || postControlSteeringActive
        || (
          postControlCounterstepFramesRemaining > 0
          && !postControlCounterstepCancelled
        )
        || opponentControlReturnObserveActive,
      deliberateError: shouldMakeMistake,
    },
    candidates: {
      launch: tacticalCandidate(intrinsicLaunchReady, launchWeight, launchUnavailableReason),
      special: committedLaunchGuardRoll !== null
        ? {
          eligible: true,
          weight: roundTraceNumber(behaviorTuning.committedLaunchGuardChance),
          reason: committedLaunchGuardTriggered
            ? 'committed_launch_guard'
            : 'committed_launch_guard_roll_failed',
        }
        : postRecoveryDefensiveSpecialTriggered
        ? {
          eligible: true,
          weight: roundTraceNumber(behaviorTuning.postRecoveryDefensiveSpecialChance),
          reason: 'post_control_defensive_special',
        }
        : tacticalCandidate(intrinsicSpecialReady, specialWeight, specialUnavailableReason),
      dunk: dunkCommitReady
        ? { eligible: true, weight: roundTraceNumber(dunkWeight), reason: 'finish_window' }
        : tacticalCandidate(punishControl && punishDunkReady, dunkWeight, dunkUnavailableReason),
      parry: postRecoveryThreatParryTriggered
        ? {
          eligible: true,
          weight: roundTraceNumber(behaviorTuning.postRecoveryThreatParryChance),
          reason: 'post_control_threat_parry',
        }
        : tacticalCandidate(intrinsicParryReady, parryWeight, parryUnavailableReason),
      launch_break: {
        eligible: breakEligible,
        weight: roundTraceNumber(breakWeight),
        reason: breakReason,
      },
      reposition: tacticalCandidate(
        repositionReady,
        repositionWeight,
        repositionUnavailableReason,
      ),
    },
  };

  return {
    input,
    decision,
    diagnostics: {
      postControlChaseLockPending,
      postControlChaseLockActive,
      postControlBoostSuppressed,
      postControlDashSuppressed,
      postControlChaseLockConsumed,
      postControlRepeatDashPending,
      postControlRepeatDashWeightApplied,
      postControlRepeatDashConsumed,
      postControlRepeatDashSelected,
    },
    next: {
      rngState,
      recoveryRngState,
      decisionLockFrames,
      reactionFramesRemaining,
      postCommitmentDecisionFramesRemaining,
      profileId: profile.id,
      maneuverFramesRemaining,
      strafeSign,
      superBoostRecommitFrames,
      superBoostStartsSinceTacticalAction,
      wasHelpless,
      launchBreakDelayFramesRemaining,
      launchBreakPlanned,
      postRecoveryFramesRemaining,
      postControlSteeringFramesRemaining,
      postControlCounterstepOpportunityFramesRemaining,
      postControlCounterstepFramesRemaining,
      postControlCounterstepSeparatedFrames,
      postControlCounterstepActionRequested,
      postControlChaseLockPending,
      postControlChaseLockFramesRemaining,
      postControlFirstChoiceFramesRemaining,
      lastPostControlFirstChoiceWasDash,
      tacticalRepositionOpportunityFramesRemaining,
      exchangeRepositionOpportunityFramesRemaining,
      tacticalRepositionFramesRemaining,
      postRecoveryMode,
      postRecoveryUseSuperBoost,
      postRecoveryDefenseFramesRemaining,
      postRecoveryThreatParryAttempted,
      observedOpponentLaunchCommitment,
      emptyDefence,
      launchReadSpent,
      observedClashFlash,
      recoveryPolicyId,
      clashPolicyId,
      neutralHoldFramesRemaining,
      neutralHoldPending,
      wasInPressureBand,
      commitmentMode,
      commitmentFramesRemaining,
      commitmentInitiativeOwner,
      opponentControlReturnObserveFramesRemaining,
      wasStrikeCommitted,
      wasOpponentStrikeCommitted,
      wasPlayerWithoutControl,
      wasOpponentWithoutControl,
      pursuitPolicyId,
      behaviorTuning,
      neutralRngState,
      neutralPlan,
      neutralPlanFramesRemaining,
      neutralTargetDistance,
      neutralStrafeSign,
      neutralStrafeFramesRemaining,
      neutralBoostFramesRemaining,
      neutralApproachStarted,
      neutralPatience,
      opponentLaunchWhiffRead,
      wasOpponentRushing,
      opponentRushRead,
      punishWindowFrames,
      punishAccepted,
      launchBreakAwaitsThreat,
      wasOpponentHelpless,
      opponentReleaseStaggered,
      chaseSkilled,
      superBoostPlan,
      superBoostPlanFrames,
      superBoostSide,
      punishSuperBoost,
    },
  };
}

export function buildFrameInputWithAi(
  localInput: PlayerFrameInput,
  aiInput: PlayerFrameInput,
  aiPlayerId: PlayerId,
): FrameInput {
  if (aiPlayerId === 'P1') {
    return {
      p1: aiInput,
      p2: localInput,
    };
  }
  return {
    p1: localInput,
    p2: aiInput,
  };
}
