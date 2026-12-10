import { describe, expect, it } from 'vitest';
import { FIGHTER_PALETTE_COUNT, FIGHTER_PALETTE_LABELS, fighterPaletteLabel } from './paletteLabels';
import { FIGHTER_PALETTES, resolveFighterPalette } from './palettes';

describe('fighter palettes', () => {
  it('keeps the menu labels in step with each character\'s palette table', () => {
    expect(Object.keys(FIGHTER_PALETTE_LABELS).sort()).toEqual(Object.keys(FIGHTER_PALETTES).sort());
    for (const [characterId, palettes] of Object.entries(FIGHTER_PALETTES)) {
      expect(palettes.map((palette) => palette.label), characterId).toEqual([...FIGHTER_PALETTE_LABELS[characterId]]);
      expect(palettes, characterId).toHaveLength(FIGHTER_PALETTE_COUNT);
    }
    expect(fighterPaletteLabel(2)).toBe('Crimson Oath / Asterion / Kraken / Blood Moon / Alt 3');
  });

  it('wraps palette indices in both directions, per character', () => {
    expect(resolveFighterPalette('vanguard', FIGHTER_PALETTE_COUNT).id).toBe('vanguard');
    expect(resolveFighterPalette('duelist', -1).id).toBe('void_cold');
    expect(resolveFighterPalette('abyssal', 7).id).toBe('leviathan');
    expect(resolveFighterPalette('void_seer', -1).id).toBe('ashen');
    expect(resolveFighterPalette('bell', -1).id).toBe('alt_6');
  });

  it('defines every colour as six-digit sRGB hex', () => {
    for (const palettes of Object.values(FIGHTER_PALETTES)) {
      for (const palette of palettes) {
        for (const [key, value] of Object.entries(palette)) {
          if (key === 'id' || key === 'label') continue;
          expect(value, `${palette.id}.${key}`).toMatch(/^#[0-9a-f]{6}$/);
        }
      }
    }
  });
});
