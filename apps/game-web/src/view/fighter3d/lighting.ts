import * as THREE from 'three';
import type { StageAtmosphereTokens } from '../stageAtmosphere';

// Lighting shared by every rigged fighter. Fighters use their own cel shader rather than
// the scene's lights, so the stage steers them through these values: the key light comes
// from the stage's key direction (kept in front so faces stay lit) and the rim takes the
// stage's accent colour.

const DEFAULT_RIM = new THREE.Color().setRGB(0.10, 0.15, 0.28, THREE.LinearSRGBColorSpace);

export const fighterLighting = {
  /** World-space direction toward the key light. */
  keyDirection: new THREE.Vector3(2, 6, 7).normalize(),
  keyColor: new THREE.Color(0xffffff),
  rimColor: DEFAULT_RIM.clone(),
};

/**
 * The match camera, as fighters see it: its distance sets how far effects scale up so
 * gameplay tells keep a readable size when the camera pulls out.
 */
export const fighterView = {
  distance: 60,
};

export function applyStageFighterLighting(tokens: StageAtmosphereTokens): void {
  fighterLighting.keyColor.set(0xffffff).lerp(new THREE.Color(tokens.keyLightColor), 0.35);
  const key = new THREE.Vector3(tokens.keyLightPositionX, tokens.keyLightPositionY, tokens.keyLightPositionZ);
  if (key.lengthSq() < 1e-6 || key.z < 2) key.set(key.x, Math.max(4, key.y), Math.max(6, key.z));
  fighterLighting.keyDirection.copy(key.normalize());
  const accent = new THREE.Color(tokens.ringColor).lerp(new THREE.Color(tokens.backgroundEffectTint), 0.5);
  fighterLighting.rimColor.copy(DEFAULT_RIM).lerp(accent.multiplyScalar(0.45), 0.6);
}
