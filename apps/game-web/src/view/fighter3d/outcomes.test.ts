import { describe, expect, test } from 'vitest';
import type { PlayerPresentationAction } from '../../sim/types';
import { detectOutcomes, type OutcomeFrame } from './outcomes';

const calm = { launchFlash: 0, breakFlash: 0, helpless: 0, recovering: 0, parry: 0, presentationAction: 'idle' as PlayerPresentationAction };
const frame = (own: Partial<typeof calm> = {}, opponent: Partial<typeof calm> = {}, winner: OutcomeFrame['winner'] = null): OutcomeFrame => ({
  own: { ...calm, ...own },
  opponent: { ...calm, ...opponent },
  winner,
});

describe('fighter outcomes', () => {
  test('tell a landed launch, being launched and a clash apart', () => {
    expect(detectOutcomes('P1', frame(), frame({ launchFlash: 0.2 }, { launchFlash: 0.2, helpless: 1 }))).toEqual(['launch_hit']);
    expect(detectOutcomes('P1', frame(), frame({ launchFlash: 0.2, helpless: 1 }, { launchFlash: 0.2 }))).toEqual(['launched']);
    expect(detectOutcomes('P1', frame(), frame({ launchFlash: 0.2 }, { launchFlash: 0.2 }))).toEqual(['clash']);
    // A fading flash is not a new hit.
    expect(detectOutcomes('P1', frame({ launchFlash: 0.2 }), frame({ launchFlash: 0.18 }, { helpless: 1 }))).toEqual([]);
  });

  test('read dunks from the target entering recovery', () => {
    expect(detectOutcomes('P1', frame(), frame({}, { recovering: 1.2 }))).toEqual(['dunk_hit']);
    expect(detectOutcomes('P2', frame(), frame({ recovering: 1.2 }))).toEqual(['dunked']);
  });

  test('read launch breaks and the round result', () => {
    expect(detectOutcomes('P1', frame({ helpless: 1 }), frame({ breakFlash: 0.3 }))).toEqual(['launch_break']);
    expect(detectOutcomes('P1', frame(), frame({}, { recovering: 0 }, 'P1'))).toEqual(['round_won']);
    expect(detectOutcomes('P2', frame(), frame({}, {}, 'P1'))).toEqual(['round_lost']);
    expect(detectOutcomes('P2', frame({}, {}, 'P1'), frame({}, {}, 'P1'))).toEqual([]);
  });

  test('see a parry that catches a launch, from both sides, but not one that runs out', () => {
    const guarding = frame({ parry: 0.2 }, { presentationAction: 'launch' });
    expect(detectOutcomes('P1', guarding, frame({ parry: 0 }, { presentationAction: 'idle' }))).toEqual(['parried']);
    const attacking = frame({ presentationAction: 'launch' }, { parry: 0.2 });
    expect(detectOutcomes('P1', attacking, frame({}, { parry: 0 }))).toEqual(['got_parried']);
    const expiring = frame({ parry: 0.01 }, { presentationAction: 'launch' });
    expect(detectOutcomes('P1', expiring, frame({ parry: 0 }))).toEqual([]);
  });

  test('see a parry that turns a dunk aside', () => {
    const guarding = frame({ parry: 0.2 }, { presentationAction: 'dunk' });
    expect(detectOutcomes('P1', guarding, frame({ parry: 0 }))).toEqual(['parried']);
    const dunking = frame({ presentationAction: 'dunk' }, { parry: 0.2 });
    expect(detectOutcomes('P1', dunking, frame({}, { parry: 0 }))).toEqual(['got_parried']);
    // A parry that ends as the dunk lands was not a parry.
    expect(detectOutcomes('P1', guarding, frame({ parry: 0, recovering: 1.2 }))).toEqual(['dunked']);
  });
});
