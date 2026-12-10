import type { PlayerId } from '../../sim/types';

export type AudioBusId = 'master' | 'music' | 'sfx' | 'voice';

export const AUDIO_SAMPLE_LIBRARY_SCHEMA_VERSION = 1 as const;

export type AudioEventType =
  | 'combat.boost'
  | 'combat.super_boost'
  | 'combat.launch'
  | 'combat.clash'
  | 'combat.parry'
  | 'combat.special'
  | 'combat.break'
  | 'combat.projectile'
  | 'combat.dunk'
  | 'combat.launch_swing'
  | 'combat.reel_catch'
  | 'combat.void_step'
  | 'combat.toll'
  | 'round.countdown'
  | 'round.engage'
  | 'round.win'
  | 'well.fall'
  | 'well.flash'
  | 'stage.lightning'
  | 'ui.move'
  | 'ui.select'
  | 'ui.back'
  | 'layer.vanguard_servo'
  | 'layer.vanguard_metal'
  | 'layer.hollow_bone'
  | 'layer.hollow_ember'
  | 'music.menu'
  | 'music.match'
  | 'music.neutral'
  | 'music.launch'
  | 'music.end'
  | 'voice.round_start'
  | 'voice.callout'
  | 'voice.announcer';

export interface AudioToneCue {
  waveform: OscillatorType;
  frequencyHz: number;
  durationSeconds: number;
  gain: number;
}

export interface AudioSampleSourceV1 {
  src: string;
  mimeType: string;
}

export interface AudioSampleVariantV1 {
  id: string;
  sources: readonly AudioSampleSourceV1[];
  /** Trim for this take (linear, 0..4), so a sample's takes play at one loudness. */
  gain?: number;
  /**
   * Looped play (setLoop) repeats this span, in seconds, once it reaches it, so a music
   * track plays its intro once. Without it the whole take loops.
   */
  loopStartSeconds?: number;
  loopEndSeconds?: number;
}

export type AudioSampleOverflowPolicy = 'drop-new' | 'steal-oldest';

export interface AudioSampleDefinitionV1 {
  id: string;
  variants: readonly AudioSampleVariantV1[];
  maxConcurrent?: number;
  overflowPolicy?: AudioSampleOverflowPolicy;
}

export interface AudioSampleLibraryV1 {
  schemaVersion: typeof AUDIO_SAMPLE_LIBRARY_SCHEMA_VERSION;
  samples: readonly AudioSampleDefinitionV1[];
}

export type AudioSampleLibrary = AudioSampleLibraryV1;

export interface AudioSampleCue {
  sampleId: string;
  defaultVariantId?: string;
  gain?: number;
  playbackRate?: number;
}

export interface AudioEvent {
  type: AudioEventType;
  playerId?: PlayerId;
  pan?: number;
  cueOverride?: AudioToneCue;
  sampleVariantId?: string;
  /** Multipliers on the route's sample gain and playback rate (pitch), for this play only. */
  gain?: number;
  playbackRate?: number;
}

/**
 * A looping sample held at a level, such as a fighter's thruster hum or the vortex bed. Set
 * it every frame with its current level; a level of 0, or null, fades it out.
 */
export interface AudioLoopRequest {
  sampleId: string;
  bus: AudioBusId;
  /** Linear gain, faded to smoothly. */
  level: number;
  pan?: number;
  playbackRate?: number;
  /** Start from the top rather than a random point (music). */
  fromStart?: boolean;
  /** With `fromStart`, begin this far in (seconds), wrapping into the loop past its end. */
  startAtSeconds?: number;
  /** Fade in and, on release or a change of sample, out over this long. */
  fadeSeconds?: number;
}

export interface AudioRoute {
  bus: AudioBusId;
  cue?: AudioToneCue;
  sample?: AudioSampleCue;
}

export type AudioRouteTable = Partial<Record<AudioEventType, AudioRoute>>;

export interface AudioDiagnostics {
  emittedEvents: number;
  routedEvents: number;
  missingRoutes: number;
  lastMissingType: AudioEventType | null;
  sampledPlays: number;
  tonePlays: number;
  sampleFallbacks: number;
  sampleConcurrencyDrops: number;
  sampleLoadFailures: number;
  unlockAttempts: number;
  unlockSuccesses: number;
}

export type AudioSinkDiagnostics = Pick<
  AudioDiagnostics,
  | 'sampledPlays'
  | 'tonePlays'
  | 'sampleFallbacks'
  | 'sampleConcurrencyDrops'
  | 'sampleLoadFailures'
  | 'unlockAttempts'
  | 'unlockSuccesses'
>;

export interface AudioSamplePreloadFailure {
  sampleId: string;
  variantId: string | null;
  reason: string;
}

export interface AudioSamplePreloadResult {
  requestedSampleIds: string[];
  loadedVariants: number;
  failures: AudioSamplePreloadFailure[];
}
