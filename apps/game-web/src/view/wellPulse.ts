import * as THREE from 'three';
import { fighterLighting, fighterWell } from './fighter3d/lighting';

// The flash as a fighter is lost to the well (roundCeremony.ts): a burst of light from the
// throat that blooms over the screen, shockwaves climbing the funnel's walls, and a jolt of
// camera shake. It runs on seconds since the loss, so it replays the same every time.

const FLASH_SECONDS = 0.9;
/** The bloom whites out the screen for a moment, then fades. */
const BLOOM_SECONDS = 0.35;
const RING_SECONDS = 0.9;
const RING_STAGGER_SECONDS = [0, 0.14];
const RING_START_RADIUS = 12;
/** Stops short of the rim, where the funnel nears the camera and a ring would fill the view. */
const RING_END_RADIUS = 62;
const SHAKE_SECONDS = 0.45;
const ADDITIVE = { transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending } as const;

function radialTexture(stops: ReadonlyArray<readonly [number, string]>): THREE.Texture {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 128;
  const g = canvas.getContext('2d')!;
  const gradient = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (const [at, colour] of stops) gradient.addColorStop(at, colour);
  g.fillStyle = gradient;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(canvas);
}
/** A hot point fading out: the core of the flash. */
const CORE_STOPS = [[0, 'rgba(255,255,255,1)'], [0.2, 'rgba(255,236,250,0.75)'], [0.55, 'rgba(255,170,230,0.22)'], [1, 'rgba(255,150,220,0)']] as const;
/** Nearly flat to half way: the bloom that washes the whole screen. */
const BLOOM_STOPS = [[0, 'rgba(255,255,255,1)'], [0.45, 'rgba(255,226,246,0.9)'], [0.75, 'rgba(255,190,236,0.35)'], [1, 'rgba(255,170,230,0)']] as const;

export interface WellPulse {
  readonly group: THREE.Group;
  /**
   * Pose the pulse `seconds` after the loss (undefined hides it) for `camera`; returns the
   * camera shake to add, 0..1.
   */
  update(seconds: number | undefined, camera: THREE.PerspectiveCamera | THREE.OrthographicCamera): number;
}

export function createWellPulse(scene: THREE.Scene): WellPulse {
  const group = new THREE.Group();
  group.name = 'well-pulse';
  group.visible = false;
  const core = new THREE.Sprite(new THREE.SpriteMaterial({ map: radialTexture(CORE_STOPS), color: '#ffe4f7', ...ADDITIVE }));
  const bloom = new THREE.Sprite(new THREE.SpriteMaterial({ map: radialTexture(BLOOM_STOPS), color: '#ffd2f0', ...ADDITIVE }));
  const rings = RING_STAGGER_SECONDS.map(() => {
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.95, 1, 128),
      new THREE.MeshBasicMaterial({ color: '#ff9ad5', side: THREE.DoubleSide, ...ADDITIVE }),
    );
    ring.renderOrder = 30;
    return ring;
  });
  for (const object of [bloom, core, ...rings]) {
    object.frustumCulled = false;
    group.add(object);
  }
  core.renderOrder = 31;
  bloom.renderOrder = 32;
  scene.add(group);
  const toThroat = new THREE.Vector3();

  return {
    group,
    update(seconds, camera) {
      if (seconds === undefined || seconds < 0 || seconds > Math.max(FLASH_SECONDS, RING_SECONDS + RING_STAGGER_SECONDS.at(-1)!)) {
        group.visible = false;
        return 0;
      }
      group.visible = true;
      const throat = fighterLighting.wellPosition;
      // World size of the full screen height at the throat's depth.
      const distance = toThroat.copy(throat).sub(camera.position).length();
      const screen = camera instanceof THREE.OrthographicCamera
        ? (camera.top - camera.bottom) / camera.zoom
        : 2 * distance * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      const flash = Math.min(1, seconds / FLASH_SECONDS);
      core.position.copy(throat);
      core.scale.setScalar(screen * (0.12 + 0.5 * Math.sqrt(flash)));
      core.material.opacity = (1 - flash) ** 1.5;
      const bloomT = Math.min(1, seconds / BLOOM_SECONDS);
      bloom.position.copy(throat);
      bloom.scale.setScalar(screen * (2.6 + 1.2 * bloomT));
      bloom.material.opacity = 0.95 * (1 - bloomT) ** 2;
      rings.forEach((ring, index) => {
        const t = (seconds - RING_STAGGER_SECONDS[index]) / RING_SECONDS;
        ring.visible = t > 0 && t < 1;
        if (!ring.visible) return;
        // Out along the funnel's own surface: wide and high as it climbs from the throat.
        const radius = RING_START_RADIUS + (RING_END_RADIUS - RING_START_RADIUS) * (1 - (1 - t) ** 3);
        ring.position.set(throat.x, throat.y, -fighterWell.surfaceDepth(radius) + 0.5);
        ring.scale.set(radius, radius, 1);
        ring.material.opacity = (index === 0 ? 0.9 : 0.55) * (1 - t) ** 2;
      });
      return seconds < SHAKE_SECONDS ? 1 - seconds / SHAKE_SECONDS : 0;
    },
  };
}
