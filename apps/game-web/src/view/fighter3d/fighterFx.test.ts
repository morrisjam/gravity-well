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

  test('softens a turn while both ends remain anchored and history stays intact', () => {
    const ribbon = new Ribbon(8, 0.3, 1, [1, 0.8, 0.2]);
    const path = [new THREE.Vector3(), new THREE.Vector3(1, 0, 0), new THREE.Vector3(1, 1, 0)];
    for (const point of path) ribbon.update(1 / 60, point, true, view);
    const positions = ribbon.mesh.geometry.getAttribute('position');
    const mid = (i: number) => new THREE.Vector3().fromBufferAttribute(positions, i * 2)
      .lerp(new THREE.Vector3().fromBufferAttribute(positions, i * 2 + 1), 0.5);
    expect(mid(0).distanceTo(path[2])).toBeLessThan(1e-6);
    expect(mid(2).distanceTo(path[0])).toBeLessThan(1e-6);
    const corner = mid(1);
    expect(corner.x).toBeLessThan(1);
    expect(corner.y).toBeGreaterThan(0);
    ribbon.update(0, path[2], false, view);
    expect(mid(1).distanceTo(corner)).toBeLessThan(1e-6);
  });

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

describe('Bastion guard diamond', () => {
  afterEach(() => vi.unstubAllGlobals());

  function guardFx() {
    const context = { createRadialGradient: () => ({ addColorStop: () => {} }), fillRect: () => {}, fillStyle: '' };
    vi.stubGlobal('document', { createElement: () => ({ width: 0, height: 0, getContext: () => context }) });
    const fx = new FighterFx(new THREE.Group(), {
      fps: 24, clips: { VG_bastion: [{ type: 'wall', start: 4, end: 32 }] },
    }, VANGUARD_PALETTES[0]);
    const field = (id: number) => fx.group.children.find((mesh) =>
      mesh instanceof THREE.Mesh && (mesh.material as THREE.ShaderMaterial).uniforms?.uShape?.value === id
    ) as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>;
    const advance = (frame: number) => fx.update(1 / 60, 'VG_bastion', frame, new THREE.Vector3(1, 0, 0),
      new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, -12, 60));
    return { fx, wall: field(1), disc: field(0), advance };
  }

  test('the diamond draws over the armour while the normal parry keeps its depth test', () => {
    const { fx, wall, disc } = guardFx();
    expect(wall.material.depthTest).toBe(false);
    expect(wall.material.depthWrite).toBe(false);
    expect(wall.material.blending).toBe(THREE.NormalBlending);
    expect(disc.material.depthTest).toBe(true);
    expect(disc.material.blending).toBe(THREE.AdditiveBlending);
    fx.dispose();
  });

  test('tracks the live guard even if hit stop holds an earlier animation frame', () => {
    const { fx, wall, advance } = guardFx();
    fx.bastionActive = false;
    advance(6);
    expect(wall.visible).toBe(false);
    fx.bastionActive = true;
    advance(6);
    expect(wall.visible).toBe(true);
    expect(wall.material.uniforms.uOpacity.value).toBe(1);
    fx.bastionActive = false;
    advance(18);
    expect(wall.visible).toBe(false);
    fx.dispose();
  });

  test('the model viewer can still play the authored cue without a simulation', () => {
    const { fx, wall, advance } = guardFx();
    advance(1);
    expect(wall.visible).toBe(false);
    advance(18);
    expect(wall.visible).toBe(true);
    advance(40);
    expect(wall.visible).toBe(false);
    fx.dispose();
  });
});

describe('Carillon accents', () => {
  afterEach(() => vi.unstubAllGlobals());

  test.each([
    ['wake', 'fx_eye', 1],
    ['peal', 'fx_ring', 1],
    ['toll', 'fx_ring', 2],
    ['shard', 'fx_shard_launch', 0],
  ] as const)('%s fires once at the animated anchor when frames are skipped', (type, name, waves) => {
    const context = { createRadialGradient: () => ({ addColorStop: () => {} }), fillRect: () => {}, fillStyle: '' };
    vi.stubGlobal('document', { createElement: () => ({ width: 0, height: 0, getContext: () => context }) });
    const model = new THREE.Group();
    const anchor = new THREE.Object3D();
    anchor.name = name;
    anchor.position.set(6, 3, 2);
    model.add(anchor);
    const fx = new FighterFx(model, { fps: 24, clips: { sample: [{ type, frame: 4 }] } }, VANGUARD_PALETTES[0]);
    const advance = (frame: number) => fx.update(1 / 60, 'sample', frame, new THREE.Vector3(1, 0, 0),
      new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 60));
    const visible = () => fx.group.children.filter(o => o.visible && o.position.equals(anchor.position));
    advance(2);
    expect(visible()).toHaveLength(0);
    advance(6);
    advance(6);
    expect(visible().filter(o => o instanceof THREE.Mesh)).toHaveLength(waves);
    expect(visible().filter(o => o instanceof THREE.Sprite)).toHaveLength(type === 'wake' || type === 'shard' ? 1 : 0);
    fx.dispose();
  });
});
