import type { PlayerId, RenderSnapshot } from '../sim/types';

// The ceremony either side of each local round, as in a fighting game. Before it: the
// fighters boost in to their marks, the round is called, a three-count, then ENGAGE as
// control unlocks. After the winning dunk: the loser is lost to the well, hurtling down the
// funnel into its throat. Presentation only: main.ts holds the simulation meanwhile, so
// nothing here reaches the sim, replays or online play.

/** Seconds the simulation holds before the round starts. */
export const ROUND_INTRO_SECONDS = 2.85;
/** ENGAGE stays up this long into the round. */
const ENGAGE_SECONDS = 0.8;
/** The whole ceremony, ENGAGE included. */
export const ROUND_INTRO_TOTAL_SECONDS = ROUND_INTRO_SECONDS + ENGAGE_SECONDS;
/** Seconds the fighters take to boost in to their marks. */
const ARRIVE_SECONDS = 1.1;
/** How far out (arena units) they start, along the line from the centre to their mark. */
const ARRIVE_DISTANCE = 34;
const ROUND_CALL_AT = 0.15;
const COUNT_AT = 1.2;
const COUNT_STEP = (ROUND_INTRO_SECONDS - COUNT_AT) / 3;

export type RoundIntroCallKind = 'round' | 'count' | 'engage';

export interface RoundIntroCall {
  text: string;
  kind: RoundIntroCallKind;
}

/** "Round 2", or "Final round" when either fighter's next win takes the match and both are a win away. */
export function roundCallLabel(p1Wins: number, p2Wins: number, roundsToWin: number): string {
  if (roundsToWin > 1 && p1Wins === roundsToWin - 1 && p2Wins === roundsToWin - 1) {
    return 'Final round';
  }
  return `Round ${p1Wins + p2Wins + 1}`;
}

/** The call on screen `elapsed` seconds into the ceremony, if any. */
export function roundIntroCall(elapsed: number, roundLabel: string): RoundIntroCall | null {
  if (elapsed < ROUND_CALL_AT || elapsed >= ROUND_INTRO_TOTAL_SECONDS) {
    return null;
  }
  if (elapsed < COUNT_AT) {
    return { text: roundLabel, kind: 'round' };
  }
  if (elapsed < ROUND_INTRO_SECONDS) {
    return { text: String(3 - Math.floor((elapsed - COUNT_AT) / COUNT_STEP)), kind: 'count' };
  }
  return { text: 'Engage', kind: 'engage' };
}

/** Share of the boost-in still to cover: 1 at the start, easing out to 0 on the mark. */
export function arrivalShare(elapsed: number): number {
  const t = Math.min(1, Math.max(0, elapsed / ARRIVE_SECONDS));
  return (1 - t) ** 3;
}

/**
 * The frozen starting state as it is shown during the hold: the fighters boosting in from
 * outside their marks, and the clock running up to zero, so the fighters animate and the
 * round carries straight on from it.
 */
export function roundIntroSnapshot(snapshot: RenderSnapshot, elapsed: number): RenderSnapshot {
  const share = arrivalShare(elapsed);
  const arriving = (player: RenderSnapshot['players']['P1']): RenderSnapshot['players']['P1'] => {
    const length = Math.hypot(player.pos.x, player.pos.y) || 1;
    const out = ARRIVE_DISTANCE * share / length;
    return {
      ...player,
      pos: { x: player.pos.x * (1 + out), y: player.pos.y * (1 + out) },
      boostActive: player.boostActive || share > 0.08,
      // Upright through the countdown, dropping into the fighting stance at "Engage".
      atRest: elapsed < ROUND_INTRO_SECONDS,
    };
  };
  return {
    ...snapshot,
    gameTime: snapshot.gameTime - Math.max(0, ROUND_INTRO_SECONDS - elapsed),
    players: { P1: arriving(snapshot.players.P1), P2: arriving(snapshot.players.P2) },
  };
}

/** The dunk's impact holds this long before the fall. */
const FALL_DELAY_SECONDS = 0.12;
const FALL_SECONDS = 1.7;
/** Seconds from the winning dunk to the loser vanishing into the throat, in a flash. */
const LOST_AT_SECONDS = FALL_DELAY_SECONDS + FALL_SECONDS;
/** Seconds from the winning dunk to the round's result (banner or match over), after the flash. */
export const ROUND_FINISH_SECONDS = LOST_AT_SECONDS + 0.75;
/** Turns (radians) the falling fighter swirls round the throat on its way in. */
const FALL_SWIRL = 1.3;
/** The winner's dunk lands, then follows through. */
const FOLLOW_THROUGH_AFTER_SECONDS = 0.15;

/** How far through the fall to the throat, 0 at the dunk and 1 once lost from sight. */
export function wellFallProgress(elapsed: number): number {
  return Math.min(1, Math.max(0, (elapsed - FALL_DELAY_SECONDS) / FALL_SECONDS));
}

/**
 * The frozen winning state as it is shown after the dunk: the loser, dunked, swept inward
 * along the funnel with the vortex and down to the throat (`wellFall`, which the fighter
 * renderers turn into depth, tumble and shrink); the winner follows through its dunk.
 */
export function roundFinishSnapshot(snapshot: RenderSnapshot, elapsed: number, winner: PlayerId): RenderSnapshot {
  const loserId: PlayerId = winner === 'P1' ? 'P2' : 'P1';
  const fall = wellFallProgress(elapsed);
  // Accelerating, as if it were dropping.
  const drop = fall * fall;
  const loser = snapshot.players[loserId];
  const radius = Math.hypot(loser.pos.x, loser.pos.y) * (1 - drop);
  const angle = Math.atan2(loser.pos.y, loser.pos.x) + FALL_SWIRL * drop;
  const lost: RenderSnapshot['players']['P1'] = {
    ...loser,
    pos: { x: Math.cos(angle) * radius, y: Math.sin(angle) * radius },
    boostActive: false,
    superBoost: 0,
    helpless: 0,
    // The dunked flail, held in the plunge (clipMapping.ts maps the first half of a recovery).
    recovering: 1,
    recoveryProgress: Math.min(0.45, 0.08 + fall * 0.5),
    presentationAction: 'recover',
    presentationPhase: 'recovery',
    presentationElapsedSeconds: elapsed,
    wellFall: fall,
  };
  const dunker = snapshot.players[winner];
  const followThrough = dunker.presentationAction === 'dunk' && elapsed > FOLLOW_THROUGH_AFTER_SECONDS;
  const winning: RenderSnapshot['players']['P1'] = followThrough
    ? { ...dunker, presentationAction: 'attack_recovery', presentationPhase: 'recovery', presentationElapsedSeconds: elapsed - FOLLOW_THROUGH_AFTER_SECONDS }
    : dunker;
  return {
    ...snapshot,
    gameTime: snapshot.gameTime + elapsed,
    players: winner === 'P1' ? { P1: winning, P2: lost } : { P1: lost, P2: winning },
    ...(elapsed >= LOST_AT_SECONDS ? { wellPulseSeconds: elapsed - LOST_AT_SECONDS } : {}),
  };
}
