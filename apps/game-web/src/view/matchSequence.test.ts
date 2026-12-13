import { describe, expect, test } from 'vitest';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { castMatch, MatchSequence, matchSamples, OPEN_AT, replyAt, sampleId } from './matchSequence';
import { PILOT_NAMES } from './matchLines';
import { PRELOAD_SAMPLE_IDS, SOUND_LIBRARY } from './audio/soundLibrary';

describe('match exchanges', () => {
  test('each possible seating has the right speakers, order, gaps and outcomes', () => {
    const played = new Set<string>();
    for (const p1 of Object.keys(PILOT_NAMES)) for (const p2 of Object.keys(PILOT_NAMES)) {
      const cast = castMatch(p1, p2)!;
      expect(cast).toBeTruthy();
      const { first, lines } = cast;
      const intro = new MatchSequence(cast);
      const silent = p1 === 'duelist' && p2 === 'duelist';
      expect(lines.opening === null).toBe(silent);
      expect(lines.wins === null).toBe(silent);
      if (p1 === p2) expect(first).toBe('P1');
      if (!silent) {
        const [a, b] = lines.opening!;
        intro.advance(OPEN_AT, true);
        expect(intro.speech).toMatchObject({ speaker: first, take: a });
        expect(intro.speakerShot?.seat).toBe(first);
        expect(cast[first]).toBe(lines.first);
        intro.advance(a.seconds + lines.gap / 2, true);
        expect(intro.speech).toBeNull();
        intro.advance(replyAt(cast) - intro.elapsed + 0.01, true);
        expect(intro.speech).toMatchObject({ speaker: first === 'P1' ? 'P2' : 'P1', take: b });
        expect(intro.speakerShot?.seat).toBe(intro.speech?.speaker);
        expect(matchSamples(cast, true)).not.toContain(sampleId(b));
        if (p1 === 'duelist' || p2 === 'duelist') {
          expect(lines.second).toBe('duelist');
          expect(b.text).toMatch(/^…/);
        }
      }
      intro.advance(10, true);
      expect(intro.done).toBe(true);
      for (const id of ['P1', 'P2'] as const) {
        const win = new MatchSequence(cast, id);
        win.advance(4, false);
        expect(win.speech).toBeNull();
        expect(win.speakerShot).toBeNull();
        expect(win.done).toBe(false);
        win.advance(0.03, true);
        expect(win.speakerShot).toBeNull();
        win.advance(0.06, true);
        expect(win.speakerShot?.seat).toBe(silent ? undefined : id);
        expect(win.speech).toBeNull();
        win.advance(0.2, true);
        if (silent) expect(win.speech).toBeNull();
        else expect(win.speech).toMatchObject({ speaker: id, take: lines.wins![first === id ? 0 : 1] });
        win.advance(6, true);
        expect(win.speech).toBeNull();
        expect(win.done).toBe(true);
      }
      for (const id of matchSamples(cast, false)) played.add(id);
    }
    expect(played.size).toBe(52);
    for (const id of played) {
      expect(PRELOAD_SAMPLE_IDS).not.toContain(id);
      const file = SOUND_LIBRARY.samples.find(sample => sample.id === id)!.variants[0].sources[0].src;
      expect(existsSync(fileURLToPath(new URL('../../public' + file, import.meta.url)))).toBe(true);
    }
  });

  test('cut midway through the pause and hold the reverse angle into the fade', () => {
    const cast = castMatch('void_seer', 'vanguard')!;
    const intro = new MatchSequence(cast);
    const { gap, opening } = cast.lines;
    expect(intro.speakerShot).toEqual({ seat: 'P2', progress: 0 });
    intro.advance(replyAt(cast) - gap * 0.75, true);
    expect(intro.speech).toBeNull();
    expect(intro.speakerShot?.seat).toBe('P2');
    intro.advance(gap * 0.5, true);
    expect(intro.speech).toBeNull();
    expect(intro.speakerShot?.seat).toBe('P1');
    intro.advance(gap * 0.25 + opening![1].seconds + 0.3, true);
    expect(intro.done).toBe(false);
    expect(intro.speech).toBeNull();
    expect(intro.speakerShot?.seat).toBe('P1');
  });

  test('a slow first paint and a missed frame cannot drop the start of a line', () => {
    const shot = new MatchSequence(castMatch('void_seer', 'vanguard')!);
    shot.advanceFrame(3, true);
    expect(shot.elapsed).toBeLessThan(OPEN_AT);
    shot.advance(OPEN_AT - shot.elapsed - 0.02, true);
    shot.advanceFrame(0.8, true);
    expect(shot.speech).toMatchObject({ speaker: 'P2', offset: 0 });
    shot.advanceFrame(2.1, true);
    expect(shot.speech).toMatchObject({ speaker: 'P1', offset: 0 });
  });

  test('the Hollow has no pilot to echo in a mirror', () => {
    const cast = castMatch('duelist', 'duelist')!;
    expect(matchSamples(cast, false)).toEqual([]);
    const shot = new MatchSequence(cast);
    shot.advance(1.5, true);
    expect(shot.speech).toBeNull();
    expect(shot.speakerShot).toBeNull();
    expect(shot.done).toBe(false);
    expect(castMatch('vanguard', 'unknown')).toBeNull();
  });
});
