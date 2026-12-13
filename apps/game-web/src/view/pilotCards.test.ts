import { existsSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { SELECTABLE_CHARACTER_IDS } from '../sim/characters';
import { combatCallout, fuelRingDashes, pilotExpression } from './pilotCards';
import { PILOT_EXPRESSIONS, pilotPortraitUrl } from './pilotPortraits';

const pilot = (overrides: Partial<Parameters<typeof pilotExpression>[0]> = {}) => ({
  id: 'P1' as const, fuel: 300, maxFuel: 300, helpless: 0, recovering: 0, boostActive: false, superBoost: 0, ...overrides,
});
const calm = { fierce: false, shocked: false };

describe('pilot cards', () => {
  test.each(SELECTABLE_CHARACTER_IDS)('%s ships an ink portrait for every match expression', id => {
    for (const expression of PILOT_EXPRESSIONS) {
      const path = pilotPortraitUrl(id, expression);
      expect(existsSync(`public/${path}`), path).toBe(true);
    }
  });

  test('one cue covers a counter and its launch, while standalone parries and launches keep their names', () => {
    expect(combatCallout('parried', true)).toBe('Counter');
    expect(combatCallout('launch_hit', true)).toBeUndefined();
    expect(combatCallout('clash', true)).toBe('Clash');
    expect(combatCallout('parried', false)).toBe('Parry');
    expect(combatCallout('launch_hit', false)).toBe('Launch');
  });

  test('fuel ring lights whole segments and part of the next, always leaving the gaps', () => {
    const lengths = (share: number) => fuelRingDashes(share).split(' ').map(Number);
    const full = lengths(1);
    expect(full).toHaveLength(10);
    expect(full.reduce((sum, value) => sum + value, 0)).toBeCloseTo(100, 1);
    expect(full[1]).toBeGreaterThan(2);
    const half = lengths(0.5);
    expect(half[0]).toBeCloseTo(full[0]);
    expect(half[4]).toBeGreaterThan(0);
    expect(half[4]).toBeLessThan(full[4]);
    expect(half[6]).toBe(0);
    expect(lengths(0).every((value, i) => i % 2 === 1 || value === 0)).toBe(true);
  });

  test('expressions follow the fight, with the outcome of the round on top', () => {
    expect(pilotExpression(pilot(), null, calm)).toBe('focused');
    expect(pilotExpression(pilot({ boostActive: true }), null, calm)).toBe('straining');
    expect(pilotExpression(pilot({ fuel: 40 }), null, calm)).toBe('desperate');
    expect(pilotExpression(pilot(), null, { fierce: true, shocked: false })).toBe('fierce');
    expect(pilotExpression(pilot(), null, { fierce: true, shocked: true })).toBe('shocked');
    expect(pilotExpression(pilot({ helpless: 0.5 }), null, { fierce: true, shocked: false })).toBe('hurt');
    expect(pilotExpression(pilot({ recovering: 0.5 }), 'P1', calm)).toBe('triumphant');
    expect(pilotExpression(pilot(), 'P2', calm)).toBe('defeated');
  });
});
