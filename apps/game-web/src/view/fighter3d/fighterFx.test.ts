import * as THREE from 'three';
import { afterEach, describe, expect, test, vi } from 'vitest';
import { FighterFx, Ribbon } from './fighterFx';
import { ABYSSAL_PALETTES, VANGUARD_PALETTES, VOID_SEER_PALETTES } from './palettes';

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

describe('the Void Step\'s effects', () => {
  const view = new THREE.Vector3(0, 0, 60);
  const forward = new THREE.Vector3(1, 0, 0);
  const up = new THREE.Vector3(0, 1, 0);

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  test('cloaked, the anchored glows hide while the smear runs from the vanish to the arrival', () => {
    const context = { createRadialGradient: () => ({ addColorStop: () => {} }), fillRect: () => {}, fillStyle: '' };
    vi.stubGlobal('document', { createElement: () => ({ width: 0, height: 0, getContext: () => context }) });
    const fx = new FighterFx(new THREE.Group(), { fps: 24, clips: {} }, VOID_SEER_PALETTES[0]);
    const flowing = () => fx.group.children.filter((child) => (
      child instanceof THREE.Mesh && 'uFlow' in ((child.material as THREE.ShaderMaterial).uniforms ?? {}) && child.visible
    )) as THREE.Mesh[];
    const shownSprites = () => fx.group.children.filter((child) => child instanceof THREE.Sprite && child.visible).length;
    fx.update(1 / 60, 'VS_idle', 1, forward, up, view);
    const before = shownSprites();
    expect(flowing()).toHaveLength(0);
    fx.setCloaked(true);
    fx.voidVanish(new THREE.Vector3(0, 0, 0), forward);
    fx.setVoidSmear(new THREE.Vector3(0, 0, 0), new THREE.Vector3(10, 0, 0));
    fx.update(1 / 60, 'VS_idle', 1, forward, up, view);
    const smear = flowing();
    expect(smear).toHaveLength(1);
    expect(new THREE.Vector3(1, 0, 0).applyMatrix4(smear[0].matrix).x).toBeCloseTo(10, 5);
    // The eyes, blade and thruster glows are gone; the vanish flash shows.
    expect(shownSprites()).toBeLessThan(before);
    expect(fx.glowIntensity).toBe(0);
    fx.setCloaked(false);
    fx.setVoidSmear(null, null);
    fx.update(1 / 60, 'VS_idle', 1, forward, up, view);
    expect(flowing()).toHaveLength(0);
    fx.dispose();
  });
});

describe('the wall skim\'s effects', () => {
  const view = new THREE.Vector3(0, 0, 60);
  const forward = new THREE.Vector3(1, 0, 0);
  const up = new THREE.Vector3(0, 1, 0);
  const lit = (fx: FighterFx) => fx.group.children.filter((child) => child instanceof THREE.Sprite && child.visible && (child.material as THREE.SpriteMaterial).opacity > 0.05).length;

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  test('a fresh strike on the wall glints and jolts the camera a touch; a rewind clears it', () => {
    const context = { createRadialGradient: () => ({ addColorStop: () => {} }), fillRect: () => {}, fillStyle: '' };
    vi.stubGlobal('document', { createElement: () => ({ width: 0, height: 0, getContext: () => context }) });
    const fx = new FighterFx(new THREE.Group(), { fps: 24, clips: {} }, VANGUARD_PALETTES[0]);
    fx.update(1 / 60, 'VG_idle', 1, forward, up, view);
    const before = lit(fx);
    const skim = {
      point: new THREE.Vector3(0, 60, -15), normal: new THREE.Vector3(0, -0.3, 0.95).normalize(),
      travel: new THREE.Vector3(0, -0.95, -0.3).normalize(), speed: 40, impact: 15, first: true,
    };
    fx.setWallSkim(skim);
    fx.update(1 / 60, 'VG_idle', 2, forward, up, view);
    expect(lit(fx)).toBe(before + 1);
    expect(fx.shake).toBeGreaterThan(0.2);
    expect(fx.shake).toBeLessThan(0.4);
    // The same skim carrying on streams sparks but doesn't strike again.
    fx.setWallSkim({ ...skim, first: false });
    fx.update(1 / 60, 'VG_idle', 3, forward, up, view);
    expect(lit(fx)).toBe(before + 1);
    fx.reset();
    fx.setWallSkim(null);
    fx.update(1 / 60, 'VG_idle', 4, forward, up, view);
    expect(lit(fx)).toBe(before);
    expect(fx.shake).toBe(0);
    fx.dispose();
  });
});
