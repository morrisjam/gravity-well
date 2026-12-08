import { describe, expect, test } from 'vitest';
import { MotionSway, WALK_SPEED, movementIntent } from './sway';

describe('motion sway', () => {
  test('intent is 1 at a full-speed walk and capped for boosts', () => {
    expect(movementIntent(WALK_SPEED, 0).x).toBeCloseTo(1);
    const boost = movementIntent(0, -72);
    expect(Math.hypot(boost.x, boost.y)).toBeCloseTo(1.5);
    expect(boost.y).toBeLessThan(0);
  });

  test('lags setting off, then overshoots a little when stopping', () => {
    const sway = new MotionSway();
    sway.update(0, 0, true, 0, true);
    sway.update(WALK_SPEED, 0, true, 1 / 60);
    expect(sway.intent.x).toBeGreaterThan(0);
    expect(sway.intent.x).toBeLessThan(0.2);
    for (let i = 0; i < 60; i += 1) sway.update(WALK_SPEED, 0, true, 1 / 60);
    expect(sway.intent.x).toBeCloseTo(1, 1);
    let lowest = 1;
    for (let i = 0; i < 60; i += 1) {
      sway.update(0, 0, true, 1 / 60);
      lowest = Math.min(lowest, sway.intent.x);
    }
    expect(lowest).toBeLessThan(-0.05);
    expect(Math.abs(sway.intent.x)).toBeLessThan(0.05);
  });

  test('hands the body to the clip when not moving freely', () => {
    const sway = new MotionSway();
    sway.update(WALK_SPEED, 0, true, 0, true);
    for (let i = 0; i < 60; i += 1) sway.update(WALK_SPEED, 0, false, 1 / 60);
    expect(Math.abs(sway.intent.x)).toBeLessThan(0.02);
  });
});
