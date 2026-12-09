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
  forecastReelCatch,
  planLaunchIntercept,
  predictLaunchFlight,
  resolveAiNeutralGeometry,
  resolveNeutralPositioning,
} from './aiNeutral';
import { framesToSeconds, secondsToFrames } from './moveData';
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

    // Both bodies (2.25 each) plus each fighter's own launch reach: Vanguard's lance is longer.
    expect(geometry.contactRange).toBeCloseTo(4.5 + geometry.own.launchReach, 5);
    expect(geometry.opponentContactRange).toBeCloseTo(4.5 + geometry.opponent.launchReach, 5);
    expect(geometry.contactRange).toBeGreaterThan(geometry.opponentContactRange);
    expect(geometry.separationFloor).toBeGreaterThan(geometry.contactRange);
    expect(geometry.walkLaunchReach).toBeGreaterThan(geometry.separationFloor);
    expect(geometry.boostLaunchReach).toBeGreaterThan(geometry.walkLaunchReach + 5);
    // The Duelist boosts faster; Vanguard's longer lance makes up the threat range.
    expect(geometry.opponent.boostSpeed).toBeGreaterThan(geometry.own.boostSpeed);
    expect(geometry.boostLaunchReach).toBeCloseTo(geometry.opponentBoostLaunchReach, 0);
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

describe('AI launch chase', () => {
  function launchedState(): GameState {
    const state = createInitialState({ seed: 611, loadout: { P1: 'vanguard', P2: 'vanguard' } });
    state.players.P1.pos = { x: 40, y: 30 };
    state.players.P2.pos = { x: -50, y: 5 };
    state.players.P2.vel = { x: -136, y: 20 };
    state.players.P2.helpless = state.tuning.launchHelplessSeconds;
    return state;
  }

  test('predicts a launch flight through its wrap, release and release stagger', () => {
    const state = launchedState();
    const flight = predictLaunchFlight(state, 'P2', 200);

    let maxError = 0;
    let wrapped = false;
    let simControlFrame = 0;
    for (let frame = 0; frame < flight.path.length; frame += 1) {
      const before = { ...state.players.P2.pos };
      step(state, { p1: idle(), p2: idle() }, 1 / 60);
      const actual = state.players.P2;
      const predicted = flight.path[frame];
      maxError = Math.max(maxError, Math.hypot(predicted.x - actual.pos.x, predicted.y - actual.pos.y));
      wrapped ||= Math.hypot(actual.pos.x - before.x, actual.pos.y - before.y) > 40;
      if (simControlFrame === 0 && actual.helpless <= 0 && actual.stunned <= 0) {
        simControlFrame = frame + 1;
      }
    }

    expect(wrapped).toBe(true);
    expect(maxError).toBeLessThan(1e-6);
    expect(flight.releaseFrame).not.toBeNull();
    expect(flight.controlFrame).toBe(simControlFrame);
    expect(flight.controlFrame - (flight.releaseFrame ?? 0))
      .toBe(secondsToFrames(state.tuning.launchReleaseStaggerSeconds));
  });

  test('plans the earliest intercept the chaser can reach before control returns', () => {
    const state = launchedState();
    const flight = predictLaunchFlight(state, 'P2', 200);
    const end = flight.path[flight.path.length - 1];

    const reachable = planLaunchIntercept(state, 'P1', flight, 400, 8, 1);
    expect(reachable.interceptFrame).not.toBeNull();
    expect(reachable.inTime).toBe(true);
    const point = flight.path[(reachable.interceptFrame ?? 1) - 1];
    expect(reachable.aimX).toBe(point.x);
    expect(reachable.aimY).toBe(point.y);
    // A slower chaser meets the flight later on.
    const slower = planLaunchIntercept(state, 'P1', flight, 200, 8, 1);
    expect(slower.interceptFrame ?? 0).toBeGreaterThan(reachable.interceptFrame ?? 0);

    // An attack that cannot be ready before control returns is not in time.
    expect(planLaunchIntercept(state, 'P1', flight, 400, 8, flight.controlFrame + 1).inTime).toBe(false);

    // Out of reach: aim where the flight ends.
    const unreachable = planLaunchIntercept(state, 'P1', flight, 5, 8, 1);
    expect(unreachable.interceptFrame).toBeNull();
    expect(unreachable.inTime).toBe(false);
    expect([unreachable.aimX, unreachable.aimY]).toEqual([end.x, end.y]);
  });

  test('a launch that cannot be reached is not chased', () => {
    const state = createInitialState({ seed: 612, loadout: { P1: 'vanguard', P2: 'duelist' } });
    state.players.P1.pos = { x: -60, y: 0 };
    state.players.P2.pos = { x: 20, y: 0 };
    state.players.P2.vel = { x: 0, y: 110 };
    state.players.P2.helpless = state.tuning.launchHelplessSeconds;
    const tick = tickAiController(state, 'P1', {
      ...quietController('ace', 612),
      wasOpponentHelpless: true,
      chaseSkilled: true,
    });

    // Waits towards where the opponent recovers instead of spending fuel.
    expect(tick.decision.movementIntent).toBe('neutral_spacing');
    expect(tick.input.boost).toBe(false);
    expect(tick.input.superBoost).toBe(false);
    expect(tick.input.moveX).toBeGreaterThan(0);
  });

  test('a played chase dunks a staggered opponent instead of relaunching it', () => {
    const staggered = (): GameState => {
      // The Duelist's dunk startup fits inside a fresh stagger.
      const state = placedState(10, { P1: 'duelist', P2: 'vanguard' });
      state.players.P2.stunned = state.tuning.launchReleaseStaggerSeconds;
      return state;
    };
    const chaser = (chaseSkilled: boolean): AiControllerState => ({
      ...quietController('ace', 613),
      decisionLockFrames: 0,
      wasOpponentHelpless: true,
      chaseSkilled,
    });

    const played = tickAiController(staggered(), 'P1', chaser(true));
    expect(played.next.opponentReleaseStaggered).toBe(true);
    expect(played.input.dunk).toBe(true);
    expect(played.input.launch).toBe(false);

    // A chase not played for the dunk still leaves the stagger alone.
    const unplayed = tickAiController(staggered(), 'P1', chaser(false));
    expect(unplayed.input.dunk).toBe(false);
    expect(unplayed.input.launch).toBe(false);

    // A stun that did not follow a launch (a parry or a whiff) is left to the
    // whiff punish rather than read as a release stagger.
    const whiff = tickAiController(staggered(), 'P1', { ...chaser(true), wasOpponentHelpless: false });
    expect(whiff.next.opponentReleaseStaggered).toBe(false);
    expect(whiff.decision.movementIntent).not.toBe('finish_chase');
  });
});

describe('Reel catch forecast', () => {
  const reel = { range: 13, arcCos: 0.82, aimX: 1, aimY: 0, frames: 15 };
  const pair = () => {
    const state = createInitialState({ seed: 77, loadout: { P1: 'abyssal', P2: 'vanguard' } });
    state.players.P1.pos = { x: 0, y: 0 };
    state.players.P2.pos = { x: 10, y: 0 };
    return state.players;
  };

  test('catches what stays in range and arc, carried at its velocity', () => {
    const { P1, P2 } = pair();
    expect(forecastReelCatch(P1, P2, reel)).toBe(true);
    // Backing out at a boost clears the range in the telegraph.
    P2.vel = { x: 30, y: 0 };
    expect(forecastReelCatch(P1, P2, reel)).toBe(false);
    // Stunned, it holds where it is.
    P2.stunned = 0.5;
    expect(forecastReelCatch(P1, P2, reel)).toBe(true);
  });

  test('misses one stepping out of the arc, or launched', () => {
    const { P1, P2 } = pair();
    P2.vel = { x: 0, y: 30 };
    expect(forecastReelCatch(P1, P2, reel)).toBe(false);
    P2.vel = { x: 0, y: 0 };
    P2.helpless = 1;
    expect(forecastReelCatch(P1, P2, reel)).toBe(false);
  });
});
