// Which version of the fighter sound to play, so James can compare options in game and go
// back to the original (2026-12-08). Kept on this device only; it is a listening choice,
// not part of the synced profile.
//
// - original: the first pass as shipped: hit sounds follow the effects events, which also
//   fire when attacks start and recover.
// - impact: hits sound as they land (soundDirector.ts), once each.
// - impact_subtle / impact_flavoured: on impact, plus each fighter's character layers
//   (Vanguard metal and servo, the Hollow bone and ember), quiet or a little louder.

export type SoundProfile = 'original' | 'impact' | 'impact_subtle' | 'impact_flavoured';

export const SOUND_PROFILES: readonly SoundProfile[] = ['original', 'impact', 'impact_subtle', 'impact_flavoured'];

export const SOUND_PROFILE_LABELS: Readonly<Record<SoundProfile, string>> = {
  original: 'Original',
  impact: 'On impact',
  impact_subtle: 'On impact + subtle flavour',
  impact_flavoured: 'On impact + flavour',
};

/** Character layers' gain under the hit or swing they ride on, by profile. */
export const SOUND_PROFILE_LAYER_GAIN: Readonly<Record<SoundProfile, number>> = {
  original: 0,
  impact: 0,
  impact_subtle: 0.35,
  impact_flavoured: 0.6,
};

const STORAGE_KEY = 'gravity_well.sound_profile';
let current: SoundProfile = readStored();

function readStored(): SoundProfile {
  try {
    const stored = globalThis.localStorage?.getItem(STORAGE_KEY);
    return SOUND_PROFILES.includes(stored as SoundProfile) ? stored as SoundProfile : 'original';
  } catch {
    return 'original';
  }
}

export function getSoundProfile(): SoundProfile {
  return current;
}

export function setSoundProfile(profile: SoundProfile): void {
  current = profile;
  try {
    globalThis.localStorage?.setItem(STORAGE_KEY, profile);
  } catch {
    // Storage unavailable: the choice lasts for this session.
  }
}

export function nextSoundProfile(profile: SoundProfile, direction: 1 | -1): SoundProfile {
  const index = SOUND_PROFILES.indexOf(profile);
  return SOUND_PROFILES[(index + direction + SOUND_PROFILES.length) % SOUND_PROFILES.length];
}
