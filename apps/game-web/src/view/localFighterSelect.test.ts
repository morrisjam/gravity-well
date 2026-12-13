import { afterEach, describe, expect, test } from 'vitest';
import { SELECTABLE_CHARACTER_IDS } from '../sim/characters';
import { resolveSeatPalette, setFighterPalettePreference } from './fighter3d/preferences';
import { FIGHTER_PALETTE_COUNT, FIGHTER_PALETTE_LABELS } from './fighter3d/paletteLabels';
import { fighterSelection } from './localFighterSelect';

describe('Local fighter selection', () => {
  afterEach(() => setFighterPalettePreference(0));

  test('uses the match colours for every selectable mirror, including wraparound', () => {
    for (const id of SELECTABLE_CHARACTER_IDS) {
      for (let index = 0; index < FIGHTER_PALETTE_COUNT; index++) {
        setFighterPalettePreference(index);
        const { note } = fighterSelection({ P1: id, P2: id }, false, index);
        expect(note).toContain('Mirror match');
        for (const seat of ['P1', 'P2'] as const) {
          expect(note).toContain(`${seat} · ${FIGHTER_PALETTE_LABELS[id][resolveSeatPalette(seat, id, id)]}`);
        }
      }
    }
  });

  test('keeps the same colour index for different fighters and omits 3D labels for sprites', () => {
    const loadout = { P1: 'bell', P2: 'duelist' };
    expect(fighterSelection(loadout, false, 2).note).toMatch(/P1 · Alt 3.*P2 · Asterion/);
    expect(fighterSelection(loadout, false, null).note).toBe('');
    expect(fighterSelection({ ...loadout, P2: 'bell' }, false, null).note).toBe('Mirror match');
  });

  test('suppresses the saved opponent and mirror hint only during the ladder', () => {
    const loadout = { P1: 'void_seer', P2: 'void_seer' };
    const ladder = fighterSelection(loadout, true, 0);
    expect(ladder.P2).toBeNull();
    expect(ladder.note).toContain('P1 · Void Seer');
    expect(ladder.note).not.toMatch(/Mirror|P2/);
    expect(fighterSelection(loadout, false, 0).P2).toBe('void_seer');
  });
});
