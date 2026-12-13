import { describe, expect, test } from 'vitest';
import { DUELIST_SEGMENTS, VANGUARD_SEGMENTS } from './clipMapping';
import { dunkDrive, dunkedClimb, dunkedDepth, dunkedFall, dunkedTiltWeight, DUNK_RECOIL_END } from './dunkMotion';

describe('dunk motion', () => {
  test('drives the dunked fighter down fast, holds a beat, then climbs back to the plane', () => {
    expect(dunkedDepth(0)).toBe(0);
    expect(dunkedDepth(0.15)).toBeGreaterThan(0.6);
    expect(dunkedDepth(0.5)).toBe(1);
    expect(dunkedDepth(0.8)).toBeGreaterThan(0.2);
    expect(dunkedDepth(0.8)).toBeLessThan(0.8);
    expect(dunkedDepth(1)).toBeCloseTo(0);
    let previous = 0;
    for (let p = 0; p <= 0.45; p += 0.01) {
      expect(dunkedDepth(p)).toBeGreaterThanOrEqual(previous);
      previous = dunkedDepth(p);
    }
  });

  test('turns back to the well on the hit and rights itself for the climb', () => {
    expect(dunkedFall(0)).toBe(0);
    expect(dunkedFall(0.1)).toBe(1);
    expect(dunkedFall(0.55)).toBe(1);
    expect(dunkedFall(0.9)).toBe(0);
  });

  test('fires the thrusters only for the climb', () => {
    expect(dunkedClimb(0.3)).toBe(0);
    expect(dunkedClimb(0.65)).toBeGreaterThan(0.8);
    expect(dunkedClimb(0.98)).toBeGreaterThan(0);
    expect(dunkedClimb(0.98)).toBeLessThan(dunkedClimb(0.65));
  });

  test('the body tips on impact and opens back into profile before the climb', () => {
    expect(dunkedTiltWeight(DUNK_RECOIL_END)).toBe(1);
    expect(dunkedTiltWeight(0.30)).toBeCloseTo(0.5);
    expect(dunkedTiltWeight(0.45)).toBe(0);
    expect(dunkedTiltWeight(0.75)).toBe(0);
  });

  test('the dunker leans in through the strike for either character', () => {
    for (const segments of [VANGUARD_SEGMENTS, DUELIST_SEGMENTS]) {
      const { clip, startup, active, recovery } = segments.dunk;
      expect(dunkDrive({ clip, frame: startup[0] }, segments)).toBe(0);
      expect(dunkDrive({ clip, frame: startup[1] }, segments)).toBe(1);
      expect(dunkDrive({ clip, frame: active[1] }, segments)).toBe(1);
      expect(dunkDrive({ clip, frame: recovery[1] }, segments)).toBe(0);
      expect(dunkDrive({ clip: segments.idle.clip, frame: startup[1] }, segments)).toBe(0);
    }
  });
});
