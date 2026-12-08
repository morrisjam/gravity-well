import * as THREE from 'three';
import { describe, expect, test } from 'vitest';
import { Ribbon } from './fighterFx';

/** Number of ribbon points currently drawn (segments with any alpha). */
function drawnPoints(ribbon: Ribbon): number {
  const alpha = ribbon.mesh.geometry.getAttribute('alpha');
  let count = 0;
  for (let i = 0; i < alpha.count; i += 2) if (alpha.getX(i) > 0) count += 1;
  return count;
}

describe('effect ribbons', () => {
  const view = new THREE.Vector3(0, 0, 60);

  test('follow ordinary travel', () => {
    const ribbon = new Ribbon(8, 0.3, 1, [1, 0.8, 0.2]);
    for (let step = 0; step < 4; step += 1) ribbon.update(1 / 60, new THREE.Vector3(step * 0.8, 0, 0), true, view);
    expect(drawnPoints(ribbon)).toBe(4);
  });

  test('restart after an arena wrap instead of streaking across the arena', () => {
    const ribbon = new Ribbon(8, 0.3, 1, [1, 0.8, 0.2]);
    for (let step = 0; step < 4; step += 1) ribbon.update(1 / 60, new THREE.Vector3(70 + step * 0.8, 0, 0), true, view);
    ribbon.update(1 / 60, new THREE.Vector3(-74, 0, 0), true, view);
    expect(drawnPoints(ribbon)).toBe(1);
  });
});
