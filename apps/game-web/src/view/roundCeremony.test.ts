import { describe, expect, test } from 'vitest';
import { createInitialState, getRenderSnapshot } from '../sim/sim';
import {
  ROUND_FINISH_SECONDS,
  ROUND_INTRO_SECONDS,
  ROUND_INTRO_TOTAL_SECONDS,
  arrivalShare,
  roundCallLabel,
  roundFinishSnapshot,
  roundIntroCall,
  roundIntroSnapshot,
  wellFallProgress,
} from './roundCeremony';

describe('round intro', () => {
  test('calls the round, counts three, then engages as the hold ends', () => {
    const calls = [0, 0.5, 1.3, 1.9, 2.5, ROUND_INTRO_SECONDS, ROUND_INTRO_TOTAL_SECONDS]
      .map((elapsed) => roundIntroCall(elapsed, 'Round 1')?.text ?? null);
    expect(calls).toEqual([null, 'Round 1', '3', '2', '1', 'Engage', null]);
  });

  test('names the deciding round', () => {
    expect(roundCallLabel(0, 0, 2)).toBe('Round 1');
    expect(roundCallLabel(1, 0, 2)).toBe('Round 2');
    expect(roundCallLabel(1, 1, 2)).toBe('Final round');
    expect(roundCallLabel(3, 2, 0)).toBe('Round 6');
  });

  test('boosts the fighters in from outside their marks and lands them there', () => {
    const snapshot = getRenderSnapshot(createInitialState({ seed: 1, loadout: { P1: 'vanguard', P2: 'duelist' } }));
    const start = roundIntroSnapshot(snapshot, 0);
    const landed = roundIntroSnapshot(snapshot, ROUND_INTRO_SECONDS);
    expect(Math.hypot(start.players.P1.pos.x, start.players.P1.pos.y))
      .toBeGreaterThan(Math.hypot(snapshot.players.P1.pos.x, snapshot.players.P1.pos.y) + 30);
    expect(start.players.P1.boostActive).toBe(true);
    expect(landed.players.P1.pos).toEqual(snapshot.players.P1.pos);
    expect(landed.players.P2.boostActive).toBe(snapshot.players.P2.boostActive);
    expect(arrivalShare(0)).toBe(1);
    expect(arrivalShare(5)).toBe(0);
    // At rest through the countdown, in the fighting stance from "Engage".
    expect(roundIntroSnapshot(snapshot, ROUND_INTRO_SECONDS - 0.1).players.P1.atRest).toBe(true);
    expect(landed.players.P1.atRest).toBe(false);
  });

  test('runs the shown clock up to the round start so animation carries on', () => {
    const snapshot = getRenderSnapshot(createInitialState({ seed: 1, loadout: { P1: 'vanguard', P2: 'duelist' } }));
    expect(roundIntroSnapshot(snapshot, 0).gameTime).toBeCloseTo(snapshot.gameTime - ROUND_INTRO_SECONDS);
    expect(roundIntroSnapshot(snapshot, ROUND_INTRO_SECONDS).gameTime).toBe(snapshot.gameTime);
  });

  test('drops the loser down the funnel into the throat and lets the winner follow through', () => {
    const snapshot = getRenderSnapshot(createInitialState({ seed: 1, loadout: { P1: 'vanguard', P2: 'duelist' } }));
    const dunking = { ...snapshot, players: { ...snapshot.players, P1: { ...snapshot.players.P1, presentationAction: 'dunk' as const, presentationPhase: 'active' as const } } };
    const impact = roundFinishSnapshot(dunking, 0, 'P1');
    const halfway = roundFinishSnapshot(dunking, 1, 'P1');
    const gone = roundFinishSnapshot(dunking, ROUND_FINISH_SECONDS, 'P1');
    expect(impact.players.P2.wellFall).toBe(0);
    expect(impact.wellPulseSeconds).toBeUndefined();
    expect(halfway.wellPulseSeconds).toBeUndefined();
    expect(impact.players.P2.pos.x).toBeCloseTo(snapshot.players.P2.pos.x);
    expect(impact.players.P2.presentationAction).toBe('recover');
    expect(Math.hypot(halfway.players.P2.pos.x, halfway.players.P2.pos.y))
      .toBeLessThan(Math.hypot(snapshot.players.P2.pos.x, snapshot.players.P2.pos.y));
    expect(gone.players.P2.wellFall).toBe(1);
    // The flash starts as the loser vanishes and has played out before the result shows.
    expect(gone.wellPulseSeconds).toBeGreaterThan(0.5);
    expect(Math.hypot(gone.players.P2.pos.x, gone.players.P2.pos.y)).toBeCloseTo(0);
    expect(gone.players.P1.presentationAction).toBe('attack_recovery');
    expect(gone.players.P1.wellFall).toBeUndefined();
    expect(gone.gameTime).toBeCloseTo(snapshot.gameTime + ROUND_FINISH_SECONDS);
    expect(wellFallProgress(0)).toBe(0);
  });
});

