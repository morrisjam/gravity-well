// Headless AI-vs-AI neutral-game metrics: lateral movement, spacing cycles,
// baits, whiff punishes, aborted approaches and resource use per difficulty.
// Every metric is read from simulation state and accepted actions, so the
// same numbers can be taken from any controller revision.
// Usage: npx tsx scripts/ai-neutral-metrics.ts [--games 12] [--seconds 240]
//   [--difficulty rookie,ace] [--matchups vanguard:duelist] [--json out.json]
//   [--decisions] [--controller src/sim/<older ai copy>.ts]
// `--controller` loads another controller module with the same exports for an
// A/B comparison on identical seeds; it must sit beside ai.ts to resolve imports.
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import * as currentAi from '../src/sim/ai';
import { AI_DIFFICULTY_ORDER, type AiDifficultyId } from '../src/sim/ai';
import { deriveOfflineAiSeed, deriveOfflineRoundSeed } from '../src/sim/offlineRoundSeed';
import { createInitialState, step } from '../src/sim/sim';
import type { PlayerId, PlayerState } from '../src/sim/types';

const DT = 1 / 60;
const PLAYER_IDS: PlayerId[] = ['P1', 'P2'];
const other = (id: PlayerId): PlayerId => (id === 'P1' ? 'P2' : 'P1');

function argValue(name: string, fallback: string): string {
  const index = process.argv.indexOf(`--${name}`);
  return index >= 0 && process.argv[index + 1] ? process.argv[index + 1] : fallback;
}

type ControllerModule = Pick<typeof currentAi, 'createAiController' | 'tickAiController'>;
const controllerPath = argValue('controller', '');
const { createAiController, tickAiController }: ControllerModule = controllerPath
  ? await import(resolve(controllerPath)) as ControllerModule
  : currentAi;

const SIDE_COUNTERS = [
  'neutralFrames',
  'lateralFrames',
  'strafeReversals',
  'inOutCycles',
  'drawnWhiffs',
  'punishAttempts',
  'punishes',
  'feints',
  'feintsAnswered',
  'breaksIntoStrike',
  'boostStarts',
  'superBoostStarts',
  'launchStarts',
  'launchHits',
  'parryStarts',
  'parrySuccesses',
  'specialStarts',
  'dunkHits',
  'breaksSpent',
  'fuelEnd',
  'wins',
] as const;
type SideMetrics = Record<(typeof SIDE_COUNTERS)[number], number>;

function createSide(): SideMetrics {
  return Object.fromEntries(SIDE_COUNTERS.map((key) => [key, 0])) as SideMetrics;
}

function committed(player: PlayerState): boolean {
  return player.parryStartup > 0
    || player.parry > 0
    || player.launchStartup > 0
    || player.launchActive > 0
    || player.dunkStartup > 0
    || player.dunkActive > 0
    || player.specialStartup > 0
    || player.specialActive > 0
    || player.endLag > 0;
}

function hasControl(player: PlayerState): boolean {
  return player.helpless <= 0 && player.stunned <= 0 && player.recovering <= 0;
}

function separation(first: PlayerState, second: PlayerState): number {
  return Math.hypot(first.pos.x - second.pos.x, first.pos.y - second.pos.y);
}

interface TrackedSide {
  tangentSign: -1 | 0 | 1;
  radialSign: -1 | 0 | 1;
  committedSinceIn: boolean;
  whiffRecoveryFrames: number;
  wasLaunchActive: boolean;
  wasDunkActive: boolean;
  wasParryActive: boolean;
  parryConsumed: boolean;
  wasBoosting: boolean;
  boostCandidate: boolean;
  boostAttacked: boolean;
  boostAnswered: boolean;
  feintWindowFrames: number;
  punishPending: boolean;
}

function createTracked(): TrackedSide {
  return {
    tangentSign: 0,
    radialSign: 0,
    committedSinceIn: false,
    whiffRecoveryFrames: 0,
    wasLaunchActive: false,
    wasDunkActive: false,
    wasParryActive: false,
    parryConsumed: false,
    wasBoosting: false,
    boostCandidate: false,
    boostAttacked: false,
    boostAnswered: false,
    feintWindowFrames: 0,
    punishPending: false,
  };
}

const decisionCounts = new Map<string, number>();
function countDecision(key: string): void {
  decisionCounts.set(key, (decisionCounts.get(key) ?? 0) + 1);
}

interface RoundResult {
  frames: number;
  winner: PlayerId | null;
  sides: Record<PlayerId, SideMetrics>;
}

function runRound(
  p1: string,
  p2: string,
  difficulty: AiDifficultyId,
  setSeed: number,
  maxFrames: number,
): RoundResult {
  const roundSeed = deriveOfflineRoundSeed(setSeed, 0);
  const state = createInitialState({ seed: roundSeed, loadout: { P1: p1, P2: p2 } });
  const controllers = {
    P1: createAiController({ seed: deriveOfflineAiSeed(roundSeed, 'P1'), profileId: difficulty }),
    P2: createAiController({ seed: deriveOfflineAiSeed(roundSeed, 'P2'), profileId: difficulty }),
  };
  const sides = { P1: createSide(), P2: createSide() };
  const tracked = { P1: createTracked(), P2: createTracked() };
  let frame = 0;
  for (; frame < maxFrames && !state.winner; frame += 1) {
    const ticks = {
      P1: tickAiController(state, 'P1', controllers.P1),
      P2: tickAiController(state, 'P2', controllers.P2),
    };
    for (const id of PLAYER_IDS) {
      const decision = ticks[id].decision;
      countDecision(`${difficulty}|intent|${decision.movementIntent}`);
      if (decision.selectedAction) {
        countDecision(`${difficulty}|action|${decision.selectedAction}:${decision.selectedReason}`);
      }
      // Plan starts are only reported by controllers that carry neutral plans.
      const previousPlan = (controllers[id] as { neutralPlan?: string }).neutralPlan;
      const nextPlan = (ticks[id].next as { neutralPlan?: string }).neutralPlan;
      if (nextPlan && nextPlan !== 'none' && nextPlan !== previousPlan) {
        countDecision(`${difficulty}|plan|${nextPlan}`);
      }
      // A commitment the opponent starts while this fighter baits.
      const opponentDecision = ticks[other(id)].decision;
      if (
        opponentDecision.selectedAction
        && opponentDecision.selectedAction !== 'launch_break'
        && (decision.movementIntent === 'neutral_probe' || decision.movementIntent === 'neutral_feint')
      ) {
        countDecision(`${difficulty}|drew|${opponentDecision.selectedAction}`);
      }
    }
    controllers.P1 = ticks.P1.next;
    controllers.P2 = ticks.P2.next;
    const before = {
      P1: structuredClone(state.players.P1),
      P2: structuredClone(state.players.P2),
    };
    const starts: Array<{ playerId: PlayerId; action: string }> = [];
    let clash = false;
    step(state, { p1: ticks.P1.input, p2: ticks.P2.input }, DT, {
      onActionStart: (event) => starts.push(event),
      onLaunchClash: () => { clash = true; },
    });

    for (const id of PLAYER_IDS) {
      const side = sides[id];
      const track = tracked[id];
      const player = state.players[id];
      const opponent = state.players[other(id)];
      const prev = before[id];
      const prevOpponent = before[other(id)];
      const distance = separation(player, opponent);
      const ownStarts = starts.filter((event) => event.playerId === id).map((event) => event.action);
      const attackStarted = ownStarts.some((action) => action !== 'boost' && action !== 'super_boost');
      for (const action of ownStarts) {
        if (action === 'launch' || action === 'dunk') {
          // A punish attempt starts into whiff recovery or a slow dunk startup.
          const opening = tracked[other(id)].whiffRecoveryFrames > 0
            || (prevOpponent.dunkStartup > 0 && prevOpponent.helpless <= 0);
          if (opening && prevOpponent.helpless <= 0) {
            side.punishAttempts += 1;
            track.punishPending = true;
          }
        }
        if (action === 'launch') side.launchStarts += 1;
        if (action === 'parry') side.parryStarts += 1;
        if (action === 'special') side.specialStarts += 1;
        if (action === 'boost') side.boostStarts += 1;
        if (action === 'super_boost') side.superBoostStarts += 1;
        if (action === 'launch_break' && (prevOpponent.dunkStartup > 0
          || prevOpponent.dunkActive > 0 || prevOpponent.launchStartup > 0)) {
          side.breaksIntoStrike += 1;
        }
      }
      // The opponent answering a boost approach (launch, parry, or special)
      // marks whether a feint drew a commitment.
      const opponentAnswered = starts.some((event) => event.playerId === other(id)
        && (event.action === 'launch' || event.action === 'parry' || event.action === 'special'));
      if (opponentAnswered && (track.wasBoosting || track.feintWindowFrames > 0)) {
        track.boostAnswered = true;
      }
      if (attackStarted) {
        track.committedSinceIn = true;
        track.boostAttacked = true;
        track.feintWindowFrames = 0;
      }

      // Hits, whiffs and parries.
      const launchedOpponent = opponent.helpless > 0 && prevOpponent.helpless <= 0
        && opponent.lastLaunchedBy === id;
      const dunkedOpponent = ((opponent.recovering > 0 && prevOpponent.recovering <= 0)
        || state.winner === id) && (prev.dunkActive > 0 || prev.dunkStartup > 0);
      if (launchedOpponent) side.launchHits += 1;
      if (dunkedOpponent) side.dunkHits += 1;
      if ((launchedOpponent || (dunkedOpponent && prevOpponent.helpless <= 0)) && track.punishPending) {
        side.punishes += 1;
      }
      if (launchedOpponent || dunkedOpponent || !(player.launchStartup > 0 || player.launchActive > 0
        || player.dunkStartup > 0 || player.dunkActive > 0)) {
        track.punishPending = false;
      }
      let whiffed = false;
      if (track.wasLaunchActive && player.launchActive <= 0 && player.launchStartup <= 0
        && !launchedOpponent && !clash && player.stunned <= 0) {
        whiffed = true;
      }
      if (track.wasDunkActive && player.dunkActive <= 0 && player.dunkStartup <= 0
        && !dunkedOpponent && player.stunned <= 0) {
        whiffed = true;
      }
      if (prev.parry > 0 && opponent.stunned > 0 && prevOpponent.stunned <= 0) {
        side.parrySuccesses += 1;
        track.parryConsumed = true;
      }
      const parryEnded = track.wasParryActive && player.parry <= 0;
      if (parryEnded && !track.parryConsumed && player.endLag > 0) {
        whiffed = true;
      }
      if (parryEnded) track.parryConsumed = false;
      if (whiffed) {
        track.whiffRecoveryFrames = Math.max(1, Math.round(player.endLag * 60));
        // A whiff drawn by an opponent that stayed free and close is a successful bait.
        if (hasControl(opponent) && !committed(opponent) && distance < 26) {
          sides[other(id)].drawnWhiffs += 1;
        }
      } else if (track.whiffRecoveryFrames > 0) {
        track.whiffRecoveryFrames -= 1;
      }
      if (!hasControl(player)) track.whiffRecoveryFrames = 0;
      track.wasLaunchActive = player.launchActive > 0 || player.launchStartup > 0;
      track.wasDunkActive = player.dunkActive > 0 || player.dunkStartup > 0;
      track.wasParryActive = player.parry > 0;

      const dx = opponent.pos.x - player.pos.x;
      const dy = opponent.pos.y - player.pos.y;
      const dirX = distance > 0.001 ? dx / distance : 0;
      const dirY = distance > 0.001 ? dy / distance : 0;
      const radial = player.vel.x * dirX + player.vel.y * dirY;
      const tangent = -player.vel.x * dirY + player.vel.y * dirX;

      // Feint: a boost toward a free opponent that ends with no attack and is
      // followed, before any attack, by moving back out.
      const boosting = player.boostActive || player.superBoost > 0;
      if (boosting && !track.wasBoosting) {
        track.boostCandidate = hasControl(opponent) && !committed(opponent)
          && distance > 9 && distance < 32 && radial > 0;
        track.boostAttacked = attackStarted;
        track.boostAnswered = false;
      }
      if (!boosting && track.wasBoosting && track.boostCandidate && !track.boostAttacked) {
        track.feintWindowFrames = 24;
      }
      track.wasBoosting = boosting;
      if (track.feintWindowFrames > 0) {
        track.feintWindowFrames -= 1;
        if (radial <= -3 && hasControl(player)) {
          side.feints += 1;
          if (track.boostAnswered) side.feintsAnswered += 1;
          track.feintWindowFrames = 0;
        }
      }

      // Neutral movement shape while both fighters are free and engaged.
      const neutral = !state.winner && hasControl(player) && hasControl(opponent)
        && !committed(player) && !committed(opponent);
      if (!neutral || distance > 40 || distance < 0.001) {
        track.radialSign = 0;
        continue;
      }
      side.neutralFrames += 1;
      if (Math.abs(tangent) >= 6 && Math.abs(tangent) > Math.abs(radial)) {
        side.lateralFrames += 1;
      }
      const tangentSign = tangent >= 6 ? 1 : tangent <= -6 ? -1 : 0;
      if (tangentSign !== 0) {
        if (track.tangentSign !== 0 && tangentSign !== track.tangentSign) side.strafeReversals += 1;
        track.tangentSign = tangentSign;
      }
      // In-out cycle: step in, then back out, near threat range without attacking.
      const radialSign = radial >= 5 ? 1 : radial <= -5 ? -1 : 0;
      if (distance >= 8 && distance <= 24) {
        if (radialSign === 1 && track.radialSign !== 1) {
          track.committedSinceIn = false;
          track.radialSign = 1;
        } else if (radialSign === -1) {
          if (track.radialSign === 1 && !track.committedSinceIn) side.inOutCycles += 1;
          track.radialSign = -1;
        }
      }
    }
  }
  for (const id of PLAYER_IDS) {
    sides[id].fuelEnd = state.players[id].fuel / state.players[id].maxFuel;
    sides[id].breaksSpent = 3 - state.players[id].launchBreaks;
    sides[id].wins = state.winner === id ? 1 : 0;
  }
  return { frames: frame, winner: state.winner, sides };
}

interface MatchupAggregate {
  difficulty: AiDifficultyId;
  p1: string;
  p2: string;
  rounds: number;
  unresolved: number;
  averageSeconds: number;
  p1Wins: number;
  p2Wins: number;
  sides: Record<PlayerId, Record<string, number>>;
}

function summariseSide(side: SideMetrics, frames: number, rounds: number): Record<string, number> {
  const minutes = frames / 3600;
  const neutralMinutes = side.neutralFrames / 3600;
  return {
    neutralShare: side.neutralFrames / Math.max(1, frames),
    lateralShare: side.lateralFrames / Math.max(1, side.neutralFrames),
    strafeReversalsPerNeutralMin: side.strafeReversals / Math.max(1e-9, neutralMinutes),
    inOutCyclesPerNeutralMin: side.inOutCycles / Math.max(1e-9, neutralMinutes),
    drawnWhiffsPerMin: side.drawnWhiffs / Math.max(1e-9, minutes),
    punishAttemptsPerMin: side.punishAttempts / Math.max(1e-9, minutes),
    punishesPerMin: side.punishes / Math.max(1e-9, minutes),
    feintsPerMin: side.feints / Math.max(1e-9, minutes),
    feintAnsweredShare: side.feintsAnswered / Math.max(1, side.feints),
    breakIntoStrikeShare: side.breaksIntoStrike / Math.max(1, side.breaksSpent),
    boostStartsPerMin: side.boostStarts / Math.max(1e-9, minutes),
    superBoostStartsPerMin: side.superBoostStarts / Math.max(1e-9, minutes),
    launchStartsPerMin: side.launchStarts / Math.max(1e-9, minutes),
    launchHitRate: side.launchHits / Math.max(1, side.launchStarts),
    parryStartsPerMin: side.parryStarts / Math.max(1e-9, minutes),
    parrySuccessesPerMin: side.parrySuccesses / Math.max(1e-9, minutes),
    specialStartsPerMin: side.specialStarts / Math.max(1e-9, minutes),
    dunkHitsPerRound: side.dunkHits / rounds,
    breaksSpentPerRound: side.breaksSpent / rounds,
    fuelEndRatio: side.fuelEnd / rounds,
  };
}

function addSides(target: SideMetrics, source: SideMetrics): void {
  for (const key of SIDE_COUNTERS) {
    target[key] += source[key];
  }
}

const games = Number(argValue('games', '12'));
const seconds = Number(argValue('seconds', '240'));
const difficulties = argValue('difficulty', AI_DIFFICULTY_ORDER.join(',')).split(',') as AiDifficultyId[];
const matchups = argValue('matchups', 'vanguard:vanguard,vanguard:duelist,duelist:vanguard')
  .split(',')
  .map((pair) => pair.split(':') as [string, string]);
const jsonPath = argValue('json', '');

const report: MatchupAggregate[] = [];
const difficultySummaries: Record<string, Record<string, number>> = {};
for (const difficulty of difficulties) {
  const difficultyTotals = createSide();
  let difficultyFrames = 0;
  let difficultyRounds = 0;
  let difficultyUnresolved = 0;
  for (const [p1, p2] of matchups) {
    const totals = { P1: createSide(), P2: createSide() };
    let frames = 0;
    let unresolved = 0;
    for (let game = 0; game < games; game += 1) {
      const result = runRound(p1, p2, difficulty, 1000 + game * 7919, seconds * 60);
      frames += result.frames;
      unresolved += result.winner === null ? 1 : 0;
      for (const id of PLAYER_IDS) {
        addSides(totals[id], result.sides[id]);
        addSides(difficultyTotals, result.sides[id]);
      }
    }
    difficultyFrames += frames;
    difficultyRounds += games;
    difficultyUnresolved += unresolved;
    report.push({
      difficulty,
      p1,
      p2,
      rounds: games,
      unresolved,
      averageSeconds: frames / 60 / games,
      p1Wins: totals.P1.wins,
      p2Wins: totals.P2.wins,
      sides: {
        P1: summariseSide(totals.P1, frames, games),
        P2: summariseSide(totals.P2, frames, games),
      },
    });
  }
  // Per-fighter rates: both sides of every round, against each fighter's own clock.
  difficultySummaries[difficulty] = {
    ...summariseSide(difficultyTotals, difficultyFrames * 2, difficultyRounds * 2),
    averageRoundSeconds: difficultyFrames / 60 / difficultyRounds,
    unresolvedRounds: difficultyUnresolved,
  };
}

const pct = (value: number): string => `${(value * 100).toFixed(1)}%`;
const num = (value: number): string => value.toFixed(2);
const describe = (side: Record<string, number>): string => (
  `lateral=${pct(side.lateralShare)} reversals/nm=${num(side.strafeReversalsPerNeutralMin)}`
  + ` inOut/nm=${num(side.inOutCyclesPerNeutralMin)} drawnWhiffs/m=${num(side.drawnWhiffsPerMin)}`
  + ` punishTries/m=${num(side.punishAttemptsPerMin)} punishes/m=${num(side.punishesPerMin)}`
  + ` feints/m=${num(side.feintsPerMin)} feintAnswered=${pct(side.feintAnsweredShare)}`
  + ` boost/m=${num(side.boostStartsPerMin)}`
  + ` super/m=${num(side.superBoostStartsPerMin)} launch/m=${num(side.launchStartsPerMin)}`
  + ` hit=${pct(side.launchHitRate)} parry/m=${num(side.parryStartsPerMin)}`
  + ` parryOK/m=${num(side.parrySuccessesPerMin)} special/m=${num(side.specialStartsPerMin)}`
  + ` dunks/r=${num(side.dunkHitsPerRound)} breaks/r=${num(side.breaksSpentPerRound)}`
  + ` breakIntoStrike=${pct(side.breakIntoStrikeShare)}`
  + ` fuelEnd=${pct(side.fuelEndRatio)} neutral=${pct(side.neutralShare)}`
);
for (const entry of report) {
  console.log(
    `${entry.difficulty.padEnd(8)} ${`${entry.p1}-v-${entry.p2}`.padEnd(20)} rounds=${entry.rounds}`
    + ` avg=${entry.averageSeconds.toFixed(1)}s unresolved=${entry.unresolved}`
    + ` wins P1/P2=${entry.p1Wins}/${entry.p2Wins}`,
  );
  for (const id of PLAYER_IDS) {
    console.log(`   ${id} ${describe(entry.sides[id])}`);
  }
}
for (const difficulty of difficulties) {
  const summary = difficultySummaries[difficulty];
  console.log(
    `SUMMARY ${difficulty.padEnd(8)} avg=${summary.averageRoundSeconds.toFixed(1)}s`
    + ` unresolved=${summary.unresolvedRounds} ${describe(summary)}`,
  );
}
if (process.argv.includes('--decisions')) {
  for (const difficulty of difficulties) {
    const entries = [...decisionCounts.entries()]
      .filter(([key]) => key.startsWith(`${difficulty}|`))
      .sort((left, right) => left[0].localeCompare(right[0]));
    console.log(`${difficulty} decisions: ${entries.map(([key, count]) => `${key.slice(difficulty.length + 1)}=${count}`).join(' ')}`);
  }
}
if (jsonPath) {
  writeFileSync(jsonPath, `${JSON.stringify({
    report,
    difficultySummaries,
    decisions: Object.fromEntries(decisionCounts),
  }, null, 2)}\n`);
}
