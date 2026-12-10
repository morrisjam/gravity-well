import type { PlayerId } from '../../sim/types';
import type { CharacterId } from '../../sim/characters';
import { FIGHTER_PALETTE_COUNT } from './paletteLabels';

// 3D fighter preferences: rigged 3D fighters by default, 2D sprites on request. Kept apart
// from the synced account settings; main.ts persists them under their own local storage key.

export type FighterRendererPreference = 'sprite' | '3d';
/**
 * How 3D fighters face each other: Classic rolls the body toward the opponent; Orbit, the
 * default since James chose it (2026-12-09), turns it in depth as if the two circled each
 * other (aim.ts), with the camera pitched a little further so the well lies back like a
 * floor beneath them.
 */
export type FighterOrientationPreference = 'classic' | 'orbit';
/** Orbit's extra camera pitch, in degrees; the stage's pitch limit still applies. */
export const ORBIT_CAMERA_PITCH_DEGREES = 6;

/** Characters that ship a rigged 3D model (src/view/fighter3d/generated). */
export const RIGGED_FIGHTER_IDS: ReadonlySet<string> = new Set(['vanguard', 'duelist', 'abyssal', 'void_seer', 'bell']);

const state = {
  renderer: '3d' as FighterRendererPreference,
  palette: 0,
  orientation: 'orbit' as FighterOrientationPreference,
  orbitPitch: ORBIT_CAMERA_PITCH_DEGREES,
};

export function getFighterRendererPreference(): FighterRendererPreference {
  return state.renderer;
}

export function setFighterRendererPreference(renderer: FighterRendererPreference): void {
  state.renderer = renderer;
}

export function getFighterPalettePreference(): number {
  return state.palette;
}

export function setFighterPalettePreference(index: number): void {
  state.palette = ((Math.trunc(index) % FIGHTER_PALETTE_COUNT) + FIGHTER_PALETTE_COUNT) % FIGHTER_PALETTE_COUNT;
}

export function getFighterOrientationPreference(): FighterOrientationPreference {
  return state.orientation;
}

export function setFighterOrientationPreference(orientation: FighterOrientationPreference): void {
  state.orientation = orientation;
}

/** Overrides Orbit's extra camera pitch for the session (?orbitPitch=, for comparisons). */
export function setOrbitCameraPitchDegrees(degrees: number): void {
  state.orbitPitch = Number.isFinite(degrees) ? degrees : ORBIT_CAMERA_PITCH_DEGREES;
}

/** Whether rigged fighters use the Orbit orientation. */
export function usesOrbitOrientation(): boolean {
  return state.renderer === '3d' && state.orientation === 'orbit';
}

/** Extra camera pitch, in degrees, for the fighters' orientation: Orbit's, or none. */
export function orbitCameraPitchDegrees(): number {
  return usesOrbitOrientation() ? state.orbitPitch : 0;
}

export function usesRiggedFighter(characterId: CharacterId): boolean {
  return state.renderer === '3d' && RIGGED_FIGHTER_IDS.has(characterId);
}

/**
 * Palette for a seat. P1 uses the chosen palette; in a mirror match P2 takes the next one
 * so the two never look identical. With an unknown opponent P2 assumes a mirror.
 */
export function resolveSeatPalette(playerId: PlayerId, characterId?: CharacterId, opponentCharacterId?: CharacterId): number {
  const mirror = opponentCharacterId === undefined || opponentCharacterId === characterId;
  return playerId === 'P2' && mirror ? (state.palette + 1) % FIGHTER_PALETTE_COUNT : state.palette;
}
