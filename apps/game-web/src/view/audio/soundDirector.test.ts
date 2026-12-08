import { describe, expect, test } from 'vitest';
import { createInitialState, getRenderSnapshot } from '../../sim/sim';
import type { RenderSnapshot } from '../../sim/types';
import { roundFinishSnapshot } from '../roundCeremony';
import { pickAudioSampleVariant } from './sampleLibrary';
import { SoundDirector } from './soundDirector';
import type { AudioEvent, AudioLoopRequest } from './types';

function harness() {
  const events: AudioEvent[] = [];
  const loops = new Map<string, AudioLoopRequest | null>();
  const director = new SoundDirector({
    emit: (event) => events.push(event),
    setLoop: (key, request) => loops.set(key, request),
  }, () => 0.5);
  const lines = () => events.filter((event) => event.type === 'voice.announcer').map((event) => event.sampleVariantId);
  return { director, events, loops, lines };
}

const start = (): RenderSnapshot => getRenderSnapshot(createInitialState({ seed: 1, loadout: { P1: 'vanguard', P2: 'duelist' } }));

describe('sound director', () => {
  test('calls the round, ticks up the count and engages', () => {
    const { director, events, lines } = harness();
    const snapshot = start();
    const calls = [
      { kind: 'round', text: 'Round 1' }, { kind: 'count', text: '3' }, { kind: 'count', text: '2' },
      { kind: 'count', text: '1' }, { kind: 'engage', text: 'Engage' },
    ] as const;
    calls.forEach((call, index) => director.update({ now: 1 + index * 1.2, snapshot, roundCall: call, paused: false }));
    expect(events.filter((event) => event.type === 'round.countdown').map((event) => event.playbackRate)).toEqual([1, 1.12, 1.26]);
    expect(events.some((event) => event.type === 'round.engage')).toBe(true);
    expect(lines()).toEqual(['round_1', 'engage']);
  });

  test('keeps the vortex bed running and hums each fighter, louder on boost', () => {
    const { director, loops } = harness();
    const snapshot = start();
    director.update({ now: 1, snapshot, roundCall: null, paused: false });
    const idle = loops.get('thruster:P1')!.level;
    const boosting = { ...snapshot, players: { ...snapshot.players, P1: { ...snapshot.players.P1, boostActive: true } } };
    director.update({ now: 1.016, snapshot: boosting, roundCall: null, paused: false });
    expect(loops.get('ambience')?.level).toBe(1);
    expect(loops.get('thruster:P1')!.level).toBeGreaterThan(idle);
    director.update({ now: 1.032, snapshot: null, roundCall: null, paused: false });
    expect(loops.get('thruster:P1')).toBeNull();
    expect(loops.get('ambience')?.level).toBeLessThan(1);
  });

  test('spaces hit calls out so a flurry does not chatter', () => {
    const { director, lines } = harness();
    const base = start();
    const flash = (s: RenderSnapshot, value: number): RenderSnapshot => ({
      ...s,
      players: {
        P1: { ...s.players.P1, launchFlash: value },
        P2: { ...s.players.P2, launchFlash: value, helpless: value > 0 ? 1 : 0 },
      },
    });
    director.update({ now: 1, snapshot: base, roundCall: null, paused: false });
    director.update({ now: 1.02, snapshot: flash(base, 0.3), roundCall: null, paused: false });
    director.update({ now: 1.4, snapshot: base, roundCall: null, paused: false });
    director.update({ now: 1.42, snapshot: flash(base, 0.3), roundCall: null, paused: false });
    expect(lines()).toEqual(['launch']);
  });

  test('plays the fall, then the flash with "Lost to the Well", then names the match winner', () => {
    const { director, events, lines } = harness();
    const won = { ...start(), winner: 'P1' as const };
    director.update({ now: 1, snapshot: start(), roundCall: null, paused: false });
    director.update({ now: 1.02, snapshot: roundFinishSnapshot(won, 0.1, 'P1'), roundCall: null, paused: false });
    expect(events.filter((event) => event.type === 'well.fall').map((event) => event.sampleVariantId)).toEqual(['1', '2']);
    director.update({ now: 3, snapshot: roundFinishSnapshot(won, 2, 'P1'), roundCall: null, paused: false });
    expect(events.some((event) => event.type === 'well.flash')).toBe(true);
    director.announceMatchWinner('vanguard');
    for (let now = 3.1; now < 7; now += 0.1) {
      director.update({ now, snapshot: roundFinishSnapshot(won, 2 + now - 3, 'P1'), roundCall: null, paused: false });
    }
    expect(lines()).toEqual(['lost_to_the_well', 'vanguard_wins']);
  });
});

describe('sample variants', () => {
  test('a random pick never repeats the last take when there is a choice', () => {
    const definition = { id: 'hit', variants: ['1', '2', '3'].map((id) => ({ id, sources: [{ src: `${id}.mp3`, mimeType: 'audio/mpeg' }] })) };
    for (const roll of [0, 0.4, 0.99]) {
      expect(pickAudioSampleVariant(definition, '2', () => roll)?.id).not.toBe('2');
    }
    expect(pickAudioSampleVariant({ ...definition, variants: definition.variants.slice(0, 1) }, '1', () => 0.7)?.id).toBe('1');
  });
});
