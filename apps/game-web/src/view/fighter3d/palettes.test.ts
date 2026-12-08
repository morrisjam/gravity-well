import { describe, expect, it } from 'vitest';
import { FIGHTER_PALETTE_LABELS } from './paletteLabels';
import { VANGUARD_PALETTES, resolveFighterPalette } from './palettes';

describe('fighter palettes', () => {
  it('keeps the menu labels in step with the palette table', () => {
    expect(VANGUARD_PALETTES.map((palette) => palette.label)).toEqual([...FIGHTER_PALETTE_LABELS]);
  });

  it('wraps palette indices in both directions', () => {
    expect(resolveFighterPalette(VANGUARD_PALETTES.length).id).toBe(VANGUARD_PALETTES[0].id);
    expect(resolveFighterPalette(-1).id).toBe(VANGUARD_PALETTES[VANGUARD_PALETTES.length - 1].id);
  });

  it('defines every colour as six-digit sRGB hex', () => {
    for (const palette of VANGUARD_PALETTES) {
      for (const [key, value] of Object.entries(palette)) {
        if (key === 'id' || key === 'label') continue;
        expect(value, `${palette.id}.${key}`).toMatch(/^#[0-9a-f]{6}$/);
      }
    }
  });
});
