import * as THREE from 'three';
import { afterEach, describe, expect, test, vi } from 'vitest';
import { FighterFx, Ribbon } from './fighterFx';
import { ABYSSAL_PALETTES } from './palettes';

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

describe('the Abyssal Reel\'s line', () => {
  const view = new THREE.Vector3(0, 0, 60);
  const tetherOf = (fx: FighterFx) => fx.group.children.find((child) => (
    child instanceof THREE.Mesh && 'uFlow' in ((child.material as THREE.ShaderMaterial).uniforms ?? {})
  )) as THREE.Mesh;

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  test('runs from the club to its end while set, and is gone once cleared', () => {
    // The glow sprites paint a canvas; a bare one does here.
    const context = { createRadialGradient: () => ({ addColorStop: () => {} }), fillRect: () => {}, fillStyle: '' };
    vi.stubGlobal('document', { createElement: () => ({ width: 0, height: 0, getContext: () => context }) });
    const fx = new FighterFx(new THREE.Group(), { fps: 24, clips: {} }, ABYSSAL_PALETTES[0], 1, { guard: 'hex', ash: false, ink: true });
    const tether = tetherOf(fx);
    expect(tether.visible).toBe(false);
    fx.setReelLine(new THREE.Vector3(12, 0, 0), 1, true);
    fx.update(1 / 60, 'AB_reel', 14, new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 1, 0), view);
    expect(tether.visible).toBe(true);
    expect((tether.material as THREE.ShaderMaterial).uniforms.uFlow.value).toBe(-1);
    // The quad spans the line: from the club (here at the origin) out to the end.
    expect(new THREE.Vector3(1, 0, 0).applyMatrix4(tether.matrix).x).toBeCloseTo(12, 5);
    fx.setReelLine(null);
    fx.update(1 / 60, 'AB_idle', 1, new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 1, 0), view);
    expect(tether.visible).toBe(false);
    fx.dispose();
  });
});
