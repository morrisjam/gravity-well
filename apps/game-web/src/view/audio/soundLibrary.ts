import { MATCH_LINES } from '../matchLines';
import { sampleId } from '../matchSequence';
import type { AudioRoute, AudioSampleDefinitionV1, AudioSampleLibrary, AudioSampleVariantV1 } from './types';
import { AUDIO_SAMPLE_LIBRARY_SCHEMA_VERSION } from './types';

// Gravity Well's sound: first-pass effects, character layers and the announcer, from
// ElevenLabs on 2026-12-08.
//
// Effects (Sound Effects; prompts, takes and costs in art/review/sfx/PROVENANCE.md): each
// sound's takes are variants, picked at random without repeating. Each take carries a trim
// so its sound plays at the loudness of its role (measured over its active part): big hits
// around -16 to -19 dBFS, wind-ups and boosts -20 to -24, beds and distant crackle -27 to
// -31, menu blips -24 to -27.
//
// Announcer ("cockpit robot", James's pick: the designed Cockpit AI voice blended with the
// robot effect; art/review/announcer/ai/PROVENANCE.md): one variant per line, about -16 dBFS,
// on the dialogue bus. The Abyssal's catch and win line followed on 2026-12-09.
//
// The trims come from those measurements; re-measure when replacing a take.

const SFX_ROOT = '/assets/audio/sfx';

function take(name: string, gain: number): AudioSampleVariantV1 {
  return { id: name.slice(name.lastIndexOf('_') + 1), sources: [{ src: `${SFX_ROOT}/${name}.mp3`, mimeType: 'audio/mpeg' }], gain };
}

function sample(
  id: string,
  variants: AudioSampleVariantV1[],
  maxConcurrent: number,
  overflowPolicy: AudioSampleDefinitionV1['overflowPolicy'],
): AudioSampleDefinitionV1 {
  return { id, variants, maxConcurrent, overflowPolicy };
}

const MUSIC_ROOT = '/assets/audio/music';

/** A music track that plays its intro once, then repeats from loopStart to loopEnd. */
function track(id: string, file: string, gain: number, loopStartSeconds: number, loopEndSeconds: number): AudioSampleDefinitionV1 {
  return {
    id,
    variants: [{ id: '1', sources: [{ src: `${MUSIC_ROOT}/${file}.mp3`, mimeType: 'audio/mpeg' }], gain, loopStartSeconds, loopEndSeconds }],
    maxConcurrent: 1,
    overflowPolicy: 'steal-oldest',
  };
}

const ANNOUNCER_ROOT = '/assets/audio/announcer';

function line(name: AnnouncerLine, gain: number): AudioSampleVariantV1 {
  return { id: name, sources: [{ src: `${ANNOUNCER_ROOT}/${name}.mp3`, mimeType: 'audio/mpeg' }], gain };
}

/** The announcer's lines, played as variants of one sample so a new call cuts the last. */
export type AnnouncerLine =
  | 'round_1' | 'round_2' | 'final_round' | 'engage'
  | 'launch' | 'dunk' | 'parry' | 'break' | 'clash'
  | 'perfect' | 'vanguard_wins' | 'hollow_wins' | 'abyssal_wins' | 'void_seer_wins' | 'bell_wins' | 'lost_to_the_well';

// Register both sets for asset validation, but request only the active scene's takes.
const pilotSamples = new Map<string, AudioSampleDefinitionV1>();
function addPilotSample(id: string, file: string) {
  pilotSamples.set(id, sample(id, [{
    id: '1', sources: [{ src: `/assets/audio/pilots/${file}.mp3`, mimeType: 'audio/mpeg' }], gain: 1.32,
  }], 1, 'steal-oldest'));
}
for (const pair of MATCH_LINES) {
  for (const take of [...pair.opening ?? [], ...pair.wins ?? []]) {
    addPilotSample(sampleId(take), take.id);
  }
}
for (const take of 'v1 v2 v3 c1 c2 c3 a1 a2 a3 s1 s2 s3 s4 h1 h2'.split(' ')) {
  addPilotSample('pilot_arc_' + take, 'arc_' + take);
}

export const SOUND_LIBRARY: AudioSampleLibrary = {
  schemaVersion: AUDIO_SAMPLE_LIBRARY_SCHEMA_VERSION,
  samples: [
  ...pilotSamples.values(),
  // Lance or claw wind-up whoosh, under the hit.
  sample('launch_swing', [take('launch_swing_1', 0.966), take('launch_swing_2', 0.653), take('launch_swing_3', 0.759)], 4, 'steal-oldest'),
  // A launch connecting.
  sample('launch_hit', [take('launch_hit_1', 1.109), take('launch_hit_2', 1.462), take('launch_hit_3', 0.871)], 3, 'steal-oldest'),
  // A dunk connecting: the biggest hit.
  sample('dunk_slam', [take('dunk_slam_1', 1.216), take('dunk_slam_2', 0.881), take('dunk_slam_3', 1.012)], 2, 'steal-oldest'),
  // Crystalline deflect.
  sample('parry', [take('parry_1', 1.758), take('parry_2', 1.679), take('parry_3', 1.047)], 2, 'steal-oldest'),
  // Two attacks colliding.
  sample('clash', [take('clash_1', 1.047), take('clash_2', 0.955), take('clash_3', 1.059)], 2, 'steal-oldest'),
  // Bursting out of a launch.
  sample('break', [take('break_1', 1.216), take('break_2', 1.274)], 2, 'steal-oldest'),
  // Energy barrier or dash.
  sample('special', [take('special_1', 0.804), take('special_2', 0.631)], 2, 'steal-oldest'),
  // The Abyssal Reel catching: a whip crack and a hook biting into armour, at -18 dBFS
  // like a launch landing.
  sample('reel_catch', [take('reel_catch_1', 0.861), take('reel_catch_2', 1.135), take('reel_catch_3', 1.189)], 2, 'steal-oldest'),
  // The Void Seer's Void Step ("Air", art/review/sfx/void_step): the suck through the tell,
  // snapping shut as it vanishes, then the arrival 8 frames later (soundDirector.ts).
  sample('void_step', [take('void_step_vanish', 0.770), take('void_step_arrive', 0.531)], 2, 'steal-oldest'),
  // The Bell's Toll (art/source/blender/bell_toll_sfx.py): the opening's procedural bell,
  // cut to a 1.6 s ring and levelled with the Reel catch. Synthesised, no credits.
  sample('bell_toll', [take('bell_toll_1', 0.80), take('bell_toll_2', 0.82), take('bell_toll_3', 1.25)], 2, 'steal-oldest'),
  // Energy bolt fired.
  sample('projectile_fire', [take('projectile_fire_1', 0.447), take('projectile_fire_2', 0.394)], 3, 'steal-oldest'),
  // Thruster ignition.
  sample('boost', [take('boost_1', 0.575), take('boost_2', 0.422), take('boost_3', 0.610)], 2, 'steal-oldest'),
  // Afterburner ignition and roar.
  sample('super_boost', [take('super_boost_1', 0.457), take('super_boost_2', 0.519)], 2, 'steal-oldest'),
  // Steady thruster hum, looped per fighter at its thrust.
  sample('thruster_loop', [take('thruster_loop_1', 0.237)], 1, 'steal-oldest'),
  // The loser plunging, played as both takes layered: 1 the bright whoosh, 2 the deep drop.
  // Both at -19 dBFS (James: give the fall more weight).
  sample('well_fall', [take('well_fall_1', 1.175), take('well_fall_2', 0.452)], 2, 'steal-oldest'),
  // Sub boom and shimmer as the loser is lost.
  sample('well_flash', [take('well_flash_1', 1.216), take('well_flash_2', 1.318)], 1, 'steal-oldest'),
  // Low cosmic drone, looped under everything.
  sample('vortex_ambience', [take('vortex_ambience_1', 0.260)], 1, 'steal-oldest'),
  // Distant discharge in the vortex.
  sample('lightning_crackle', [take('lightning_crackle_1', 0.407), take('lightning_crackle_2', 0.417), take('lightning_crackle_3', 0.355)], 2, 'drop-new'),
  // Round countdown pulse, pitched up for 3, 2, 1.
  sample('countdown_tick', [take('countdown_tick_1', 0.422)], 2, 'steal-oldest'),
  // Swell into impact as control unlocks.
  sample('engage', [take('engage_1', 0.881), take('engage_2', 0.881)], 1, 'steal-oldest'),
  // Synthetic stinger for the round result.
  sample('round_win', [take('round_win_1', 1.035), take('round_win_2', 0.923)], 1, 'steal-oldest'),
  // Menu selection moving.
  sample('ui_move', [take('ui_move_1', 0.813), take('ui_move_2', 0.813)], 2, 'steal-oldest'),
  // Menu confirm.
  sample('ui_select', [take('ui_select_1', 0.288), take('ui_select_2', 0.442)], 2, 'steal-oldest'),
  // Menu back.
  sample('ui_back', [take('ui_back_1', 0.162)], 2, 'steal-oldest'),
  // Character layers, laid quietly under a fighter's swings, hits and boosts by the
  // flavoured sound profiles (soundProfile.ts). Trimmed to -20 dBFS; the profile scales
  // them down from there. Vanguard: servo whine and armour ring. The Hollow: bone clatter
  // and ember flare.
  sample('vanguard_servo', [take('vanguard_servo_1', 1.365), take('vanguard_servo_2', 1.161), take('vanguard_servo_3', 1.202)], 2, 'steal-oldest'),
  sample('vanguard_metal', [take('vanguard_metal_1', 0.881), take('vanguard_metal_2', 1.641), take('vanguard_metal_3', 1.175)], 2, 'steal-oldest'),
  sample('hollow_bone', [take('hollow_bone_1', 2.089), take('hollow_bone_2', 1.698), take('hollow_bone_3', 2.570)], 2, 'steal-oldest'),
  sample('hollow_ember', [take('hollow_ember_1', 2.427), take('hollow_ember_2', 1.884), take('hollow_ember_3', 1.799)], 2, 'steal-oldest'),
    {
      id: 'announcer',
      maxConcurrent: 1,
      overflowPolicy: 'steal-oldest',
      variants: [
      line('round_1', 1.189),
      line('round_2', 1.245),
      line('final_round', 1.365),
      line('engage', 1.303),
      line('launch', 1.462),
      line('dunk', 1.531),
      line('parry', 1.514),
      line('break', 1.905),
      line('clash', 1.718),
      line('perfect', 2.317),
      // "Vigil wins." (2026-12-10, art/review/announcer/vigil) under Vanguard's line id.
      line('vanguard_wins', 1.413),
      line('hollow_wins', 1.479),
      line('abyssal_wins', 1.603),
      line('void_seer_wins', 1.622),
      // "Carillon wins." (2026-12-10, art/review/announcer/carillon).
      line('bell_wins', 1.429),
      line('lost_to_the_well', 1.585),
      ],
    },
  // Music (ElevenLabs Music round 2, composed section by section; James kept all five,
  // 2026-12-08; art/review/music/PROVENANCE.md), trimmed to about -18 dB under the music
  // bus. Loop points are on whole bars (art/review/music/round2/loops.json).
  track('vanguard_theme', 'vanguard_theme_v2', 0.573, 15.214, 103.102),
  track('hollow_theme', 'hollow_theme_v2', 0.552, 18.879, 114.879),
  track('battle_theme', 'battle_theme_v2', 0.525, 33.117, 125.808),
  // The Void Seer's (2026-12-10, art/review/music/void_seer take B): loops bars 24-64.
  track('void_seer_theme', 'void_seer_theme', 0.465, 41.174, 109.750),
  // Carillon's (2026-12-10, art/review/music/bell take A, spliced: its plateau returns at bar 56
  // with its own toll on the downbeat): loops bars 16-64.
  track('bell_theme', 'bell_theme', 0.982, 27.460, 109.740),
  track('title_theme_a', 'title_theme_a', 0.783, 35.984, 83.963),
  track('title_theme_b', 'title_theme_b', 1.065, 23.989, 75.961),
  ],
};

/**
 * Music tracks, loaded when first played rather than up front, since each is large. The
 * battle theme is also the Abyssal's own (James, 2026-12-09).
 */
export const MUSIC_TRACKS = {
  vanguard: 'vanguard_theme',
  duelist: 'hollow_theme',
  abyssal: 'battle_theme',
  void_seer: 'void_seer_theme',
  bell: 'bell_theme',
  battle: 'battle_theme',
  titleA: 'title_theme_a',
  titleB: 'title_theme_b',
} as const;
export type MusicTrackId = typeof MUSIC_TRACKS[keyof typeof MUSIC_TRACKS];
const MUSIC_TRACK_IDS: ReadonlySet<string> = new Set(Object.values(MUSIC_TRACKS));

/** Shared effects and announcer, for the preload when audio unlocks. */
export const PRELOAD_SAMPLE_IDS = SOUND_LIBRARY.samples.map((sample) => sample.id).filter((id) => !MUSIC_TRACK_IDS.has(id) && !pilotSamples.has(id));

/**
 * Where each match track's big moment starts, in seconds: Vanguard's first drop, the
 * Hollow's groove, and the battle theme's unison drop (the guitar and synth leads playing
 * the hook together). A round's track starts so this lands on "Engage", so a single round
 * reaches the hook and, about half a minute in, the fuzz-guitar or chant section (James:
 * the tracks were too long to hear their best bits in a match).
 */
const MUSIC_ENGAGE_AT: Readonly<Partial<Record<MusicTrackId, number>>> = {
  vanguard_theme: 13.521,
  hollow_theme: 13.714,
  battle_theme: 66.207,
  void_seer_theme: 82.322,
  bell_theme: 96.026,
};

/** Where to start a round's track, `secondsToEngage` before the round's "Engage". */
export function roundMusicStart(track: MusicTrackId, secondsToEngage: number): number {
  return Math.max(0, (MUSIC_ENGAGE_AT[track] ?? 0) - secondsToEngage);
}

const TITLE_TRACK_KEY = 'gravity_well.title_track';

/**
 * The title and menu track for this visit: the two takes alternate from one visit to the
 * next, so both are heard in place while James picks one.
 */
export function pickTitleTrack(storage: Pick<Storage, 'getItem' | 'setItem'> | undefined = globalThis.localStorage): MusicTrackId {
  let last: string | null = null;
  try {
    last = storage?.getItem(TITLE_TRACK_KEY) ?? null;
  } catch {
    // Storage unavailable: start with A.
  }
  const next = last === MUSIC_TRACKS.titleA ? MUSIC_TRACKS.titleB : MUSIC_TRACKS.titleA;
  try {
    storage?.setItem(TITLE_TRACK_KEY, next);
  } catch {
    // Storage unavailable: this visit's pick isn't remembered.
  }
  return next;
}

/**
 * The track for a round: the first fighter's theme on odd rounds, the second's on even
 * rounds, and the battle theme on the deciding round (James's picks, 2026-12-08). The
 * Abyssal's theme is the battle theme, so its rounds and the decider share a track; when
 * they follow one another it plays on rather than starting again at the drop.
 */
export function roundMusicTrack(
  p1CharacterId: string,
  p2CharacterId: string,
  p1Wins: number,
  p2Wins: number,
  roundsToWin: number,
): MusicTrackId {
  const theme = (characterId: string): MusicTrackId => MUSIC_TRACKS[characterId as 'vanguard' | 'duelist' | 'abyssal' | 'void_seer' | 'bell'] ?? MUSIC_TRACKS.battle;
  if (roundsToWin > 1 && p1Wins === roundsToWin - 1 && p2Wins === roundsToWin - 1) return MUSIC_TRACKS.battle;
  return (p1Wins + p2Wins) % 2 === 0 ? theme(p1CharacterId) : theme(p2CharacterId);
}

/** Samples looped with AudioSystem.setLoop rather than played by event. */
export const SOUND_LOOPS = { thruster: 'thruster_loop', ambience: 'vortex_ambience' } as const;

const sfx = (sampleId: string): AudioRoute => ({ bus: 'sfx', sample: { sampleId } });

/**
 * Event routes to the samples, laid over the tone routes (system.ts), whose tones stand in
 * while a sample loads. The fall's two layers are played as two events, one per take.
 */
export const SOUND_ROUTES = {
  'voice.announcer': { bus: 'voice', sample: { sampleId: 'announcer' } },
  'combat.launch_swing': sfx('launch_swing'),
  'combat.reel_catch': sfx('reel_catch'),
  'combat.void_step': sfx('void_step'),
  'combat.toll': sfx('bell_toll'),
  'combat.launch': sfx('launch_hit'),
  'combat.dunk': sfx('dunk_slam'),
  'combat.parry': sfx('parry'),
  'combat.clash': sfx('clash'),
  'combat.break': sfx('break'),
  'combat.special': sfx('special'),
  'combat.projectile': sfx('projectile_fire'),
  'combat.boost': sfx('boost'),
  'combat.super_boost': sfx('super_boost'),
  'round.countdown': sfx('countdown_tick'),
  'round.engage': sfx('engage'),
  'round.win': sfx('round_win'),
  'well.fall': sfx('well_fall'),
  'well.flash': sfx('well_flash'),
  'stage.lightning': sfx('lightning_crackle'),
  'ui.move': sfx('ui_move'),
  'ui.select': sfx('ui_select'),
  'ui.back': sfx('ui_back'),
  'layer.vanguard_servo': sfx('vanguard_servo'),
  'layer.vanguard_metal': sfx('vanguard_metal'),
  'layer.hollow_bone': sfx('hollow_bone'),
  'layer.hollow_ember': sfx('hollow_ember'),
} as const;
