import * as THREE from 'three';
import { expect, test } from 'vitest';
import { fighterLighting } from './lighting';
import { MatchLighting } from './matchLighting';
import { FighterMaterials } from './toonMaterials';
import { resolveFighterPalette } from './palettes';

test('the light stays over the backdrop core through a reverse angle and a wide cut', () => {
  const stage = new THREE.PerspectiveCamera(52, 16 / 9, 0.1, 500);
  const close = new THREE.PerspectiveCamera(31, 16 / 9, 0.1, 100);
  const wide = new THREE.OrthographicCamera(-12, 12, 7, -7, 0.1, 200);
  const lighting = new MatchLighting();
  const original = fighterLighting.wellPosition.clone();
  for (const side of [1, -1, 0]) {
    stage.position.set(-side * 18, -10, 34);
    stage.lookAt(-side * 18, 0, 0);
    stage.updateMatrixWorld();
    const lens = side ? close : wide;
    lens.position.set(-side * 5, 1, side ? 7 : 50);
    lens.lookAt(-side * 7, 2, 0);
    lighting.update(stage, lens);
    const expected = original.clone().project(stage);
    const actual = lighting.wellPosition.clone().project(lens);
    expect(actual.x).toBeCloseTo(expected.x, 6);
    expect(actual.y).toBeCloseTo(expected.y, 6);
    expect(lighting.wellPosition.z).toBeLessThan(0);
    expect(fighterLighting.wellPosition).toEqual(original);
  }
});

test('only the cutaway shades metal trim and uses the reprojected core', () => {
  const palette = resolveFighterPalette('vanguard', 0);
  const lighting = new MatchLighting();
  const live = new FighterMaterials(palette, []);
  const shot = new FighterMaterials(palette, [], lighting);
  const position = new THREE.Vector3();
  const colour = new THREE.Color();
  lighting.wellPosition.set(-4, 3, -7);
  for (const materials of [shot, live]) {
    const plate = materials.get('VG_armor') as THREE.ShaderMaterial;
    const trim = materials.get('VG_trim') as THREE.ShaderMaterial;
    const eye = materials.get('VG_eye') as THREE.ShaderMaterial;
    materials.updateLighting(0, colour, position, colour, 0);
    expect(plate.uniforms.uWellPosition.value).toEqual(materials === shot ? lighting.wellPosition : fighterLighting.wellPosition);
    expect(trim.fragmentShader === lighting.fragmentShader).toBe(materials === shot);
    expect(eye.fragmentShader).not.toBe(lighting.fragmentShader);
    materials.dispose();
  }
});
