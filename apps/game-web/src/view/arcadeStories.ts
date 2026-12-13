import type { endings } from './arcadeEnding';
import type { PilotExpression } from './pilotPortraits';
import { MATCH_LINES } from './matchLines';

export type Winner = keyof typeof endings;
export interface Beat {
  at: number;
  face: PilotExpression;
  line: string;
  speaker?: Winner;
  /** Optional fully illustrated pose, in scene seconds, for reduced motion. */
  stillAt?: number;
}

interface Story {
  sky: string;
  seconds: number;
  beats: Beat[];
  // Seconds, approved sample path, scene gain.
  cues: [number, string, number][];
}

// The last exchange is a memory of the reverse matchup, including the exact recorded tail.
const [farewell, echo] = MATCH_LINES.find(pair => pair.first === 'vanguard' && pair.second === 'duelist')!.wins!;

// Captions lead the performance slightly. Brackets are unspoken action captions.
export const stories: Record<Winner, Story> = {
  vanguard: {
    sky: 'ion-storm', seconds: 13,
    beats: [
      { at: 0, face: 'focused', line: 'I sent the watch home at dusk.' },
      { at: 3.4, face: 'shocked', line: '[Two taps on the hull]' },
      { at: 5.9, face: 'focused', line: 'I haven’t heard that signal in years.' },
      { at: 9.6, face: 'triumphant', line: 'Go on, then. I’ll take the first watch.' },
    ],
    cues: [
      [.26, 'pilots/arc_v1', 1],
      [3.4, 'sfx/vanguard_metal_1', .36], [4, 'sfx/vanguard_metal_1', .36],
      [6, 'pilots/arc_v2', 1],
      [8.65, 'sfx/vanguard_metal_3', .48], [9.25, 'sfx/vanguard_metal_3', .48],
      [9.86, 'pilots/arc_v3', 1],
    ],
  },
  bell: {
    sky: 'ruins-sunset', seconds: 13.8,
    beats: [
      { at: 0, face: 'focused', line: 'I rang for you years ago.' },
      { at: 3.25, face: 'desperate', line: 'I won’t ring twice.' },
      { at: 6.4, face: 'shocked', line: '[A bell sounds beneath the pool]' },
      { at: 9.5, face: 'focused', line: 'Oh. You were ringing for me.' },
    ],
    cues: [
      [.3, 'pilots/arc_c1', 1], [3.52, 'pilots/arc_c2', 1],
      [6.4, 'sfx/bell_toll_2', .72], [9.85, 'pilots/arc_c3', 1],
    ],
  },
  abyssal: {
    sky: 'ion-storm', seconds: 12.6,
    beats: [
      { at: 0, face: 'triumphant', line: 'All that work for one empty glove.' },
      { at: 3.5, face: 'focused', line: 'Let’s see what it’s worth.' },
      { at: 6.6, face: 'shocked', line: '[The gauntlet locks around his wrist]' },
      { at: 9.1, face: 'triumphant', line: 'Well. What did you catch?' },
    ],
    cues: [
      [.18, 'pilots/arc_a1', 1], [2.1, 'sfx/vanguard_servo_1', .13],
      [3.8, 'pilots/arc_a2', 1], [6.6, 'sfx/reel_catch_1', .6],
      [9.42, 'pilots/arc_a3', 1],
    ],
  },
  void_seer: {
    sky: 'nebula-twilight', seconds: 13,
    beats: [
      { at: 0, stillAt: 3.1, face: 'focused', line: 'Three ways home. I’ve walked them all.' },
      { at: 3.8, face: 'straining', line: 'Tomorrow, I turn…' },
      { at: 6.8, face: 'shocked', line: 'I don’t know.' },
      { at: 9.5, face: 'triumphant', line: 'I think I’ll go left.' },
    ],
    cues: [
      [.22, 'pilots/arc_s1', 1], [4, 'pilots/arc_s2', 1],
      [4.3, 'sfx/void_step_vanish', .19], [7.14, 'pilots/arc_s3', 1],
      [9.7, 'sfx/void_step_arrive', .29], [10.15, 'pilots/arc_s4', 1],
    ],
  },
  duelist: {
    sky: 'nebula-twilight', seconds: 15,
    beats: [
      { at: 0, speaker: 'vanguard', face: 'focused', line: 'There’s no one left to keep you company.' },
      { at: 3.8, face: 'fierce', line: '…keep you company.' },
      { at: 6.6, speaker: 'vanguard', face: 'hurt', line: farewell.text },
      { at: 9.5, face: 'focused', line: '[The last ship leaves]' },
      { at: 11.9, face: 'defeated', line: echo.text },
    ],
    cues: [
      [.29, 'pilots/arc_h1', 1], [3.8, 'sfx/hollow_ember_1', .28],
      [3.97, 'pilots/arc_h2', 1], [6.6, 'pilots/' + farewell.id, 1],
      [11.9, 'pilots/' + echo.id, 1],
    ],
  },
};
