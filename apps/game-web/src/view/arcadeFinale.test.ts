import { existsSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { stories, type Winner } from './arcadeStories';
import { PILOT_NAMES } from './matchLines';
import { pilotPortraitUrl } from './pilotPortraits';
import { castMatch } from './matchSequence';
import { PRELOAD_SAMPLE_IDS, SOUND_LIBRARY } from './audio/soundLibrary';

describe('Arcade epilogues', () => {
  test('each playable pilot gets a different scene', () => {
    expect(Object.keys(stories).sort()).toEqual(Object.keys(PILOT_NAMES).sort());
    const last = Object.values(stories).map(({ beats }) => beats[beats.length - 1].line);
    expect(new Set(last).size).toBe(5);
  });

  test.each(Object.keys(stories) as Winner[])('%s has readable cuts and shipped media', id => {
    const { seconds, sky, beats, cues } = stories[id];
    expect(existsSync(`public/assets/stages/backgrounds/${sky}-v1.svg`)).toBe(true);
    expect(seconds).toBeLessThanOrEqual(15);
    expect(beats.length).toBeGreaterThanOrEqual(4);
    expect(beats[0].at).toBe(0);
    for (const [index, beat] of beats.entries()) {
      const duration = (beats[index + 1]?.at ?? seconds) - beat.at;
      if (beat.stillAt !== undefined) {
        expect(beat.stillAt).toBeGreaterThanOrEqual(beat.at);
        expect(beat.stillAt).toBeLessThan(beat.at + duration);
      }
      expect(duration).toBeGreaterThanOrEqual(Math.max(2, beat.line.length / 16));
      expect(existsSync(`public/${pilotPortraitUrl(beat.speaker ?? id, beat.face)}`)).toBe(true);
      const speech = cues.filter(([at, path]) =>
        at >= beat.at && at < beat.at + duration && path.startsWith('pilots/'));
      expect(speech).toHaveLength(beat.line.startsWith('[') ? 0 : 1);
      if (speech.length) expect(speech[0][0] - beat.at).toBeLessThan(.7);
    }
    expect(cues.length).toBeGreaterThan(0);
    const approved = SOUND_LIBRARY.samples.flatMap(sample =>
      sample.variants.flatMap(variant => variant.sources.map(source => source.src)));
    for (const [i, [at, path]] of cues.entries()) {
      expect(at).toBeGreaterThan(cues[i - 1]?.[0] ?? 0);
      expect(at).toBeLessThan(seconds);
      expect(approved).toContain(`/assets/audio/${path}.mp3`);
      if (path.startsWith('pilots/')) expect(PRELOAD_SAMPLE_IDS).not.toContain('pilot_' + path.slice(7));
      expect(existsSync(`public/assets/audio/${path}.mp3`)).toBe(true);
    }
  });

  test('the Hollow only repeats Vigil and the last exchange uses the approved pair', () => {
    const { beats, cues } = stories.duelist;
    const dialogue = beats.filter(beat => !beat.line.startsWith('['));
    for (let i = 0; i < dialogue.length; i += 2) {
      const call = dialogue[i];
      const reply = dialogue[i + 1];
      expect(call.speaker).toBe('vanguard');
      expect(reply.speaker ?? 'duelist').toBe('duelist');
      expect(reply.line.startsWith('…')).toBe(true);
      expect(call.line.endsWith(reply.line.slice(1))).toBe(true);
    }
    const takes = castMatch('vanguard', 'duelist')!.lines.wins!;
    expect(dialogue.slice(-2).map(beat => beat.line)).toEqual(takes.map(take => take.text));
    expect(cues.slice(-2).map(cue => cue[1])).toEqual(takes.map(take => 'pilots/' + take.id));
  });
});
