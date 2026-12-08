import { afterEach, describe, expect, it } from 'vitest';
import { resolveSeatPalette, setFighterPalettePreference } from './preferences';

describe('fighter seat palettes', () => {
  afterEach(() => setFighterPalettePreference(0));

  it('moves P2 to the next palette only in a mirror match', () => {
    setFighterPalettePreference(2);
    expect(resolveSeatPalette('P1', 'vanguard', 'vanguard')).toBe(2);
    expect(resolveSeatPalette('P2', 'vanguard', 'vanguard')).toBe(3);
    expect(resolveSeatPalette('P2', 'duelist', 'vanguard')).toBe(2);
    // Without the opponent known yet, P2 assumes a mirror.
    expect(resolveSeatPalette('P2', 'duelist')).toBe(3);
  });

  it('wraps P2 past the last palette', () => {
    setFighterPalettePreference(5);
    expect(resolveSeatPalette('P2', 'vanguard', 'vanguard')).toBe(0);
  });
});
