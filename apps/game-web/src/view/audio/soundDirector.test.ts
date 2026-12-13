import { describe, expect, test } from 'vitest';
import { createInitialState, getRenderSnapshot } from '../../sim/sim';
import type { RenderSnapshot } from '../../sim/types';
import { roundFinishSnapshot } from '../roundCeremony';
import { pickAudioSampleVariant } from './sampleLibrary';
import { SoundDirector } from './soundDirector';
import { MUSIC_TRACKS, pickTitleTrack, PRELOAD_SAMPLE_IDS, roundMusicStart, roundMusicTrack } from './soundLibrary';
import type { SoundProfile } from './soundProfile';
import type { AudioEvent, AudioLoopRequest } from './types';

function harness(profile: SoundProfile = 'impact') {
  const events: AudioEvent[] = [];
  const loops = new Map<string, AudioLoopRequest | null>();
  const director = new SoundDirector({
    emit: (event) => events.push(event),
    setLoop: (key, request) => loops.set(key, request),
  }, () => 0.5, () => profile);
  const lines = () => events.filter((event) => event.type === 'voice.announcer').map((event) => event.sampleVariantId);
  return { director, events, loops, lines };
}

const start = (): RenderSnapshot => getRenderSnapshot(createInitialState({ seed: 1, loadout: { P1: 'vanguard', P2: 'duelist' } }));

describe('sound director', () => {
  test('holds pilot speech through the winner and optional Perfect calls', () => {
    const { director, lines } = harness();
    director.announceMatchWinner('P2', 'void_seer');
    const frame = { snapshot: null, roundCall: null, paused: false };
    director.update({ ...frame, now: 0 });
    expect(director.announcerIdle(2)).toBe(false);
    director.update({ ...frame, now: 2.12 });
    expect(lines()).toEqual(['void_seer_wins', 'perfect']);
    expect(director.announcerIdle(2.8)).toBe(false);
    expect(director.announcerIdle(3.4)).toBe(true);
  });

  test('skipping a win clears the pending calls before the next arcade opponent', () => {
    const { director, lines } = harness();
    director.announceMatchWinner('P2', 'bell');
    director.update({ now: 0, snapshot: null, roundCall: null, paused: false });
    director.cancelAnnouncements();
    director.update({ now: 3, snapshot: null, roundCall: null, paused: false });
    expect(lines()).toEqual(['bell_wins']);
    expect(director.announcerIdle(3)).toBe(true);
  });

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
    director.announceMatchWinner('P1', 'vanguard');
    for (let now = 3.1; now < 7; now += 0.1) {
      director.update({ now, snapshot: roundFinishSnapshot(won, 2 + now - 3, 'P1'), roundCall: null, paused: false });
    }
    // Never dunked this match: "Perfect".
    expect(lines()).toEqual(['lost_to_the_well', 'vanguard_wins', 'perfect']);
    expect(events.filter((event) => event.type === 'combat.dunk')).toHaveLength(1);
  });

  test('sounds a landed launch once, at the fighter struck, and counts dunks against "Perfect"', () => {
    const { director, events, lines } = harness();
    const base = start();
    director.startMatch();
    director.update({ now: 1, snapshot: base, roundCall: null, paused: false });
    const launched: RenderSnapshot = {
      ...base,
      players: {
        P1: { ...base.players.P1, launchFlash: 0.3 },
        P2: { ...base.players.P2, launchFlash: 0.3, helpless: 1 },
      },
    };
    director.update({ now: 1.02, snapshot: launched, roundCall: null, paused: false });
    const hits = events.filter((event) => event.type === 'combat.launch');
    expect(hits).toHaveLength(1);
    expect(hits[0].pan).toBeCloseTo(base.players.P2.pos.x / 30);
    const dunked: RenderSnapshot = { ...launched, players: { ...launched.players, P1: { ...launched.players.P1, recovering: 1, recoveryProgress: 0.1 } } };
    director.update({ now: 3, snapshot: dunked, roundCall: null, paused: false });
    expect(events.some((event) => event.type === 'combat.dunk')).toBe(true);
    director.announceMatchWinner('P1', 'vanguard');
    for (let now = 3.1; now < 6; now += 0.1) director.update({ now, snapshot: null, roundCall: null, paused: false });
    expect(lines()).not.toContain('perfect');
  });

  test('names the Abyssal, the Void Seer and Carillon as winners', () => {
    for (const [fighter, line] of [['abyssal', 'abyssal_wins'], ['void_seer', 'void_seer_wins'], ['bell', 'bell_wins']] as const) {
      const { director, lines } = harness();
      director.startMatch();
      director.announceMatchWinner('P2', fighter);
      for (let now = 1; now < 5; now += 0.1) director.update({ now, snapshot: null, roundCall: null, paused: false });
      expect(lines()).toEqual([line, 'perfect']);
    }
  });

  test('names no winner for a fighter without a win line, but still calls "Perfect"', () => {
    const { director, lines } = harness();
    director.startMatch();
    director.announceMatchWinner('P2', 'ace');
    for (let now = 1; now < 4; now += 0.1) director.update({ now, snapshot: null, roundCall: null, paused: false });
    expect(lines()).toEqual(['perfect']);
  });

  test('sounds a Reel catch once as it bites, at the fighter caught, in every profile', () => {
    for (const profile of ['original', 'impact'] as const) {
      const { director, events } = harness(profile);
      const base = start();
      const reeling = (caught: boolean): RenderSnapshot => ({
        ...base,
        players: { ...base.players, P1: { ...base.players.P1, reel: { dir: { x: 1, y: 0 }, caught } } },
      });
      director.update({ now: 1, snapshot: base, roundCall: null, paused: false });
      director.update({ now: 1.02, snapshot: reeling(false), roundCall: null, paused: false });
      expect(events.some((event) => event.type === 'combat.reel_catch')).toBe(false);
      director.update({ now: 1.04, snapshot: reeling(true), roundCall: null, paused: false });
      director.update({ now: 1.06, snapshot: reeling(true), roundCall: null, paused: false });
      const catches = events.filter((event) => event.type === 'combat.reel_catch');
      expect(catches).toHaveLength(1);
      expect(catches[0].playerId).toBe('P1');
      expect(catches[0].pan).toBeCloseTo(Math.max(-1, Math.min(1, base.players.P2.pos.x / 30)));
    }
  });
});

describe('the Toll', () => {
  test('rings once as the Bell\'s launch turns active, in every profile, and never for others', () => {
    for (const profile of ['original', 'impact'] as const) {
      for (const characterId of ['bell', 'vanguard'] as const) {
        const { director, events } = harness(profile);
        const base = start();
        const tolling = (phase: 'none' | 'startup' | 'active' | 'recovery'): RenderSnapshot => ({
          ...base,
          players: {
            ...base.players,
            P1: { ...base.players.P1, characterId, presentationAction: phase === 'none' ? 'idle' : 'launch', presentationPhase: phase },
          },
        });
        const phases = ['none', 'startup', 'startup', 'active', 'active', 'recovery', 'none'] as const;
        phases.forEach((phase, i) => director.update({ now: 1 + i * 0.02, snapshot: tolling(phase), roundCall: null, paused: false }));
        const tolls = events.filter((event) => event.type === 'combat.toll');
        expect(tolls, `${profile} ${characterId}`).toHaveLength(characterId === 'bell' ? 1 : 0);
        if (characterId === 'bell') expect(tolls[0].playerId).toBe('P1');
      }
    }
  });
});

describe('the Void Step', () => {
  test('sucks in from the tell\'s first frame and arrives as the void ends, in every profile', () => {
    for (const profile of ['original', 'impact'] as const) {
      const { director, events } = harness(profile);
      const base = start();
      const stepping = (phase: 'tell' | 'void' | 'arrive' | null): RenderSnapshot => ({
        ...base,
        players: { ...base.players, P1: { ...base.players.P1, ...(phase ? { voidStep: { phase, dir: { x: 1, y: 0 } } } : {}) } },
      });
      const phases = [null, 'tell', 'void', 'void', 'arrive', 'arrive', null] as const;
      phases.forEach((phase, i) => director.update({ now: 1 + i * 0.02, snapshot: stepping(phase), roundCall: null, paused: false }));
      const steps = events.filter((event) => event.type === 'combat.void_step');
      expect(steps.map((event) => event.sampleVariantId)).toEqual(['vanish', 'arrive']);
      expect(steps.every((event) => event.playerId === 'P1' && event.playbackRate === undefined)).toBe(true);
      // The suck on the tell's first update, the arrival on the first update after the void.
      expect(events.indexOf(steps[0])).toBeLessThan(events.indexOf(steps[1]));
    }
  });
});

describe('sound profiles', () => {
  const launch = (): [RenderSnapshot, RenderSnapshot] => {
    const base = start();
    return [base, { ...base, players: { P1: { ...base.players.P1, launchFlash: 0.3 }, P2: { ...base.players.P2, launchFlash: 0.3, helpless: 1 } } }];
  };

  test('the original profile leaves hits to the effects events but still calls them', () => {
    const { director, events, lines } = harness('original');
    const [before, after] = launch();
    director.update({ now: 1, snapshot: before, roundCall: null, paused: false });
    director.update({ now: 1.02, snapshot: after, roundCall: null, paused: false });
    expect(events.some((event) => event.type === 'combat.launch')).toBe(false);
    expect(lines()).toEqual(['launch']);
  });

  test('flavoured profiles add the striker\'s character layer under its hit', () => {
    const subtle = harness('impact_subtle');
    const plain = harness('impact');
    for (const { director } of [subtle, plain]) {
      const [before, after] = launch();
      director.update({ now: 1, snapshot: before, roundCall: null, paused: false });
      director.update({ now: 1.02, snapshot: after, roundCall: null, paused: false });
    }
    const layer = subtle.events.find((event) => event.type === 'layer.vanguard_metal');
    expect(layer?.gain).toBeCloseTo(0.35);
    expect(plain.events.some((event) => event.type.startsWith('layer.'))).toBe(false);
  });
});

describe('music', () => {
  test('each fighter\'s theme takes a round, and the deciding round gets the battle theme', () => {
    const tracks = [[0, 0], [1, 0], [0, 1], [1, 1]].map(([p1, p2]) => roundMusicTrack('vanguard', 'duelist', p1, p2, 2));
    expect(tracks).toEqual(['vanguard_theme', 'hollow_theme', 'hollow_theme', 'battle_theme']);
    expect(roundMusicTrack('duelist', 'vanguard', 0, 0, 3)).toBe('hollow_theme');
    expect(roundMusicTrack('duelist', 'vanguard', 2, 2, 3)).toBe('battle_theme');
    expect(roundMusicTrack('someone_new', 'duelist', 0, 0, 2)).toBe('battle_theme');
  });

  test('the Abyssal\'s rounds play its theme, the battle theme, and so does the decider', () => {
    const tracks = [[0, 0], [1, 0], [0, 1], [1, 1]].map(([p1, p2]) => roundMusicTrack('vanguard', 'abyssal', p1, p2, 2));
    expect(tracks).toEqual(['vanguard_theme', 'battle_theme', 'battle_theme', 'battle_theme']);
    expect(roundMusicTrack('abyssal', 'duelist', 0, 0, 2)).toBe('battle_theme');
    expect(roundMusicTrack('abyssal', 'duelist', 1, 0, 2)).toBe('hollow_theme');
    expect(MUSIC_TRACKS.abyssal).toBe(MUSIC_TRACKS.battle);
  });

  test('the Void Seer has her own theme, starting so its bar-48 hit lands on "Engage"', () => {
    expect(roundMusicTrack('void_seer', 'vanguard', 0, 0, 2)).toBe('void_seer_theme');
    expect(roundMusicTrack('vanguard', 'void_seer', 1, 0, 2)).toBe('void_seer_theme');
    expect(roundMusicTrack('void_seer', 'vanguard', 1, 1, 2)).toBe('battle_theme');
    expect(roundMusicStart('void_seer_theme', 2.85)).toBeCloseTo(82.322 - 2.85);
  });

  test('Carillon has her own theme, starting so its bar-56 return (with the toll) lands on "Engage"', () => {
    expect(roundMusicTrack('bell', 'vanguard', 0, 0, 2)).toBe('bell_theme');
    expect(roundMusicTrack('vanguard', 'bell', 1, 0, 2)).toBe('bell_theme');
    expect(roundMusicStart('bell_theme', 2.85)).toBeCloseTo(96.026 - 2.85);
  });

  test('plays the track from the top, keeps it running, and fades it out with none', () => {
    const { director, loops } = harness();
    director.update({ now: 1, snapshot: start(), roundCall: null, paused: false, music: 'vanguard_theme' });
    expect(loops.get('music')).toMatchObject({ sampleId: 'vanguard_theme', bus: 'music', fromStart: true });
    director.update({ now: 1.02, snapshot: start(), roundCall: null, paused: true, music: 'vanguard_theme' });
    expect(loops.get('music')?.sampleId).toBe('vanguard_theme');
    director.update({ now: 1.04, snapshot: null, roundCall: null, paused: false, music: null });
    expect(loops.get('music')).toBeNull();
  });

  test('a round\'s track starts so its big moment lands on "Engage"', () => {
    // Vanguard's first drop is 13.5 s in; 2.85 s of countdown to go starts it 2.85 s early.
    expect(roundMusicStart('vanguard_theme', 2.85)).toBeCloseTo(13.521 - 2.85);
    // Late, a track picks up where it would have been.
    expect(roundMusicStart('battle_theme', -1)).toBeCloseTo(67.207);
    expect(roundMusicStart('hollow_theme', 30)).toBe(0);
  });

  test('the title takes alternate from one visit to the next', () => {
    const stored = new Map<string, string>();
    const storage = { getItem: (key: string) => stored.get(key) ?? null, setItem: (key: string, value: string) => { stored.set(key, value); } };
    expect([pickTitleTrack(storage), pickTitleTrack(storage), pickTitleTrack(storage)])
      .toEqual([MUSIC_TRACKS.titleA, MUSIC_TRACKS.titleB, MUSIC_TRACKS.titleA]);
    expect(pickTitleTrack(undefined)).toBe(MUSIC_TRACKS.titleA);
  });

  test('passes the start point with a new track', () => {
    const { director, loops } = harness();
    director.update({ now: 1, snapshot: null, roundCall: null, paused: false, music: 'battle_theme', musicStartAt: 63.4 });
    expect(loops.get('music')).toMatchObject({ sampleId: 'battle_theme', fromStart: true, startAtSeconds: 63.4 });
  });

  test('the music is left out of the up-front preload', () => {
    for (const id of Object.values(MUSIC_TRACKS)) expect(PRELOAD_SAMPLE_IDS).not.toContain(id);
    expect(PRELOAD_SAMPLE_IDS).toContain('launch_hit');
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
