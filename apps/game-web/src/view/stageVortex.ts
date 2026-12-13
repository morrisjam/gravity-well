import * as THREE from 'three';
import type { RenderSnapshot } from '../sim/types';
import { ARENA_RADIUS, ARENA_WRAP_RADIUS } from '../sim/constants';
import { fighterLighting, fighterWell } from './fighter3d/lighting';
import { usesRiggedFighter } from './fighter3d/preferences';
import type { SceneContext, StageVortexRuntime } from './scene';
import type { StageAtmosphereTokens } from './stageAtmosphere';

// The vortex well stage: a deep gravity-well funnel under the arena, its clouds spiralling
// in towards a white-hot throat, swirl filaments and inflow streaks, lightning flickering at
// different depths down the cone, and a soft membrane at the arena edge that fighters are
// pushed through when they wrap. Loaded lazily by scene.ts when a vortex preset applies.
// Everything animates from game time, so replays and rewinds look the same.

/** Funnel profile: a rubber-sheet well, z = -depth * (R0 / r - R0 / R_MAX), flat below the throat. */
const R0 = ARENA_RADIUS;
const R_MAX = 330;
const R_THROAT = 12;
const FUNNEL_RINGS = 120;
const FUNNEL_SEGMENTS = 192;
/** Spiral arms in the cloud noise (keeps the polar noise seamless) and the log-spiral twist. */
const ARMS = 8;
const TWIST = 2.2;
/** Noise period along the inflow axis, in cells; the flow offset wraps at it seamlessly. */
const FLOW_PERIOD = 32;
const INFLOW_POINTS = 900;
const SPARK_CAPACITY = 192;
const RIPPLE_SLOTS = 4;
const RIPPLE_SECONDS = 0.6;
/** Sprites shrink into the membrane and grow back out after a wrap. */
const SQUASH_MIN = 0.42;
const EMERGE_SECONDS = 0.22;
const LEAVE_SECONDS = 0.12;
const LIGHTNING_CHANNELS: ReadonlyArray<{ period: number; offset: number }> = [
  { period: 1.9, offset: 0.0 },
  { period: 2.7, offset: 0.9 },
  { period: 3.6, offset: 2.1 },
];
const BOLT_POINTS = 18;
const BRANCH_POINTS = 7;

function funnelZ(r: number, depth: number): number {
  return -depth * (R0 / Math.max(r, R_THROAT) - R0 / R_MAX);
}

/** Deterministic hash in [0, 1) from integers, so lightning is a pure function of game time. */
function hash(a: number, b: number): number {
  const x = Math.sin(a * 127.1 + b * 311.7) * 43758.5453;
  return x - Math.floor(x);
}

const NOISE = /* glsl */ `
  float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
  }
  // Value noise that repeats every period cells on both axes.
  float pnoise(vec2 p, vec2 period) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    vec2 i0 = mod(i, period);
    vec2 i1 = mod(i + 1.0, period);
    float a = hash21(i0);
    float b = hash21(vec2(i1.x, i0.y));
    float c = hash21(vec2(i0.x, i1.y));
    float d = hash21(i1);
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
  }
  float fbm(vec2 p, vec2 period) {
    float sum = 0.0;
    float amp = 0.5;
    for (int i = 0; i < 5; i++) {
      sum += amp * pnoise(p, period);
      p = p * 2.0 + vec2(0.0, 17.0);
      period *= 2.0;
      amp *= 0.5;
    }
    return sum;
  }
`;

function funnelGeometry(): THREE.BufferGeometry {
  const positions: number[] = [];
  const indices: number[] = [];
  // Log-spaced rings put detail where the throat narrows; a few flat rings close the hole.
  const radii: number[] = [];
  for (let i = 0; i < FUNNEL_RINGS; i += 1) radii.push(R_MAX * (R_THROAT / R_MAX) ** (i / (FUNNEL_RINGS - 1)));
  radii.push(R_THROAT * 0.6, R_THROAT * 0.25, 0.01);
  for (const r of radii) {
    for (let j = 0; j <= FUNNEL_SEGMENTS; j += 1) {
      const angle = (j / FUNNEL_SEGMENTS) * Math.PI * 2;
      positions.push(Math.cos(angle) * r, Math.sin(angle) * r, 0);
    }
  }
  const row = FUNNEL_SEGMENTS + 1;
  for (let i = 0; i < radii.length - 1; i += 1) {
    for (let j = 0; j < FUNNEL_SEGMENTS; j += 1) {
      const a = i * row + j;
      indices.push(a, a + 1, a + row, a + 1, a + row + 1, a + row);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);
  return geometry;
}

/** Shared by the funnel, inflow streaks and lightning, so all sit on the same surface. */
const PROFILE = /* glsl */ `
  uniform float uDepth;
  float funnelZ(float r) {
    return -uDepth * (${R0.toFixed(1)} / max(r, ${R_THROAT.toFixed(2)}) - ${(R0 / R_MAX).toFixed(5)});
  }
`;

function funnelMaterial(): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: {
      uDepth: { value: 16 },
      uSpin: { value: 0 },
      uFlow: { value: 0 },
      uOpacity: { value: 1 },
      uCore: { value: 1 },
      uSpace: { value: new THREE.Color() },
      uDeep: { value: new THREE.Color() },
      uMid: { value: new THREE.Color() },
      uHigh: { value: new THREE.Color() },
      uCoreColor: { value: new THREE.Color() },
      uEdge: { value: new THREE.Color() },
      uFlash: { value: new THREE.Vector4() },
    },
    vertexShader: /* glsl */ `
      ${PROFILE}
      varying vec3 vPos;
      void main() {
        vec3 p = position;
        p.z = funnelZ(length(p.xy));
        vPos = p;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      precision highp float;
      uniform float uSpin;
      uniform float uFlow;
      uniform float uOpacity;
      uniform float uCore;
      uniform vec3 uSpace;
      uniform vec3 uDeep;
      uniform vec3 uMid;
      uniform vec3 uHigh;
      uniform vec3 uCoreColor;
      uniform vec3 uEdge;
      uniform vec4 uFlash;
      varying vec3 vPos;
      ${NOISE}
      void main() {
        float r = length(vPos.xy);
        float lr = log(max(r, 0.01));
        // 0 at the far rim of the disc, 1 at the throat.
        float d = clamp((${Math.log(R_MAX).toFixed(4)} - lr) / ${(Math.log(R_MAX) - Math.log(R_THROAT)).toFixed(4)}, 0.0, 1.0);
        float theta = atan(vPos.y, vPos.x);
        // Log-spiral coordinates: features turn with the spin and stream inward with the flow.
        float x = (theta + ${TWIST.toFixed(2)} * lr - uSpin) * ${(ARMS / (Math.PI * 2)).toFixed(5)};
        float y = lr * 6.0 + uFlow;
        vec2 p = vec2(x, y);
        vec2 period = vec2(${ARMS.toFixed(1)}, ${FLOW_PERIOD.toFixed(1)});
        float warp = fbm(p * 0.5 + vec2(0.0, 7.0), period * 0.5) - 0.5;
        vec2 q = p + vec2(warp * 1.7, warp * 0.9);
        float cloud = fbm(q, period);
        float fine = fbm(q * 2.0 + vec2(0.0, 3.0), period * 2.0);
        float density = smoothstep(0.3, 0.78, cloud);
        // Dark lanes between the cloud bands give the swirl its depth.
        float gap = 1.0 - smoothstep(0.1, 0.48, cloud);
        float crest = smoothstep(0.55, 0.88, fine) * density;
        // Swirl filaments: thin bright lines along the spiral, broken up by the fine noise.
        float lines = pow(1.0 - abs(sin(3.14159 * (x * 3.0 + warp * 2.2))), 26.0) * smoothstep(0.45, 0.75, fine);
        float outer = smoothstep(0.0, 0.35, d);
        // The core lights the walls more and more as they fall towards it.
        float coreLight = pow(d, 2.2);
        vec3 colour = mix(uDeep, uMid, density) * (0.24 + 1.0 * coreLight) * (1.0 - 0.8 * gap);
        colour += uHigh * (crest * (0.08 + 0.7 * coreLight) + lines * (0.14 + 0.45 * d));
        float hot = smoothstep(0.84, 1.0, d);
        colour += uCoreColor * (pow(d, 5.0) * 0.75 + hot * 0.65) * uCore * (0.6 + 0.4 * cloud);
        // White only at the very bottom of the throat, so the core reads as a glow, not a disc.
        float centre = 1.0 - smoothstep(0.0, ${(R_THROAT * 0.95).toFixed(2)}, r);
        colour = mix(colour, vec3(1.0), centre * centre * uCore * 0.9);
        // Lightning lights the clouds around the bolt.
        vec3 toFlash = vPos - uFlash.xyz;
        colour += uEdge * uFlash.w * exp(-dot(toFlash, toFlash) / 1600.0) * (0.3 + 0.7 * density);
        // Preserve the hot centre but lower the glare across the fighting plane.
        float shoulder = 1.0 - smoothstep(0.0, 0.8, centre);
        colour *= 1.0 - 0.24 * shoulder * smoothstep(0.20, 0.9, d);
        colour = mix(uSpace, colour * uOpacity, outer);
        gl_FragColor = vec4(colour, 1.0);
        #include <colorspace_fragment>
      }`,
  });
}

/** Soft membrane at the arena edge, in place of a hard rim; wrap ripples run through it. */
function membraneMaterial(): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 },
      uOpacity: { value: 1 },
      uEdge: { value: new THREE.Color() },
      uHigh: { value: new THREE.Color() },
      uRipples: { value: Array.from({ length: RIPPLE_SLOTS }, () => new THREE.Vector4(0, RIPPLE_SECONDS, 0, 0)) },
    },
    vertexShader: /* glsl */ `
      varying vec3 vPos;
      void main() {
        vPos = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uOpacity;
      uniform vec3 uEdge;
      uniform vec3 uHigh;
      uniform vec4 uRipples[${RIPPLE_SLOTS}];
      varying vec3 vPos;
      void main() {
        float r = length(vPos.xy);
        float theta = atan(vPos.y, vPos.x);
        float lip = ${((ARENA_RADIUS + ARENA_WRAP_RADIUS) / 2).toFixed(1)};
        float band = smoothstep(56.0, 71.0, r) * (1.0 - smoothstep(76.0, 98.0, r));
        float crest = exp(-pow((r - lip) / 2.6, 2.0));
        float shimmer = 0.5 + 0.5 * sin(theta * 26.0 - uTime * 1.7 + sin(theta * 7.0 + uTime * 0.6) * 2.2);
        float glow = band * 0.06 + crest * (0.24 + 0.26 * shimmer);
        float ripple = 0.0;
        for (int i = 0; i < ${RIPPLE_SLOTS}; i++) {
          vec4 rp = uRipples[i];
          float age = rp.y;
          if (age >= ${RIPPLE_SECONDS.toFixed(2)} || rp.z <= 0.0) continue;
          float da = atan(sin(theta - rp.x), cos(theta - rp.x)) * lip;
          vec2 offset = vec2(da, (r - lip) * 1.5);
          float dist = length(offset);
          float reach = 3.0 + age * 46.0;
          float fade = pow(1.0 - age / ${RIPPLE_SECONDS.toFixed(2)}, 2.0);
          float wave = exp(-pow((dist - reach) / 2.4, 2.0));
          float bulge = exp(-pow(dist / (5.0 + age * 18.0), 2.0));
          ripple += rp.z * fade * (wave * 1.1 + bulge * 0.35);
        }
        vec3 colour = mix(uEdge, uHigh, clamp(crest * 0.25 + ripple * 0.6, 0.0, 1.0));
        gl_FragColor = vec4(colour * (glow + ripple) * uOpacity, 1.0);
      }`,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
}

function membraneGeometry(): THREE.BufferGeometry {
  const inner = 54;
  const outer = 100;
  const positions: number[] = [];
  const indices: number[] = [];
  const rings = 24;
  const segments = 256;
  for (let i = 0; i <= rings; i += 1) {
    const r = inner + (outer - inner) * (i / rings);
    for (let j = 0; j <= segments; j += 1) {
      const angle = (j / segments) * Math.PI * 2;
      positions.push(Math.cos(angle) * r, Math.sin(angle) * r, 0);
    }
  }
  const row = segments + 1;
  for (let i = 0; i < rings; i += 1) {
    for (let j = 0; j < segments; j += 1) {
      const a = i * row + j;
      indices.push(a, a + row, a + 1, a + 1, a + row, a + row + 1);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);
  return geometry;
}

/** Points sized in world units against whichever camera draws them. */
function pointScaleHook(points: THREE.Points, material: THREE.ShaderMaterial): void {
  const buffer = new THREE.Vector2();
  points.onBeforeRender = (renderer: THREE.WebGLRenderer, _scene: THREE.Scene, camera: THREE.Camera) => {
    renderer.getDrawingBufferSize(buffer);
    material.uniforms.uScale.value = buffer.y * camera.projectionMatrix.elements[5] * 0.5;
  };
}

/** Inflow streaks: motes spiralling down the cone, placed entirely on the GPU from game time. */
function inflowPoints(): THREE.Points {
  const seeds = new Float32Array(INFLOW_POINTS * 4);
  for (let i = 0; i < INFLOW_POINTS; i += 1) {
    seeds.set([hash(i, 1) * Math.PI * 2, hash(i, 2), 0.6 + hash(i, 3) * 0.8, 0.5 + hash(i, 4)], i * 4);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(INFLOW_POINTS * 3), 3));
  geometry.setAttribute('aSeed', new THREE.BufferAttribute(seeds, 4));
  const material = new THREE.ShaderMaterial({
    uniforms: { uDepth: { value: 16 }, uTime: { value: 0 }, uScale: { value: 400 }, uColor: { value: new THREE.Color() }, uOpacity: { value: 1 } },
    vertexShader: /* glsl */ `
      ${PROFILE}
      attribute vec4 aSeed;
      uniform float uTime;
      uniform float uScale;
      varying float vAlpha;
      void main() {
        // Progress inward along a log spiral, from the outer disc to just above the throat.
        float s = fract(aSeed.y + uTime * 0.045 * aSeed.z);
        float lr = mix(${Math.log(R_MAX * 0.75).toFixed(4)}, ${Math.log(R_THROAT * 1.6).toFixed(4)}, s * s);
        float r = exp(lr);
        float theta = aSeed.x - ${TWIST.toFixed(2)} * lr + uTime * 0.1;
        vec3 p = vec3(cos(theta) * r, sin(theta) * r, funnelZ(r) + 0.4);
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        vAlpha = smoothstep(0.0, 0.15, s) * (1.0 - smoothstep(0.82, 1.0, s));
        gl_Position = projectionMatrix * mv;
        gl_PointSize = aSeed.w * (0.22 + r * 0.006) * uScale / max(0.001, gl_Position.w);
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      uniform float uOpacity;
      varying float vAlpha;
      void main() {
        float d = length(gl_PointCoord - 0.5) * 2.0;
        float a = smoothstep(1.0, 0.0, d);
        gl_FragColor = vec4(uColor * vAlpha * a * a * uOpacity, 1.0);
        #include <colorspace_fragment>
      }`,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const points = new THREE.Points(geometry, material);
  points.frustumCulled = false;
  pointScaleHook(points, material);
  return points;
}

/** Wrap sparks: each spark's path is a function of its birth time, so rewinds stay clean. */
function sparkPoints(): THREE.Points {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(SPARK_CAPACITY * 3), 3));
  geometry.setAttribute('aVelocity', new THREE.BufferAttribute(new Float32Array(SPARK_CAPACITY * 3), 3));
  // birth time, life, size (life 0 = unused)
  geometry.setAttribute('aLife', new THREE.BufferAttribute(new Float32Array(SPARK_CAPACITY * 3), 3));
  const material = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uScale: { value: 400 }, uColor: { value: new THREE.Color() }, uHot: { value: new THREE.Color() } },
    vertexShader: /* glsl */ `
      attribute vec3 aVelocity;
      attribute vec3 aLife;
      uniform float uTime;
      uniform float uScale;
      varying float vT;
      void main() {
        float age = uTime - aLife.x;
        float t = aLife.y > 0.0 ? age / aLife.y : 2.0;
        vT = t;
        vec3 p = position + aVelocity * age * (1.0 - 0.45 * clamp(t, 0.0, 1.0));
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        float alive = step(0.0, age) * step(t, 1.0);
        gl_Position = projectionMatrix * mv;
        gl_PointSize = alive * aLife.z * (1.0 - 0.6 * t) * uScale / max(0.001, gl_Position.w);
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      uniform vec3 uHot;
      varying float vT;
      void main() {
        float d = length(gl_PointCoord - 0.5) * 2.0;
        float a = smoothstep(1.0, 0.0, d) * (1.0 - clamp(vT, 0.0, 1.0));
        gl_FragColor = vec4(mix(uHot, uColor, clamp(vT * 1.5, 0.0, 1.0)) * a * a, 1.0);
        #include <colorspace_fragment>
      }`,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const points = new THREE.Points(geometry, material);
  points.frustumCulled = false;
  points.renderOrder = 11;
  pointScaleHook(points, material);
  return points;
}

/** A lightning bolt drawn as a ribbon lying on the funnel wall; rebuilt for each strike. */
function boltMesh(): THREE.Mesh {
  const vertices = (BOLT_POINTS + BRANCH_POINTS) * 2;
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(vertices * 3), 3));
  geometry.setAttribute('aEdge', new THREE.BufferAttribute(new Float32Array(vertices * 2), 2));
  const indices: number[] = [];
  const strip = (start: number, count: number) => {
    for (let i = 0; i < count - 1; i += 1) {
      const a = (start + i) * 2;
      indices.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
  };
  strip(0, BOLT_POINTS);
  strip(BOLT_POINTS, BRANCH_POINTS);
  geometry.setIndex(indices);
  const material = new THREE.ShaderMaterial({
    uniforms: { uIntensity: { value: 0 }, uColor: { value: new THREE.Color() } },
    vertexShader: /* glsl */ `
      attribute vec2 aEdge;
      varying vec2 vEdge;
      void main() {
        vEdge = aEdge;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      uniform float uIntensity;
      uniform vec3 uColor;
      varying vec2 vEdge;
      void main() {
        // x: across the ribbon (0..1), y: along it (fades at the tip).
        float across = 1.0 - abs(vEdge.x * 2.0 - 1.0);
        float core = pow(across, 10.0);
        float glow = across * across;
        vec3 colour = mix(uColor, vec3(1.0), core);
        gl_FragColor = vec4(colour * (glow * 0.55 + core * 1.4) * uIntensity * (1.0 - vEdge.y * 0.6), 1.0);
        #include <colorspace_fragment>
      }`,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.frustumCulled = false;
  mesh.renderOrder = 1;
  mesh.visible = false;
  return mesh;
}

interface BoltState {
  mesh: THREE.Mesh;
  key: number;
  mid: THREE.Vector3;
}

interface WrapMemory {
  x: number;
  y: number;
  time: number;
  /** Outward speed, held across frames where the snapshot hasn't advanced. */
  radialSpeed: number;
  /** Game time this seat last came out through the membrane, or -Infinity. */
  emergedAt: number;
}

class StageVortex implements StageVortexRuntime {
  readonly group = new THREE.Group();
  private readonly funnel: THREE.Mesh;
  private readonly membrane: THREE.Mesh;
  private readonly inflow: THREE.Points;
  private readonly sparks: THREE.Points;
  private readonly bolts: BoltState[];
  private depth = 16;
  private speed = 1;
  private readonly ripples: Array<{ angle: number; born: number; strength: number }> = [];
  private sparkCursor = 0;
  private lastTime: number | null = null;
  private readonly memory = new Map<string, WrapMemory>();

  constructor(scene: THREE.Scene) {
    this.group.name = 'stage-vortex';
    this.funnel = new THREE.Mesh(funnelGeometry(), funnelMaterial());
    this.funnel.frustumCulled = false;
    this.funnel.renderOrder = -20;
    this.membrane = new THREE.Mesh(membraneGeometry(), membraneMaterial());
    this.membrane.position.z = -0.6;
    this.membrane.frustumCulled = false;
    this.membrane.renderOrder = 2;
    this.inflow = inflowPoints();
    this.sparks = sparkPoints();
    this.bolts = LIGHTNING_CHANNELS.map(() => ({ mesh: boltMesh(), key: -1, mid: new THREE.Vector3() }));
    this.group.add(this.funnel, this.membrane, this.inflow, this.sparks, ...this.bolts.map((bolt) => bolt.mesh));
    scene.add(this.group);
  }

  applyTokens(tokens: StageAtmosphereTokens): void {
    this.depth = 16 * THREE.MathUtils.clamp(tokens.backgroundEffectScale, 0.5, 2);
    this.speed = Math.max(0, tokens.backgroundEffectSpeed);
    const funnel = (this.funnel.material as THREE.ShaderMaterial).uniforms;
    funnel.uDepth.value = this.depth;
    // Fighters are backlit from the white-hot throat, and dunked down into the funnel,
    // skimming its wall near the rim.
    fighterLighting.wellPosition.set(0, 0, funnelZ(R_THROAT, this.depth));
    const depth = this.depth;
    fighterWell.surfaceDepth = (radius) => -funnelZ(radius, depth);
    fighterWell.wall = true;
    funnel.uOpacity.value = THREE.MathUtils.clamp(tokens.backgroundEffectOpacity, 0, 2);
    funnel.uCore.value = THREE.MathUtils.clamp(tokens.backgroundEffectCoreOpacity, 0, 2);
    funnel.uSpace.value.set(tokens.sceneBackgroundColor);
    funnel.uDeep.value.set(tokens.gravityWellColor);
    funnel.uMid.value.set(tokens.backgroundEffectSecondaryTint);
    funnel.uHigh.value.set(tokens.backgroundEffectTint);
    funnel.uCoreColor.value.set(tokens.gravityWellEmissive);
    funnel.uEdge.value.set(tokens.ringColor);
    const membrane = (this.membrane.material as THREE.ShaderMaterial).uniforms;
    membrane.uEdge.value.set(tokens.ringColor);
    membrane.uHigh.value.set(tokens.backgroundEffectTint);
    membrane.uOpacity.value = 1;
    const inflow = (this.inflow.material as THREE.ShaderMaterial).uniforms;
    inflow.uDepth.value = this.depth;
    inflow.uColor.value.set(tokens.backgroundEffectTint);
    inflow.uOpacity.value = THREE.MathUtils.clamp(tokens.backgroundEffectOpacity * 0.55, 0, 1);
    const sparks = (this.sparks.material as THREE.ShaderMaterial).uniforms;
    sparks.uColor.value.set(tokens.ringColor);
    sparks.uHot.value.set('#ffffff');
    for (const bolt of this.bolts) {
      ((bolt.mesh.material as THREE.ShaderMaterial).uniforms.uColor.value as THREE.Color).set(tokens.ringColor);
      bolt.key = -1;
    }
  }

  setVisible(visible: boolean): void {
    this.group.visible = visible;
  }

  update(context: SceneContext, gameTime: number, snapshot: RenderSnapshot | null): void {
    if (!this.group.visible) return;
    const rewound = this.lastTime !== null && (gameTime < this.lastTime || gameTime - this.lastTime > 0.5);
    if (rewound) this.clearTransients();
    this.lastTime = gameTime;
    const t = gameTime * this.speed;
    const funnel = (this.funnel.material as THREE.ShaderMaterial).uniforms;
    // Wrapped phases keep the shader precise however long the match runs.
    funnel.uSpin.value = (t * 0.06) % (Math.PI * 2);
    funnel.uFlow.value = (t * 0.55) % FLOW_PERIOD;
    (this.inflow.material as THREE.ShaderMaterial).uniforms.uTime.value = t % 1000;
    (this.membrane.material as THREE.ShaderMaterial).uniforms.uTime.value = gameTime % 1000;
    (this.sparks.material as THREE.ShaderMaterial).uniforms.uTime.value = gameTime;
    this.updateLightning(gameTime, funnel.uFlash.value as THREE.Vector4);
    if (snapshot) this.updateWraps(context, snapshot);
    this.updateRipples(gameTime);
  }

  /** Strikes come from a hash of each channel's time slot, so they replay identically. */
  private updateLightning(gameTime: number, flash: THREE.Vector4): void {
    flash.set(0, 0, 0, 0);
    LIGHTNING_CHANNELS.forEach(({ period, offset }, channel) => {
      const bolt = this.bolts[channel];
      const local = gameTime + offset;
      const slot = Math.floor(local / period);
      const h = hash(slot, channel + 1);
      const start = hash(slot, channel + 11) * (period - 0.45);
      const duration = 0.16 + hash(slot, channel + 21) * 0.16;
      const within = local - slot * period - start;
      const active = h < 0.5 && within >= 0 && within <= duration;
      if (!active) {
        bolt.mesh.visible = false;
        return;
      }
      const key = slot * 8 + channel;
      if (bolt.key !== key) this.buildBolt(bolt, slot, channel);
      // Two or three flickers across the strike, brightest at the first.
      const flicker = Math.sin(within * 70 + h * 20) > -0.2 ? 1 : 0.15;
      const envelope = (1 - within / duration) ** 0.6;
      const intensity = flicker * envelope * 1.6;
      (bolt.mesh.material as THREE.ShaderMaterial).uniforms.uIntensity.value = intensity;
      bolt.mesh.visible = intensity > 0.05;
      if (intensity * 0.55 > flash.w) flash.set(bolt.mid.x, bolt.mid.y, bolt.mid.z, intensity * 0.55);
    });
  }

  private buildBolt(bolt: BoltState, slot: number, channel: number): void {
    bolt.key = slot * 8 + channel;
    const random = (n: number) => hash(slot * 31 + n, channel + 41);
    const startAngle = random(1) * Math.PI * 2;
    // Somewhere between the outer disc and deep in the throat, running down the wall.
    const near = Math.log(R0 * 1.45);
    const far = Math.log(R_THROAT * 2.6);
    const d0 = 0.12 + random(2) * 0.55;
    const span = 0.16 + random(3) * 0.24;
    const sweep = (random(4) - 0.5) * 1.2;
    const width = 0.9 + random(5) * 0.7;
    const positions = (bolt.mesh.geometry.getAttribute('position') as THREE.BufferAttribute);
    const edges = (bolt.mesh.geometry.getAttribute('aEdge') as THREE.BufferAttribute);
    const spine: THREE.Vector2[] = [];
    for (let i = 0; i < BOLT_POINTS; i += 1) {
      const u = i / (BOLT_POINTS - 1);
      const r = Math.exp(near + (far - near) * Math.min(1, d0 + span * u));
      const angle = startAngle + sweep * u;
      spine.push(new THREE.Vector2(Math.cos(angle) * r, Math.sin(angle) * r));
    }
    // Jagged but continuous: a mean-reverting walk across the spine, pinned at the start.
    const path: THREE.Vector3[] = [];
    let offset = 0;
    spine.forEach((point, i) => {
      const next = spine[Math.min(i + 1, BOLT_POINTS - 1)];
      const previous = spine[Math.max(i - 1, 0)];
      const step = previous.distanceTo(next) / 2;
      if (i > 0) offset = offset * 0.5 + (random(100 + i) - 0.5) * step * 1.8;
      const nx = -(next.y - previous.y);
      const ny = next.x - previous.x;
      const length = Math.max(1e-6, Math.hypot(nx, ny));
      const x = point.x + (nx / length) * offset;
      const y = point.y + (ny / length) * offset;
      path.push(new THREE.Vector3(x, y, funnelZ(Math.hypot(x, y), this.depth) + 0.8));
    });
    this.writeRibbon(path, 0, positions, edges, width);
    // One fork off the middle, angling away.
    const fork = Math.floor(BOLT_POINTS * (0.3 + random(6) * 0.3));
    const branch: THREE.Vector3[] = [path[fork].clone()];
    const turn = (random(7) < 0.5 ? -1 : 1) * (0.5 + random(8) * 0.4);
    let branchOffset = 0;
    for (let i = 1; i < BRANCH_POINTS; i += 1) {
      const a = path[Math.min(BOLT_POINTS - 1, fork + i - 1)];
      const b = path[Math.min(BOLT_POINTS - 1, fork + i)];
      const step = Math.max(0.5, Math.hypot(b.x - a.x, b.y - a.y));
      const previous = branch[i - 1];
      // Peel away from the main bolt at an angle, with its own jitter.
      const dx = (b.x - a.x) / step;
      const dy = (b.y - a.y) / step;
      branchOffset = branchOffset * 0.5 + (random(300 + i) - 0.5) * step * 1.6;
      const x = previous.x + (dx - dy * turn) * step * 0.9 - dy * branchOffset * 0.5;
      const y = previous.y + (dy + dx * turn) * step * 0.9 + dx * branchOffset * 0.5;
      branch.push(new THREE.Vector3(x, y, funnelZ(Math.hypot(x, y), this.depth) + 0.8));
    }
    this.writeRibbon(branch, BOLT_POINTS, positions, edges, width * 0.55);
    positions.needsUpdate = true;
    edges.needsUpdate = true;
    bolt.mid.copy(path[Math.floor(BOLT_POINTS / 2)]);
  }

  /** Ribbon vertices lying in the funnel wall, so the bolt faces the camera looking down into it. */
  private writeRibbon(path: THREE.Vector3[], start: number, positions: THREE.BufferAttribute, edges: THREE.BufferAttribute, width: number): void {
    const tangent = new THREE.Vector3();
    const normal = new THREE.Vector3();
    const side = new THREE.Vector3();
    path.forEach((point, i) => {
      tangent.subVectors(path[Math.min(i + 1, path.length - 1)], path[Math.max(i - 1, 0)]).normalize();
      const r = Math.max(0.01, Math.hypot(point.x, point.y));
      const slope = this.depth * R0 / (r * r);
      normal.set(-slope * point.x / r, -slope * point.y / r, 1).normalize();
      side.crossVectors(tangent, normal).normalize().multiplyScalar(width * (0.4 + 0.6 * (1 - i / path.length)) * (0.4 + r / 90));
      const v = (start + i) * 2;
      positions.setXYZ(v, point.x - side.x, point.y - side.y, point.z - side.z);
      positions.setXYZ(v + 1, point.x + side.x, point.y + side.y, point.z + side.z);
      edges.setXY(v, 0, i / (path.length - 1));
      edges.setXY(v + 1, 1, i / (path.length - 1));
    });
  }

  /**
   * A fighter crossing the edge sends sparks outward at the exit and draws
   * them inward on the far side. Both ends ripple for either renderer.
   */
  private updateWraps(context: SceneContext, snapshot: RenderSnapshot): void {
    for (const id of ['P1', 'P2'] as const) {
      const pos = snapshot.players[id].pos;
      const radius = Math.hypot(pos.x, pos.y);
      let memory = this.memory.get(id);
      if (memory) {
        const before = Math.hypot(memory.x, memory.y);
        const across = (memory.x * pos.x + memory.y * pos.y) / Math.max(1e-6, before * radius);
        const jump = Math.hypot(pos.x - memory.x, pos.y - memory.y);
        const dt = snapshot.gameTime - memory.time;
        if (before > ARENA_RADIUS - 2 && radius > ARENA_RADIUS - 8 && jump > ARENA_RADIUS && across < -0.5) {
          this.wrap(Math.atan2(memory.y, memory.x), Math.atan2(pos.y, pos.x), snapshot.gameTime);
          memory.emergedAt = snapshot.gameTime;
          memory.radialSpeed = 0;
        } else if (dt > 0) {
          memory.radialSpeed = (radius - before) / dt;
        }
        memory.x = pos.x;
        memory.y = pos.y;
        memory.time = snapshot.gameTime;
      } else {
        memory = { x: pos.x, y: pos.y, time: snapshot.gameTime, radialSpeed: 0, emergedAt: -Infinity };
        this.memory.set(id, memory);
      }
      // A rig already compensates for the camera at its own depth. Scaling
      // its parent here would shrink it a second time around the crossing.
      if (usesRiggedFighter(snapshot.players[id].characterId)) continue;
      // Leaving: shrink into the membrane, starting just before contact so it reads at launch speed.
      const through = THREE.MathUtils.clamp((radius - ARENA_RADIUS) / (ARENA_WRAP_RADIUS - ARENA_RADIUS), 0, 1);
      let leaving = 1 - (1 - SQUASH_MIN) * through * through;
      if (memory.radialSpeed > 0 && radius > ARENA_RADIUS - 14) {
        const untilWrap = (ARENA_WRAP_RADIUS - radius) / memory.radialSpeed;
        leaving = Math.min(leaving, SQUASH_MIN + (1 - SQUASH_MIN) * THREE.MathUtils.smoothstep(untilWrap, 0, LEAVE_SECONDS));
      }
      const sinceEmerged = snapshot.gameTime - memory.emergedAt;
      const emerging = sinceEmerged < EMERGE_SECONDS
        ? SQUASH_MIN + (1 - SQUASH_MIN) * THREE.MathUtils.smoothstep(sinceEmerged, 0, EMERGE_SECONDS)
        : 1;
      context.playerMeshes[id].scale.multiplyScalar(Math.min(leaving, emerging));
    }
  }

  private wrap(exitAngle: number, entryAngle: number, gameTime: number): void {
    this.addRipple(exitAngle, gameTime, 1);
    this.addRipple(entryAngle, gameTime, 1.15);
    const lip = (ARENA_RADIUS + ARENA_WRAP_RADIUS) / 2;
    this.burst(exitAngle, lip, 1, gameTime);
    this.burst(entryAngle, ARENA_RADIUS - 2, -1, gameTime);
  }

  private addRipple(angle: number, born: number, strength: number): void {
    this.ripples.push({ angle, born, strength });
    if (this.ripples.length > RIPPLE_SLOTS) this.ripples.shift();
  }

  /** Sparks through the membrane: thrown outward where a fighter leaves, gathered in where it enters. */
  private burst(angle: number, radius: number, outward: number, gameTime: number): void {
    const positions = this.sparks.geometry.getAttribute('position') as THREE.BufferAttribute;
    const velocities = this.sparks.geometry.getAttribute('aVelocity') as THREE.BufferAttribute;
    const lives = this.sparks.geometry.getAttribute('aLife') as THREE.BufferAttribute;
    const radial = new THREE.Vector2(Math.cos(angle), Math.sin(angle));
    const tangent = new THREE.Vector2(-radial.y, radial.x);
    for (let i = 0; i < 40; i += 1) {
      const seed = Math.floor(gameTime * 1000) + i * 7 + (outward > 0 ? 0 : 3);
      const along = (hash(seed, 1) - 0.5) * 6;
      const spread = (hash(seed, 3) - 0.5) * 1.6;
      const life = 0.28 + hash(seed, 6) * 0.3;
      const reach = 6 + hash(seed, 2) * 16;
      const dirX = radial.x + tangent.x * spread;
      const dirY = radial.y + tangent.y * spread;
      const lift = (hash(seed, 5) - 0.5) * 0.5;
      const index = this.sparkCursor;
      this.sparkCursor = (this.sparkCursor + 1) % SPARK_CAPACITY;
      const baseX = radial.x * radius + tangent.x * along;
      const baseY = radial.y * radius + tangent.y * along;
      // The shader eases each spark to 55% of its straight-line travel by the end of its life.
      const speed = reach / (life * 0.55);
      if (outward > 0) {
        // Leaving: torn off outward through the membrane.
        positions.setXYZ(index, baseX, baseY, 0);
        velocities.setXYZ(index, dirX * speed, dirY * speed, lift * speed);
      } else {
        // Arriving: gathered in from beyond the membrane onto the entry point.
        positions.setXYZ(index, baseX + dirX * reach, baseY + dirY * reach, lift * reach);
        velocities.setXYZ(index, -dirX * speed, -dirY * speed, -lift * speed);
      }
      lives.setXYZ(index, gameTime, life, 0.5 + hash(seed, 7) * 0.7);
    }
    positions.needsUpdate = true;
    velocities.needsUpdate = true;
    lives.needsUpdate = true;
  }

  private updateRipples(gameTime: number): void {
    const slots = (this.membrane.material as THREE.ShaderMaterial).uniforms.uRipples.value as THREE.Vector4[];
    while (this.ripples.length && gameTime - this.ripples[0].born > RIPPLE_SECONDS) this.ripples.shift();
    slots.forEach((slot, i) => {
      const ripple = this.ripples[i];
      if (ripple) slot.set(ripple.angle, Math.max(0, gameTime - ripple.born), ripple.strength, 0);
      else slot.set(0, RIPPLE_SECONDS, 0, 0);
    });
  }

  private clearTransients(): void {
    this.ripples.length = 0;
    this.memory.clear();
    const lives = this.sparks.geometry.getAttribute('aLife') as THREE.BufferAttribute;
    (lives.array as Float32Array).fill(0);
    lives.needsUpdate = true;
    for (const bolt of this.bolts) bolt.key = -1;
  }

  dispose(): void {
    this.group.removeFromParent();
    this.group.traverse((node) => {
      const mesh = node as THREE.Mesh;
      mesh.geometry?.dispose();
      (mesh.material as THREE.Material | undefined)?.dispose();
    });
  }
}

export function createStageVortex(scene: THREE.Scene): StageVortexRuntime {
  return new StageVortex(scene);
}
