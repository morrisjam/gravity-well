import { describe, expect, test } from 'vitest';
import {
  createAiController,
  createDefaultAiBehaviorTuning,
  tickAiController,
  type AiControllerState,
  type AiDifficultyId,
} from './ai';
import {
  estimateBoostBrakeTravel,
  forecastLaunchContact,
  resolveAiNeutralGeometry,
  resolveNeutralPositioning,
} from './aiNeutral';
import { framesToSeconds } from './moveData';
import { createInitialState, step } from './sim';
import type { GameState, PlayerFrameInput } from './types';

const idle = (): PlayerFrameInput => ({
  moveX: 0, moveY: 0, boost: false, superBoost: false,
  launch: false, special: false, dunk: false, parry: false, breakLaunch: false,
});

function placedState(p2X: number, loadout = { P1: 'vanguard', P2: 'vanguard' }): GameState {
  const state = createInitialState({ seed: 501, loadout });
  state.players.P1.pos = { x: -20, y: 0 };
  state.players.P2.pos = { x: -20 + p2X, y: 0 };
  return state;
}

function quietController(profileId: AiDifficultyId, seed = 501): AiControllerState {
  return {
    ...createAiController({
      seed,
      profileId,
      behaviorTuning: { ...createDefaultAiBehaviorTuning(), errorRateScale: 0 },
    }),
    reactionFramesRemaining: 0,
  };
}

describe('AI neutral geometry', () => {
  test('derives launch reach from authored movement and timing', () => {
    const state = placedState(14, { P1: 'vanguard', P2: 'duelist' });
    const geometry = resolveAiNeutralGeometry(state, 'P1');

    expect(geometry.contactRange).toBeCloseTo(7.3, 5);
    expect(geometry.separationFloor).toBeGreaterThan(geometry.contactRange);
    expect(geometry.walkLaunchReach).toBeGreaterThan(geometry.separationFloor);
    expect(geometry.boostLaunchReach).toBeGreaterThan(geometry.walkLaunchReach + 5);
    // The faster-boosting Duelist threatens from further away.
    expect(geometry.opponentBoostLaunchReach).toBeGreaterThan(geometry.boostLaunchReach);
    expect(estimateBoostBrakeTravel(geometry.own)).toBeGreaterThan(0);
  });

  test('forecasts a launch from movement, boost alignment, and the defender response', () => {
    const geometry = resolveAiNeutralGeometry(placedState(9), 'P1');
    const base = {
      attackerClosingSpeed: 0,
      defenderOpeningSpeed: 0,
      tangentialSpeed: 0,
      attacker: geometry.own,
      defender: geometry.opponent,
      contactRange: geometry.contactRange,
    };

    expect(forecastLaunchContact({ ...base, distance: 9, attackerMode: 'walk', defenderMode: 'retreat' }).connects)
      .toBe(false);
    const boosted = forecastLaunchContact({ ...base, distance: 15, attackerMode: 'boost', defenderMode: 'coast' });
    expect(boosted.connects).toBe(true);
    expect(boosted.contactFrame).toBeGreaterThan(geometry.own.launchStartupFrames);
    expect(forecastLaunchContact({
      ...base, distance: 15, attackerMode: 'boost', defenderMode: 'coast', attackerBoostAlignment: 0.4,
    }).connects).toBe(false);
  });

  test('prefers the centre side without a well and the outer side with one', () => {
    const state = placedState(12);
    // P1 sits on the boundary side of P2, which is away from the centre.
    state.players.P2.pos = { x: 30, y: 0 };
    state.players.P1.pos = { x: 30, y: 12 };
    const centreSide = resolveNeutralPositioning(state, 'P1');
    expect(centreSide.preferredStrafeSign).not.toBe(0);

    state.tuning.wellCoreRadius = 12;
    state.tuning.wellCoronaRadius = 34;
    state.tuning.wellCoronaDrainPerSecond = 6;
    const outerSide = resolveNeutralPositioning(state, 'P1');
    expect(outerSide.preferredStrafeSign).toBe(-centreSide.preferredStrafeSign);

    // A half-turn of the arena preserves the orbit direction.
    const rotated = structuredClone(state);
    rotated.players.P1.pos = { x: -30, y: -12 };
    rotated.players.P2.pos = { x: -30, y: 0 };
    expect(resolveNeutralPositioning(rotated, 'P1').preferredStrafeSign)
      .toBe(outerSide.preferredStrafeSign);
  });
});

describe('AI neutral game', () => {
  test('strafes around the opponent at the edge of its reach while spacing', () => {
    const state = placedState(13);
    const tick = tickAiController(state, 'P1', {
      ...quietController('ace'),
      neutralPlan: 'space',
      neutralPlanFramesRemaining: 40,
      neutralTargetDistance: 13,
      neutralStrafeSign: 1,
      neutralStrafeFramesRemaining: 30,
    });

    expect(tick.decision.movementIntent).toBe('neutral_spacing');
    expect(Math.abs(tick.input.moveY)).toBeGreaterThan(Math.abs(tick.input.moveX));
    expect(tick.input.launch).toBe(false);
    expect(tick.input.boost).toBe(false);
  });

  test('probes into the opponent reach without committing', () => {
    const state = placedState(14);
    const tick = tickAiController(state, 'P1', {
      ...quietController('ace'),
      neutralPlan: 'probe',
      neutralPlanFramesRemaining: 30,
      neutralTargetDistance: 9.5,
      neutralStrafeFramesRemaining: 30,
    });

    expect(tick.decision.movementIntent).toBe('neutral_probe');
    expect(tick.input.moveX).toBeGreaterThan(0.5);
    expect(tick.input.launch).toBe(false);
  });

  test('steps out of a launch that cannot reach instead of parrying it', () => {
    const out = placedState(10.5);
    out.players.P2.launchStartup = framesToSeconds(5);
    const read = {
      ...quietController('ace'),
      opponentLaunchWhiffRead: true,
      observedOpponentLaunchCommitment: true,
    };
    const evade = tickAiController(out, 'P1', read);
    expect(evade.decision.movementIntent).toBe('bait_evade');
    expect(evade.input.moveX).toBeLessThan(-0.5);
    expect(evade.input.parry).toBe(false);

    const close = placedState(6);
    close.players.P2.launchStartup = framesToSeconds(5);
    const answer = tickAiController(close, 'P1', read);
    expect(answer.decision.movementIntent).not.toBe('bait_evade');
    expect(answer.decision.candidates.parry.eligible).toBe(true);
  });

  test('punishes a whiff with a boosted launch timed to land in its recovery', () => {
    const state = placedState(15);
    state.players.P2.endLag = framesToSeconds(38);
    state.players.P2.cool.launch = framesToSeconds(38);
    let controller: AiControllerState = {
      ...quietController('ace'),
      punishWindowFrames: 10,
      punishAccepted: true,
    };
    const reasons: string[] = [];
    for (let frame = 0; frame < 30 && state.players.P2.helpless <= 0; frame += 1) {
      const tick = tickAiController(state, 'P1', controller);
      controller = tick.next;
      if (tick.decision.selectedAction) {
        reasons.push(`${tick.decision.selectedAction}:${tick.decision.selectedReason}`);
      }
      step(state, { p1: tick.input, p2: idle() }, 1 / 60);
    }

    expect(reasons[0]).toBe('launch:whiff_punish');
    expect(state.players.P2.helpless).toBeGreaterThan(0);
    expect(state.players.P2.lastLaunchedBy).toBe('P1');
  });

  test('a feint boosts in and aborts without committing to an attack', () => {
    const state = placedState(21);
    let controller: AiControllerState = {
      ...quietController('ace'),
      neutralPlan: 'feint',
      neutralPlanFramesRemaining: 75,
      neutralApproachStarted: false,
      neutralTargetDistance: 21,
      neutralStrafeFramesRemaining: 60,
    };
    let boostedFrames = 0;
    let releasedAfterBoost = false;
    let attacked = false;
    let movedBackOut = false;
    for (let frame = 0; frame < 40; frame += 1) {
      const tick = tickAiController(state, 'P1', controller);
      controller = tick.next;
      attacked ||= tick.input.launch || tick.input.special || tick.input.dunk;
      if (tick.input.boost) boostedFrames += 1;
      else if (boostedFrames > 0) releasedAfterBoost = true;
      step(state, { p1: tick.input, p2: idle() }, 1 / 60);
      const dx = state.players.P2.pos.x - state.players.P1.pos.x;
      movedBackOut ||= releasedAfterBoost && state.players.P1.vel.x * Math.sign(dx) < -1;
    }

    expect(boostedFrames).toBeGreaterThanOrEqual(2);
    expect(releasedAfterBoost).toBe(true);
    expect(attacked).toBe(false);
    expect(movedBackOut).toBe(true);
  });

  test('a resource-aware fighter holds its break until a dunk commits against it', () => {
    const state = placedState(30);
    state.players.P1.helpless = 4;
    state.players.P1.vel = { x: -110, y: 0 };
    state.players.P1.launchBreaks = 2;
    state.players.P1.fuel = state.players.P1.maxFuel * 0.4;
    let controller: AiControllerState = {
      ...quietController('ace'),
      wasHelpless: true,
      launchBreakPlanned: true,
      launchBreakAwaitsThreat: true,
      launchBreakDelayFramesRemaining: 0,
    };
    for (let frame = 0; frame < 20; frame += 1) {
      const tick = tickAiController(state, 'P1', controller);
      controller = tick.next;
      expect(tick.input.breakLaunch).toBe(false);
    }

    state.players.P2.pos = { x: state.players.P1.pos.x + 7, y: 0 };
    state.players.P2.dunkStartup = framesToSeconds(20);
    let broke = false;
    for (let frame = 0; frame < 6 && !broke; frame += 1) {
      const tick = tickAiController(state, 'P1', controller);
      controller = tick.next;
      broke = tick.input.breakLaunch;
    }
    expect(broke).toBe(true);
  });

  test('a low-fuel retreat does not boost into the opponent it is leaving', () => {
    const state = placedState(10);
    state.players.P1.fuel = state.players.P1.maxFuel * 0.12;
    const tick = tickAiController(state, 'P1', quietController('veteran'));

    expect(tick.decision.movementIntent).toBe('low_fuel_retreat');
    expect(tick.input.moveX).toBeLessThan(0);
    expect(tick.input.boost).toBe(false);
  });

  test('the fighter with the fuel lead presses a low-fuel opponent', () => {
    const state = placedState(22);
    state.players.P2.fuel = state.players.P2.maxFuel * 0.2;
    const tick = tickAiController(state, 'P1', {
      ...quietController('rookie'),
      neutralPlan: 'direct',
      neutralPlanFramesRemaining: 600,
    });

    expect(tick.decision.movementIntent).toBe('depleted_target_pressure');
    expect(tick.input.moveX).toBeGreaterThan(0.5);
  });

  test('spacing play scales from rookie to ace', () => {
    const run = (profileId: AiDifficultyId) => {
      const starts: Record<string, number> = {};
      for (const seed of [777, 778, 779]) {
        const state = createInitialState({ seed, loadout: { P1: 'vanguard', P2: 'duelist' } });
        const controllers = {
          P1: createAiController({ seed: seed * 3, profileId }),
          P2: createAiController({ seed: seed * 5, profileId }),
        };
        for (let frame = 0; frame < 2_400 && !state.winner; frame += 1) {
          const ticks = {
            P1: tickAiController(state, 'P1', controllers.P1),
            P2: tickAiController(state, 'P2', controllers.P2),
          };
          for (const id of ['P1', 'P2'] as const) {
            const plan = ticks[id].next.neutralPlan;
            if (plan !== 'none' && plan !== controllers[id].neutralPlan) {
              starts[plan] = (starts[plan] ?? 0) + 1;
            }
            controllers[id] = ticks[id].next;
          }
          step(state, { p1: ticks.P1.input, p2: ticks.P2.input }, 1 / 60);
        }
      }
      const total = Object.values(starts).reduce((sum, count) => sum + count, 0);
      return { starts, directShare: (starts.direct ?? 0) / Math.max(1, total) };
    };
    const rookie = run('rookie');
    const ace = run('ace');

    expect(rookie.directShare).toBeGreaterThan(0.6);
    expect(ace.directShare).toBeLessThan(0.3);
    expect((ace.starts.feint ?? 0) + (ace.starts.probe ?? 0)).toBeGreaterThan(0);
    expect(rookie.starts.feint ?? 0).toBe(0);
  });
});
