import * as THREE from 'three';
import type { StageAtmosphereTokens } from '../stageAtmosphere';

// Lighting shared by every rigged fighter. Fighters use their own cel shader rather than
// the scene's lights, so the stage steers them through these values: the key light comes
// from the stage's key direction (kept in front so faces stay lit), the rim takes the
// stage's accent colour, and the Well light backlights each fighter from the well's core
// in the core's colour, so fighters stand out against the stage on the side facing it.

const DEFAULT_RIM = new THREE.Color().setRGB(0.10, 0.15, 0.28, THREE.LinearSRGBColorSpace);
/** The well's core on stages without the vortex: the gravity well disc at the arena centre. */
const FLAT_WELL_POSITION = new THREE.Vector3(0, 0, -16);
/** How far below the arena plane the stage lies on stages without the vortex. */
const FLAT_SURFACE_DEPTH = 18;
const VORTEX_WELL_STRENGTH = 1.0;
const FLAT_WELL_STRENGTH = 0.5;

export const fighterLighting = {
  /** World-space direction toward the key light. */
  keyDirection: new THREE.Vector3(2, 6, 7).normalize(),
  keyColor: new THREE.Color(0xffffff),
  rimColor: DEFAULT_RIM.clone(),
  /** World-space position of the well's core; the vortex stage moves it to its throat. */
  wellPosition: FLAT_WELL_POSITION.clone(),
  wellColor: new THREE.Color(0, 0, 0),
};

/**
 * The match camera, as fighters see it: its distance sets how far effects scale up so
 * gameplay tells keep a readable size when the camera pulls out, and Orbit fighters stand
 * up in its frame (aim.ts), pitched this far (radians) about the arena's x axis.
 */
export const fighterView = {
  distance: 60,
  pitch: THREE.MathUtils.degToRad(18),
};

/**
 * The stage beneath the fighters: how far below the arena plane its surface lies at a
 * radius, so a dunked fighter can be driven down into the well without passing through it,
 * and whether that surface is a wall a body can be seen to meet, for the wall skim
 * (wallSkim.ts). The vortex replaces this with its funnel.
 */
export const fighterWell = {
  surfaceDepth: (_radius: number): number => FLAT_SURFACE_DEPTH,
  wall: false,
};

export function applyStageFighterLighting(tokens: StageAtmosphereTokens): void {
  fighterLighting.keyColor.set(0xffffff).lerp(new THREE.Color(tokens.keyLightColor), 0.35);
  const key = new THREE.Vector3(tokens.keyLightPositionX, tokens.keyLightPositionY, tokens.keyLightPositionZ);
  if (key.lengthSq() < 1e-6 || key.z < 2) key.set(key.x, Math.max(4, key.y), Math.max(6, key.z));
  fighterLighting.keyDirection.copy(key.normalize());
  const accent = new THREE.Color(tokens.ringColor).lerp(new THREE.Color(tokens.backgroundEffectTint), 0.5);
  fighterLighting.rimColor.copy(DEFAULT_RIM).lerp(accent.multiplyScalar(0.45), 0.6);
  const vortex = tokens.backgroundEffectId === 'vortex_v1';
  fighterLighting.wellPosition.copy(FLAT_WELL_POSITION);
  fighterWell.surfaceDepth = () => FLAT_SURFACE_DEPTH;
  fighterWell.wall = false;
  fighterLighting.wellColor.set(tokens.gravityWellEmissive).lerp(new THREE.Color(0xffffff), 0.15)
    .multiplyScalar(vortex ? VORTEX_WELL_STRENGTH : FLAT_WELL_STRENGTH);
}
