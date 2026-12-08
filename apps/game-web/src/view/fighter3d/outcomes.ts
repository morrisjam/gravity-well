import type { PlayerId, PlayerRenderSnapshot } from '../../sim/types';

// What just happened to one fighter, read from consecutive render snapshots. Effects for
// these fire from the outcome itself, not from the animation, so a whiff never looks
// like a hit and every landed launch, dunk, break and parry gets its own big cue.

export type FighterOutcome =
  /** Our launch landed; the opponent is helpless. */
  | 'launch_hit'
  /** The opponent's launch landed on us. */
  | 'launched'
  /** Both launches met. */
  | 'clash'
  /** Our dunk landed (or the opponent we launched fell into the well). */
  | 'dunk_hit'
  /** We were dunked. */
  | 'dunked'
  /** We spent a launch break to escape. */
  | 'launch_break'
  /** Our parry caught the opponent's launch. */
  | 'parried'
  /** Our launch was parried; we are stunned. */
  | 'got_parried'
  /** The round ended in our favour, or against us. */
  | 'round_won'
  | 'round_lost';

type OutcomeFields = Pick<PlayerRenderSnapshot, 'launchFlash' | 'breakFlash' | 'helpless' | 'recovering' | 'parry' | 'presentationAction'>;

export interface OutcomeFrame {
  own: OutcomeFields;
  opponent: OutcomeFields;
  winner: PlayerId | null;
}

const EPSILON = 1e-6;
/** A parry with more than this left did not run out on its own; something ended it. */
const PARRY_CUT_SHORT_SECONDS = 0.03;

const rose = (before: number, after: number): boolean => after > before + EPSILON;

export function detectOutcomes(ownId: PlayerId, previous: OutcomeFrame, current: OutcomeFrame): FighterOutcome[] {
  const outcomes: FighterOutcome[] = [];
  const { own, opponent } = current;
  if (previous.winner === null && current.winner !== null) {
    outcomes.push(current.winner === ownId ? 'round_won' : 'round_lost');
  }
  // A landed launch or clash sets the launch flash on both fighters.
  if (rose(previous.own.launchFlash, own.launchFlash)) {
    outcomes.push(own.helpless > 0 ? 'launched' : opponent.helpless > 0 ? 'launch_hit' : 'clash');
  }
  // A dunk sends its target into recovery toward the well.
  if (previous.own.recovering <= 0 && own.recovering > 0) outcomes.push('dunked');
  if (previous.opponent.recovering <= 0 && opponent.recovering > 0) outcomes.push('dunk_hit');
  if (rose(previous.own.breakFlash, own.breakFlash)) outcomes.push('launch_break');
  // A parry that catches a launch or dunk ends early and the attack never lands.
  const parryCut = (before: OutcomeFields, after: OutcomeFields, attacker: OutcomeFields): boolean =>
    before.parry > PARRY_CUT_SHORT_SECONDS
    && after.parry <= 0
    && (attacker.presentationAction === 'launch' || attacker.presentationAction === 'dunk')
    && after.helpless <= 0
    && after.recovering <= 0;
  if (parryCut(previous.own, own, previous.opponent) && !rose(previous.own.launchFlash, own.launchFlash)) outcomes.push('parried');
  if (parryCut(previous.opponent, opponent, previous.own) && !rose(previous.opponent.launchFlash, opponent.launchFlash)) outcomes.push('got_parried');
  return outcomes;
}
