import * as THREE from 'three';
import type { FighterOutcome } from './outcomes';
import type { FighterPalette } from './palettes';
import type { WallSkimFrame } from './wallSkim';

// Real-time effects for rigged fighters. Effects attach to fx_* anchor nodes exported
// with the rig and fire from the per-clip cue timeline written by
// art/source/blender/vanguard_model_v2.py, so they stay in step with the animation.
// Everything here is presentation only; it never feeds back into the simulation.

export interface FxCue {
  type: string;
  frame?: number;
  start?: number;
  end?: number;
}

export interface FxTimeline {
  fps: number;
  clips: Record<string, FxCue[]>;
}

/** Raw sRGB values for the additive shaders, which write colour unconverted. */
type Rgb = readonly [number, number, number];

interface FxColours {
  main: Rgb;
  hot: Rgb;
  ember: Rgb;
}

function hexRgb(hex: string): Rgb {
  const value = Number.parseInt(hex.slice(1), 16);
  return [((value >> 16) & 255) / 255, ((value >> 8) & 255) / 255, (value & 255) / 255];
}

function mixRgb(a: Rgb, b: Rgb, t: number): Rgb {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}

/** Effect colours follow the palette: its effect colour, a white-hot core and the halo ember. */
export function fxColoursFromPalette(palette: FighterPalette): FxColours {
  const main = hexRgb(palette.effect ?? palette.trim);
  return { main, hot: mixRgb(main, [1, 0.97, 0.85], 0.6), ember: hexRgb(palette.halo) };
}

const ADDITIVE = {
  transparent: true,
  depthWrite: false,
  blending: THREE.AdditiveBlending,
};

const drawingBuffer = new THREE.Vector2();

/**
 * Soft particles simulated on the CPU; dead particles shrink to nothing. Additive for
 * sparks and embers; 'normal' blending draws dark ash and smoke.
 */
export class ParticleField {
  readonly points: THREE.Points;
  private readonly position: Float32Array;
  private readonly tint: Float32Array;
  private readonly size: Float32Array;
  private readonly velocity: Float32Array;
  private readonly life: Float32Array;
  private readonly maxLife: Float32Array;
  private readonly baseSize: Float32Array;
  private readonly colourA: Float32Array;
  private readonly colourB: Float32Array;
  private readonly drag: Float32Array;
  private readonly gravity: Float32Array;
  private cursor = 0;
  /** Scales emitted sizes, speeds and gravity together, so effects grow with the model. */
  scale = 1;

  constructor(private readonly capacity = 900, blend: 'add' | 'normal' = 'add') {
    this.position = new Float32Array(capacity * 3);
    this.tint = new Float32Array(capacity * 4);
    this.size = new Float32Array(capacity);
    this.velocity = new Float32Array(capacity * 3);
    this.life = new Float32Array(capacity);
    this.maxLife = new Float32Array(capacity).fill(1);
    this.baseSize = new Float32Array(capacity);
    this.colourA = new Float32Array(capacity * 3);
    this.colourB = new Float32Array(capacity * 3);
    this.drag = new Float32Array(capacity);
    this.gravity = new Float32Array(capacity);
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(this.position, 3).setUsage(THREE.DynamicDrawUsage));
    geometry.setAttribute('tint', new THREE.BufferAttribute(this.tint, 4).setUsage(THREE.DynamicDrawUsage));
    geometry.setAttribute('size', new THREE.BufferAttribute(this.size, 1).setUsage(THREE.DynamicDrawUsage));
    const normal = blend === 'normal';
    const material = new THREE.ShaderMaterial({
      ...ADDITIVE,
      blending: normal ? THREE.NormalBlending : THREE.AdditiveBlending,
      uniforms: { uScale: { value: 400 }, uNormal: { value: normal ? 1 : 0 } },
      vertexShader: `
        attribute float size;
        attribute vec4 tint;
        uniform float uScale;
        varying vec4 vTint;
        void main() {
          vTint = tint;
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          gl_Position = projectionMatrix * mv;
          gl_PointSize = size * uScale / max(0.001, gl_Position.w);
        }`,
      fragmentShader: `
        uniform float uNormal;
        varying vec4 vTint;
        void main() {
          float d = length(gl_PointCoord - 0.5) * 2.0;
          float a = smoothstep(1.0, 0.0, d);
          float strength = vTint.a * a * a;
          // Additive: premultiplied colour. Normal: plain colour with the fade as alpha.
          gl_FragColor = vec4(vTint.rgb * mix(strength, 1.0, uNormal), mix(1.0, strength, uNormal));
        }`,
    });
    this.points = new THREE.Points(geometry, material);
    this.points.frustumCulled = false;
    this.points.renderOrder = normal ? 9 : 10;
    // World-sized sparks: scale point size by the viewport and lens of whichever camera draws them.
    this.points.onBeforeRender = (renderer: THREE.WebGLRenderer, _scene: THREE.Scene, camera: THREE.Camera) => {
      renderer.getDrawingBufferSize(drawingBuffer);
      material.uniforms.uScale.value = drawingBuffer.y * camera.projectionMatrix.elements[5] * 0.5;
    };
  }

  emit(at: THREE.Vector3, velocity: THREE.Vector3, life: number, size: number, from: Rgb, to: Rgb = from, drag = 2, gravity = 0): void {
    const i = this.cursor;
    this.cursor = (this.cursor + 1) % this.capacity;
    this.position.set([at.x, at.y, at.z], i * 3);
    this.velocity.set([velocity.x * this.scale, velocity.y * this.scale, velocity.z * this.scale], i * 3);
    this.life[i] = life;
    this.maxLife[i] = life;
    this.baseSize[i] = size * this.scale;
    this.colourA.set(from, i * 3);
    this.colourB.set(to, i * 3);
    this.drag[i] = drag;
    this.gravity[i] = gravity * this.scale;
  }

  clear(): void {
    this.life.fill(0);
  }

  update(dt: number): void {
    for (let i = 0; i < this.capacity; i += 1) {
      if (this.life[i] <= 0) {
        this.size[i] = 0;
        this.tint[i * 4 + 3] = 0;
        continue;
      }
      this.life[i] -= dt;
      const damping = Math.exp(-this.drag[i] * dt);
      for (let c = 0; c < 3; c += 1) {
        this.velocity[i * 3 + c] *= damping;
        this.position[i * 3 + c] += this.velocity[i * 3 + c] * dt;
      }
      this.velocity[i * 3 + 1] -= this.gravity[i] * dt;
      const t = Math.max(0, this.life[i] / this.maxLife[i]);
      for (let c = 0; c < 3; c += 1) {
        this.tint[i * 4 + c] = this.colourB[i * 3 + c] + (this.colourA[i * 3 + c] - this.colourB[i * 3 + c]) * t;
      }
      this.tint[i * 4 + 3] = Math.pow(t, 1.2);
      this.size[i] = this.baseSize[i] * (0.4 + 0.6 * t);
    }
    const geometry = this.points.geometry;
    geometry.attributes.position.needsUpdate = true;
    geometry.attributes.tint.needsUpdate = true;
    geometry.attributes.size.needsUpdate = true;
  }

  dispose(): void {
    this.points.geometry.dispose();
    (this.points.material as THREE.Material).dispose();
  }
}

/** World units a trail anchor may move between updates before it counts as a teleport. */
const RIBBON_MAX_STEP = 12;

/** View-facing additive ribbon that trails a moving point and fades with age. */
export class Ribbon {
  readonly mesh: THREE.Mesh;
  /** Multiplies the width, for fighters drawn larger when the camera is far out. */
  scale = 1;
  private readonly points: { at: THREE.Vector3; age: number }[] = [];
  private readonly position: Float32Array;
  private readonly alpha: Float32Array;

  constructor(private readonly segments: number, private readonly width: number, private readonly maxAge: number, colour: Rgb) {
    this.position = new Float32Array(segments * 2 * 3);
    this.alpha = new Float32Array(segments * 2);
    const edge = new Float32Array(segments * 2);
    const index: number[] = [];
    for (let i = 0; i < segments; i += 1) {
      edge[i * 2] = 0;
      edge[i * 2 + 1] = 1;
      if (i < segments - 1) {
        const a = i * 2;
        index.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
      }
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(this.position, 3).setUsage(THREE.DynamicDrawUsage));
    geometry.setAttribute('alpha', new THREE.BufferAttribute(this.alpha, 1).setUsage(THREE.DynamicDrawUsage));
    geometry.setAttribute('edge', new THREE.BufferAttribute(edge, 1));
    geometry.setIndex(index);
    const material = new THREE.ShaderMaterial({
      ...ADDITIVE,
      side: THREE.DoubleSide,
      uniforms: { uColor: { value: new THREE.Vector3(...colour) } },
      vertexShader: `
        attribute float alpha;
        attribute float edge;
        varying float vAlpha;
        varying float vEdge;
        void main() {
          vAlpha = alpha;
          vEdge = edge;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: `
        uniform vec3 uColor;
        varying float vAlpha;
        varying float vEdge;
        void main() {
          float across = 1.0 - pow(abs(vEdge * 2.0 - 1.0), 2.0);
          vec3 core = mix(uColor, vec3(1.0, 0.96, 0.8), across * across * 0.6);
          gl_FragColor = vec4(core * vAlpha * across, 1.0);
        }`,
    });
    this.mesh = new THREE.Mesh(geometry, material);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 10;
  }

  setColour(colour: Rgb): void {
    ((this.mesh.material as THREE.ShaderMaterial).uniforms.uColor.value as THREE.Vector3).set(...colour);
  }

  clear(): void {
    this.points.length = 0;
  }

  /**
   * Advance ages, add the anchor's position while emitting, then rebuild the strip facing
   * `viewPosition`. `drift` carries old points backward to stand in for the fighter's own
   * travel when the fighter is held in place.
   */
  update(dt: number, at: THREE.Vector3, emitting: boolean, viewPosition: THREE.Vector3, strength = 1, drift?: THREE.Vector3): void {
    for (const point of this.points) {
      point.age += dt;
      if (drift) point.at.addScaledVector(drift, dt);
    }
    while (this.points.length && this.points[this.points.length - 1].age > this.maxAge) this.points.pop();
    // A jump this long is a teleport (an arena boundary wrap), not travel: start afresh
    // rather than drawing a streak across the arena.
    if (this.points.length && this.points[0].at.distanceToSquared(at) > RIBBON_MAX_STEP ** 2) this.points.length = 0;
    if (emitting) this.points.unshift({ at: at.clone(), age: 0 });
    if (this.points.length > this.segments) this.points.length = this.segments;
    const toView = new THREE.Vector3();
    const tangent = new THREE.Vector3();
    const side = new THREE.Vector3();
    const center = new THREE.Vector3();
    for (let i = 0; i < this.segments; i += 1) {
      const point = this.points[Math.min(i, this.points.length - 1)];
      if (!point || i >= this.points.length) {
        this.alpha[i * 2] = 0;
        this.alpha[i * 2 + 1] = 0;
        const anchor = point?.at ?? at;
        this.position.set([anchor.x, anchor.y, anchor.z, anchor.x, anchor.y, anchor.z], i * 6);
        continue;
      }
      const next = this.points[Math.min(i + 1, this.points.length - 1)].at;
      const previous = this.points[Math.max(i - 1, 0)].at;
      tangent.subVectors(previous, next);
      if (tangent.lengthSq() < 1e-8) tangent.set(1, 0, 0);
      // Round abrupt bends without moving the live attachment, the tail or
      // the history used for wrap detection. Limit drift on uneven samples.
      center.copy(point.at);
      if (i > 0 && i + 1 < this.points.length) {
        center.addVectors(previous, next).multiplyScalar(0.5).sub(point.at)
          .multiplyScalar(0.5).clampLength(0, this.width * this.scale).add(point.at);
      }
      toView.subVectors(viewPosition, center);
      side.crossVectors(tangent, toView).normalize();
      const fade = 1 - point.age / this.maxAge;
      const taper = 1 - i / this.segments;
      const halfWidth = this.width * this.scale * 0.5 * fade * (0.35 + 0.65 * taper);
      this.position.set([
        center.x - side.x * halfWidth, center.y - side.y * halfWidth, center.z - side.z * halfWidth,
        center.x + side.x * halfWidth, center.y + side.y * halfWidth, center.z + side.z * halfWidth,
      ], i * 6);
      const alpha = Math.max(0, fade * taper * strength);
      this.alpha[i * 2] = alpha;
      this.alpha[i * 2 + 1] = alpha;
    }
    const geometry = this.mesh.geometry;
    geometry.attributes.position.needsUpdate = true;
    geometry.attributes.alpha.needsUpdate = true;
  }
}

/**
 * A thruster flame: a view-facing quad from a nozzle along a direction, hot and wide at
 * the nozzle and tapering to a flickering tail. Additive.
 */
class Jet {
  readonly mesh: THREE.Mesh;
  private readonly basis = { x: new THREE.Vector3(), y: new THREE.Vector3(), z: new THREE.Vector3() };

  constructor(colour: Rgb) {
    const geometry = new THREE.PlaneGeometry(1, 1);
    geometry.translate(0.5, 0, 0);
    const material = new THREE.ShaderMaterial({
      ...ADDITIVE,
      side: THREE.DoubleSide,
      uniforms: { uColor: { value: new THREE.Vector3(...colour) }, uOpacity: { value: 0 }, uHeat: { value: 0 }, uTime: { value: 0 } },
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: `
        uniform vec3 uColor;
        uniform float uOpacity;
        uniform float uHeat;
        uniform float uTime;
        varying vec2 vUv;
        void main() {
          float along = vUv.x;
          float across = abs(vUv.y * 2.0 - 1.0);
          // Shock diamonds ripple down the flame; the edge wavers.
          float ripple = 0.5 + 0.5 * sin(along * 26.0 - uTime * 48.0);
          float width = mix(0.95, 0.12, pow(along, 0.8)) * (0.9 + 0.1 * ripple);
          float body = 1.0 - smoothstep(width * 0.45, width, across);
          float core = 1.0 - smoothstep(0.0, width * (0.3 + 0.25 * uHeat), across);
          float fade = pow(1.0 - along, 1.4) * smoothstep(0.0, 0.06, along);
          vec3 colour = mix(uColor, vec3(1.0, 0.97, 0.9), core * (0.55 + 0.45 * uHeat));
          gl_FragColor = vec4(colour * body * fade * (0.75 + 0.25 * ripple) * uOpacity * 1.6, 1.0);
        }`,
    });
    this.mesh = new THREE.Mesh(geometry, material);
    this.mesh.frustumCulled = false;
    this.mesh.matrixAutoUpdate = false;
    this.mesh.renderOrder = 10;
    this.mesh.visible = false;
  }

  setColour(colour: Rgb): void {
    ((this.mesh.material as THREE.ShaderMaterial).uniforms.uColor.value as THREE.Vector3).set(...colour);
  }

  /** Lay the flame from `at` along `direction`, turned to face `viewPosition`. */
  place(at: THREE.Vector3, direction: THREE.Vector3, length: number, width: number, opacity: number, heat: number, time: number, viewPosition: THREE.Vector3): void {
    this.mesh.visible = opacity > 0.01 && length > 0.01;
    if (!this.mesh.visible) return;
    const { x, y, z } = this.basis;
    x.copy(direction).normalize();
    y.subVectors(viewPosition, at).cross(x).normalize();
    z.crossVectors(x, y);
    this.mesh.matrix.makeBasis(x.multiplyScalar(length), y.multiplyScalar(width), z).setPosition(at);
    this.mesh.matrixWorldNeedsUpdate = true;
    const uniforms = (this.mesh.material as THREE.ShaderMaterial).uniforms;
    uniforms.uOpacity.value = Math.min(1, opacity);
    uniforms.uHeat.value = heat;
    uniforms.uTime.value = time;
  }
}

/**
 * The Abyssal Reel's line: a view-facing band from the club out to its end, an even width
 * with a white-hot core, pulses running along it (back toward the fighter while it hauls a
 * catch in) and soft ends. Additive.
 */
class Tether {
  readonly mesh: THREE.Mesh;
  private readonly basis = { x: new THREE.Vector3(), y: new THREE.Vector3(), z: new THREE.Vector3() };

  constructor(colour: Rgb) {
    const geometry = new THREE.PlaneGeometry(1, 1);
    geometry.translate(0.5, 0, 0);
    // Drawn over the bodies: the club sits well in front of the arena plane in the
    // three-quarter view, so the line dives behind the fighters to reach its catch.
    const material = new THREE.ShaderMaterial({
      ...ADDITIVE,
      depthTest: false,
      side: THREE.DoubleSide,
      uniforms: { uColor: { value: new THREE.Vector3(...colour) }, uOpacity: { value: 0 }, uFlow: { value: 1 }, uTime: { value: 0 }, uLength: { value: 1 } },
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: `
        uniform vec3 uColor;
        uniform float uOpacity;
        uniform float uFlow;
        uniform float uTime;
        uniform float uLength;
        varying vec2 vUv;
        void main() {
          float across = abs(vUv.y * 2.0 - 1.0);
          float core = 1.0 - smoothstep(0.0, 0.3, across);
          float body = 1.0 - smoothstep(0.3, 1.0, across);
          // Pulses a fixed world spacing apart, so a long line carries more of them.
          float pulse = 0.75 + 0.25 * sin(vUv.x * uLength * 2.2 - uTime * 38.0 * uFlow);
          float ends = smoothstep(0.0, 0.04, vUv.x) * (1.0 - smoothstep(0.9, 1.0, vUv.x) * 0.6);
          vec3 colour = mix(uColor, vec3(1.0, 0.98, 0.92), core * 0.7);
          gl_FragColor = vec4(colour * (body * 0.55 + core) * pulse * ends * uOpacity * 1.5, 1.0);
        }`,
    });
    this.mesh = new THREE.Mesh(geometry, material);
    this.mesh.frustumCulled = false;
    this.mesh.matrixAutoUpdate = false;
    this.mesh.renderOrder = 10;
    this.mesh.visible = false;
  }

  setColour(colour: Rgb): void {
    ((this.mesh.material as THREE.ShaderMaterial).uniforms.uColor.value as THREE.Vector3).set(...colour);
  }

  /** Lay the line from `from` to `to`, turned to face `viewPosition`; `flow` -1 runs it back. */
  place(from: THREE.Vector3, to: THREE.Vector3, width: number, opacity: number, flow: number, time: number, viewPosition: THREE.Vector3): void {
    const { x, y, z } = this.basis;
    x.subVectors(to, from);
    const length = x.length();
    this.mesh.visible = opacity > 0.01 && length > 0.05;
    if (!this.mesh.visible) return;
    x.divideScalar(length);
    y.subVectors(viewPosition, from).cross(x).normalize();
    z.crossVectors(x, y);
    this.mesh.matrix.makeBasis(x.multiplyScalar(length), y.multiplyScalar(width), z).setPosition(from);
    this.mesh.matrixWorldNeedsUpdate = true;
    const uniforms = (this.mesh.material as THREE.ShaderMaterial).uniforms;
    uniforms.uOpacity.value = Math.min(1, opacity);
    uniforms.uFlow.value = flow;
    uniforms.uTime.value = time;
    uniforms.uLength.value = length;
  }
}

/** Unscaled height of the diamond wall geometry; scaled to the fighter's height. */
const WALL_HEIGHT = 1.7;

/**
 * Energy field: a hex-cell disc for Vanguard's guard shield, a tall hex diamond for the
 * Bastion wall, or a ragged ember ring for the Hollow's guard.
 */
function energyField(shape: 'disc' | 'diamond' | 'ring', colour: Rgb): THREE.Mesh {
  const geometry = shape === 'disc' ? new THREE.CircleGeometry(1, 64) : new THREE.PlaneGeometry(1.1, WALL_HEIGHT, 1, 1);
  const material = new THREE.ShaderMaterial({
    ...ADDITIVE,
    // A held guard is a gameplay cue. Keep all four edges over the wing.
    depthTest: shape !== 'diamond',
    blending: shape === 'diamond' ? THREE.NormalBlending : THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    uniforms: {
      uColor: { value: new THREE.Vector3(...colour) },
      uOpacity: { value: 0 },
      uFlare: { value: 0 },
      uTime: { value: 0 },
      uShape: { value: shape === 'disc' ? 0 : shape === 'diamond' ? 1 : 2 },
    },
    vertexShader: `
      uniform float uShape;
      varying vec2 vUv;
      void main() {
        vUv = uv;
        if (uShape == 1.0) {
          // Face the camera, keeping the fighter's roll. A tilted plane can
          // otherwise turn the diamond into a sliver during a vertical guard.
          vec4 centre = modelViewMatrix[3];
          vec3 axis = modelViewMatrix[1].xyz;
          vec2 up = length(axis.xy) > 0.0001 ? normalize(axis.xy) : vec2(0.0, 1.0);
          vec2 right = vec2(up.y, -up.x);
          centre.xy += length(axis) * (up * position.y + right * position.x * 0.88);
          gl_Position = projectionMatrix * centre;
          return;
        }
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      uniform vec3 uColor;
      uniform float uOpacity;
      uniform float uFlare;
      uniform float uTime;
      uniform float uShape;
      varying vec2 vUv;
      float hexDistance(vec2 p) {
        p = abs(p);
        return max(dot(p, normalize(vec2(1.0, 1.73))), p.x);
      }
      vec2 hexCell(vec2 uv) {
        vec2 r = vec2(1.0, 1.73);
        vec2 h = r * 0.5;
        vec2 a = mod(uv, r) - h;
        vec2 b = mod(uv - h, r) - h;
        return dot(a, a) < dot(b, b) ? a : b;
      }
      void main() {
        vec2 p = vUv * 2.0 - 1.0;
        if (uShape > 1.5) {
          // Ragged ember ring: a burning band with torn, flickering gaps and a faint core.
          float rr = length(p);
          float angle = atan(p.y, p.x);
          float band = smoothstep(0.58, 0.76, rr) * (1.0 - smoothstep(0.84, 0.99, rr));
          float torn = smoothstep(-0.15, 0.55, sin(angle * 7.0 + uTime * 4.0) * sin(angle * 3.0 - uTime * 2.6 + rr * 6.0));
          float glow = (band * (0.35 + 0.65 * torn) + 0.06 * (1.0 - rr) + uFlare * band) * uOpacity * (1.0 - smoothstep(0.98, 1.0, rr));
          vec3 hot = mix(uColor, vec3(1.0, 0.92, 0.8), clamp(band * torn * 0.45 + uFlare * 0.6, 0.0, 1.0));
          gl_FragColor = vec4(hot * glow, 1.0);
          return;
        }
        // Disc: radial distance. Diamond: Manhattan distance, so the edge is a rhombus.
        float r = mix(length(p), abs(p.x) + abs(p.y), uShape);
        float cells = smoothstep(0.40, 0.49, hexDistance(hexCell(vUv * vec2(7.0, 7.0 * (1.0 + 0.55 * uShape)))));
        float rim = smoothstep(0.78, 0.98, r);
        float wave = 0.5 + 0.5 * sin(uTime * 7.0 - r * 10.0);
        if (uShape > 0.5) {
          // A narrow bright line and a dark outer stroke survive both bright cores
          // and deep backgrounds. Leave the plates visible through the honeycomb.
          float px = max(length(vec2(dFdx(r), dFdy(r))), 0.001);
          float width = clamp(1.72 * px, 0.058, 0.115);
          float d = abs(r - (1.0 - 1.82 * width));
          float line = 1.0 - smoothstep(0.5 * width, 1.25 * width, d);
          float ink = 1.0 - smoothstep(1.08 * width, 1.95 * width, d);
          float glow = 1.0 - smoothstep(1.2 * width, 4.0 * width, d);
          float fill = (0.080 + cells * (0.18 + 0.11 * wave) + 0.12 * uFlare + 0.22 * glow) * (1.0 - smoothstep(0.94, 1.0, r));
          vec3 light = mix(uColor, vec3(1.0, 1.0, 0.96), 0.94 - 0.54 * smoothstep(0.0, width, d));
          vec3 colour = mix(mix(uColor, vec3(0.065, 0.045, 0.11), ink), light, line);
          gl_FragColor = vec4(colour, max(fill, max(ink * 0.76, line)) * uOpacity);
          return;
        }
        float a = 0.05 + cells * (0.16 + 0.18 * wave) + rim * 0.85 + uFlare * (0.5 + 0.5 * (1.0 - r));
        a *= uOpacity * (1.0 - smoothstep(0.98, 1.0, r));
        vec3 colour = mix(uColor, vec3(1.0, 0.95, 0.75), clamp(rim * 0.5 + uFlare * 0.7, 0.0, 1.0));
        gl_FragColor = vec4(colour * a, 1.0);
      }`,
  });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.visible = false;
  mesh.frustumCulled = false;
  mesh.renderOrder = shape === 'diamond' ? 30 : 10;
  return mesh;
}

let glowTexture: THREE.Texture | null = null;
function radialGlow(): THREE.Texture {
  if (glowTexture) return glowTexture;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const g = canvas.getContext('2d')!;
  const gradient = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  gradient.addColorStop(0, 'rgba(255,255,255,1)');
  gradient.addColorStop(0.25, 'rgba(255,255,255,0.55)');
  gradient.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gradient;
  g.fillRect(0, 0, 64, 64);
  glowTexture = new THREE.CanvasTexture(canvas);
  return glowTexture;
}

function glowSprite(opacity: number): THREE.Sprite {
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: radialGlow(), opacity, ...ADDITIVE }));
  sprite.frustumCulled = false;
  sprite.renderOrder = 10;
  return sprite;
}

/**
 * Soft shockwave: a bright leading edge that thins as it spreads, with a faint wake
 * inside, so impacts read as energy rather than drawn circles.
 */
function shockwaveMesh(): THREE.Mesh {
  const material = new THREE.ShaderMaterial({
    ...ADDITIVE,
    side: THREE.DoubleSide,
    uniforms: { uColor: { value: new THREE.Vector3(1, 1, 1) }, uOpacity: { value: 0 }, uWidth: { value: 0.1 } },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv * 2.0 - 1.0;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      uniform vec3 uColor;
      uniform float uOpacity;
      uniform float uWidth;
      varying vec2 vUv;
      void main() {
        float r = length(vUv);
        float edge = exp(-pow((r - 0.9) / uWidth, 2.0));
        float wake = smoothstep(0.3, 0.9, r) * (1.0 - step(0.9, r)) * 0.12;
        float alpha = (edge + wake) * uOpacity * (1.0 - step(1.0, r));
        gl_FragColor = vec4(uColor * alpha, 1.0);
      }`,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  mesh.frustumCulled = false;
  mesh.renderOrder = 10;
  mesh.visible = false;
  return mesh;
}

interface Shockwave {
  mesh: THREE.Mesh;
  age: number;
  life: number;
  size: number;
}

interface Flash {
  sprite: THREE.Sprite;
  age: number;
  life: number;
  size: number;
}

const SCREEN_NORMAL = new THREE.Vector3(0, 0, 1);

/** How a character's effects read: Vanguard's clean energy, the Hollow's embers and ash. */
export interface FxStyle {
  /** Guard field: Vanguard's hex disc, or a ragged ember ring. */
  guard: 'hex' | 'ember';
  /** Dark ash and smoke alongside the sparks. */
  ash: boolean;
  /** Void ink clouding round the parry (the Abyssal's Ink Shroud). */
  ink?: boolean;
}

export const DEFAULT_FX_STYLE: FxStyle = { guard: 'hex', ash: false };
/**
 * The Hollow's ash, drawn with normal blending. Lighter than the proposal's #3b3431 so it
 * still reads against the dark arena.
 */
const ASH: Rgb = [0.38, 0.34, 0.31];
/** The Abyssal's ink: blue-black, with a trace of its glow. */
const INK: Rgb = [0.05, 0.07, 0.09];

/**
 * The wall skim (wallSkim.ts): the anchors tested against the well's wall, where a model has
 * them. A skim's strength runs from a graze up to a full-speed scrape at SKIM_FULL_SPEED
 * (world units a second, along the wall and into it). Sparks stream off the wall at up to
 * SKIM_SPARKS_PER_SECOND, paced by the body's speed up to SKIM_MAX_SPARK_SPEED and lifted
 * SKIM_LIFT fighter sizes off it so the wall doesn't hide them; every SKIM_CINDER_EVERY-th
 * leaves a cinder glowing on the wall where it was, so the path reads as a fading scorch.
 */
const WALL_PROBES = ['fx_chest', 'fx_back', 'fx_eye_l', 'fx_eye_r', 'fx_foot_l', 'fx_foot_r', 'fx_wing_tip', 'fx_wing_tip_r', 'fx_wing_mid', 'fx_lance_tip', 'fx_mantle_tip'];
const SKIM_FULL_SPEED = 45;
const SKIM_MAX_SPARK_SPEED = 80;
const SKIM_SPARKS_PER_SECOND = 110;
const SKIM_LIFT = 0.3;
const SKIM_CINDER_EVERY = 3;

const random = (min: number, max: number): number => min + Math.random() * (max - min);
const jitter = (scale: number): THREE.Vector3 => new THREE.Vector3(random(-1, 1), random(-1, 1), random(-1, 1)).multiplyScalar(scale);

/** Window strength for a cue: 0 outside, easing in over two frames and out over three. */
function windowStrength(cue: FxCue, frame: number): number {
  if (cue.start === undefined || cue.end === undefined) return 0;
  if (frame < cue.start - 2 || frame > cue.end + 3) return 0;
  const rise = THREE.MathUtils.clamp((frame - (cue.start - 2)) / 2, 0, 1);
  const fall = THREE.MathUtils.clamp(((cue.end + 3) - frame) / 3, 0, 1);
  return Math.min(rise, fall);
}

function crossed(cueFrame: number, previous: number, current: number): boolean {
  return current >= previous ? previous < cueFrame && cueFrame <= current : cueFrame > previous || cueFrame <= current;
}

/**
 * Effects for one fighter. Each frame: place glows on anchors, evaluate the clip's
 * cue windows and one-shot cues, and report a rim flash, camera shake and the blade's
 * warm-light strength for the renderer and cel shader to apply.
 */
export class FighterFx {
  readonly group = new THREE.Group();
  readonly particles = new ParticleField();
  rimFlash = 0;
  shake = 0;
  /** 0..1 while the fighter is exposed (recovering, staggered, launched); cools the cel rim. */
  exposure = 0;
  /** Energy blade light for the cel shader: world position and strength. */
  readonly glowPosition = new THREE.Vector3();
  glowIntensity = 0;
  /** Thruster scale: 1 for a boost, larger for a super boost. Set by the match runtime. */
  boostScale = 1;
  /**
   * How the fighter is moving under its own power, set by the match runtime each frame:
   * travel direction in the arena plane, `move` (0..1, a full-speed walk is 1), and
   * whether it is boosting or super boosting. `lift` (0..1) fires the jet on its own, for
   * climbing back out of the well. Drives the thruster jet.
   */
  readonly drive = { direction: new THREE.Vector3(1, 0, 0), move: 0, boost: false, superBoost: false, lift: 0 };
  /** Tells keep their authored proportions through camera moves. */
  readonly readScale = 1;
  /** The fighter's world scale, shared by the rig and its effects. */
  viewScale = 1;
  private colours: FxColours;
  private readonly anchors = new Map<string, THREE.Object3D>();
  private readonly eyeGlows = [glowSprite(0.9), glowSprite(0.9)];
  private readonly bladeGlow = glowSprite(0.85);
  private readonly backGlow = glowSprite(0);
  private readonly jet: Jet;
  private readonly footJets: Jet[];
  /** Eased jet strength (0 off, about 0.3 walking, 1 boosting) and last frame's boost state. */
  private jetLevel = 0;
  /** How much of the thrust comes from the feet rather than the back (eased). */
  private feetShare = 0;
  private boosting = false;
  /** Wind streaks left in the air while boosting, which the fighter rushes past. */
  private readonly speedLines: { jet: Jet; at: THREE.Vector3; direction: THREE.Vector3; age: number; life: number; length: number }[] = [];
  private speedLineClock = 0;
  private readonly lanceTrail: Ribbon;
  private readonly wingTrail: Ribbon;
  private readonly footTrails: Ribbon[];
  private readonly shield: THREE.Mesh;
  private readonly wall: THREE.Mesh;
  private readonly shockwaves: Shockwave[] = [];
  private readonly flashes: Flash[] = [];
  /** A wide streak from the chest after being launched or dunked, showing the flight. */
  private readonly comet: Ribbon;
  private cometTime = 0;
  /** Seconds the fighter is held fully exposed (stunned by a parry). */
  private exposureHold = 0;
  private shieldOpacity = 0;
  /** Live Bastion state. Standalone animation previews use the clip timeline. */
  bastionActive?: boolean;
  private wallOpacity = 0;
  private flare = 0;
  private previousFrame = 0;
  private previousClip = '';
  private elapsed = 0;
  private emberClock = 0;
  private readonly toView = new THREE.Vector3();

  /** Dark ash and smoke, for styles that use it. */
  private readonly ash: ParticleField | null;
  /** Void ink round the parry, for styles that use it. */
  private readonly ink: ParticleField | null;
  /** The Abyssal Reel's line, set each frame by the match runtime (setReelLine). */
  private readonly tether: Tether;
  private readonly reelEnd = new THREE.Vector3();
  private reelStrength = 0;
  private reelHauling = false;
  /**
   * The Void Step (setCloaked, voidVanish, voidArrive, setVoidSmear): the body is gone, so
   * its anchored glows hide; a smear runs from where it vanished to where it will arrive.
   */
  private cloaked = false;
  private readonly smear: Tether;
  private readonly smearFrom = new THREE.Vector3();
  private readonly smearTo = new THREE.Vector3();
  private smearStrength = 0;
  /** Anchors over the body, and their world positions, for the wall skim. */
  private readonly probes: THREE.Object3D[];
  private readonly probePoints: THREE.Vector3[];
  /** The wall skim this frame (setWallSkim), how hard it scrapes, and where it was last. */
  private skim: WallSkimFrame | null = null;
  private skimStrength = 0;
  private skimClock = 0;
  private skimCount = 0;
  private readonly skimAt = new THREE.Vector3();

  /** `baseSize` scales every effect with the model; 1 suits a 3.1 scale fighter. */
  constructor(model: THREE.Object3D, private readonly timeline: FxTimeline, palette: FighterPalette, private readonly baseSize = 1, private readonly style: FxStyle = DEFAULT_FX_STYLE) {
    this.colours = fxColoursFromPalette(palette);
    const { main, hot, ember } = this.colours;
    const size = baseSize;
    this.particles.scale = size;
    this.lanceTrail = new Ribbon(14, 0.5 * size, 0.16, hot);
    this.wingTrail = new Ribbon(30, 0.55 * size, 0.7, main);
    this.footTrails = [new Ribbon(18, 0.34 * size, 0.3, ember), new Ribbon(18, 0.34 * size, 0.3, ember)];
    this.comet = new Ribbon(26, 1.2 * size, 0.5, hot);
    this.jet = new Jet(main);
    this.footJets = [new Jet(main), new Jet(main)];
    for (let i = 0; i < 8; i += 1) this.speedLines.push({ jet: new Jet(hot), at: new THREE.Vector3(), direction: new THREE.Vector3(), age: 1, life: 1, length: 1 });
    this.shield = energyField(style.guard === 'ember' ? 'ring' : 'disc', main);
    this.ash = style.ash ? new ParticleField(600, 'normal') : null;
    if (this.ash) this.group.add(this.ash.points);
    this.ink = style.ink ? new ParticleField(320, 'normal') : null;
    if (this.ink) this.group.add(this.ink.points);
    this.tether = new Tether(main);
    this.group.add(this.tether.mesh);
    this.smear = new Tether(main);
    this.group.add(this.smear.mesh);
    this.wall = energyField('diamond', main);
    model.traverse((node: THREE.Object3D) => { if (node.name.startsWith('fx_')) this.anchors.set(node.name, node); });
    this.probes = WALL_PROBES.flatMap((name) => this.anchors.get(name) ?? []);
    this.probePoints = this.probes.map(() => new THREE.Vector3());
    this.group.name = 'fighter-fx';
    for (const sprite of [...this.eyeGlows, this.bladeGlow, this.backGlow]) this.group.add(sprite);
    this.group.add(this.jet.mesh, ...this.footJets.map((jet) => jet.mesh), ...this.speedLines.map((line) => line.jet.mesh), this.particles.points, this.lanceTrail.mesh, this.wingTrail.mesh, ...this.footTrails.map((trail) => trail.mesh), this.comet.mesh, this.shield, this.wall);
    for (let i = 0; i < 3; i += 1) {
      const sprite = glowSprite(0);
      sprite.visible = false;
      this.group.add(sprite);
      this.flashes.push({ sprite, age: 1, life: 1, size: 1 });
    }
    for (let i = 0; i < 8; i += 1) {
      const mesh = shockwaveMesh();
      this.group.add(mesh);
      this.shockwaves.push({ mesh, age: 1, life: 1, size: 1 });
    }
    this.applyColours();
  }

  /** Effect size: the model's scale and its far-camera boost. */
  private get size(): number {
    return this.baseSize * this.viewScale;
  }

  setPalette(palette: FighterPalette): void {
    this.colours = fxColoursFromPalette(palette);
    this.applyColours();
  }

  private applyColours(): void {
    const { main, hot, ember } = this.colours;
    const css = (rgb: Rgb) => new THREE.Color().setRGB(rgb[0], rgb[1], rgb[2], THREE.SRGBColorSpace);
    for (const eye of this.eyeGlows) (eye.material as THREE.SpriteMaterial).color.copy(css(main));
    (this.bladeGlow.material as THREE.SpriteMaterial).color.copy(css(main));
    (this.backGlow.material as THREE.SpriteMaterial).color.copy(css(ember));
    this.lanceTrail.setColour(hot);
    this.wingTrail.setColour(main);
    for (const trail of this.footTrails) trail.setColour(ember);
    this.comet.setColour(hot);
    this.jet.setColour(main);
    this.tether.setColour(main);
    this.smear.setColour(main);
    for (const jet of this.footJets) jet.setColour(main);
    for (const line of this.speedLines) line.jet.setColour(hot);
    for (const flash of this.flashes) (flash.sprite.material as THREE.SpriteMaterial).color.copy(css(hot));
    for (const field of [this.shield, this.wall]) ((field.material as THREE.ShaderMaterial).uniforms.uColor.value as THREE.Vector3).set(...main);
    for (const wave of this.shockwaves) ((wave.mesh.material as THREE.ShaderMaterial).uniforms.uColor.value as THREE.Vector3).set(...mixRgb(main, hot, 0.4));
  }

  private anchor(name: string, target: THREE.Vector3): THREE.Vector3 {
    const node = this.anchors.get(name);
    return node ? node.getWorldPosition(target) : target.set(0, 0, 0);
  }

  private shockwave(at: THREE.Vector3, normal: THREE.Vector3, size: number, life: number): void {
    const wave = this.shockwaves.find((candidate) => candidate.age >= candidate.life) ?? this.shockwaves[0];
    wave.age = 0;
    wave.life = life;
    wave.size = size * this.size;
    wave.mesh.position.copy(at);
    wave.mesh.lookAt(at.clone().add(normal));
    wave.mesh.visible = true;
  }

  private burst(at: THREE.Vector3, count: number, speed: [number, number], bias?: THREE.Vector3, gravity = 0): void {
    const { hot, main, ember } = this.colours;
    for (let i = 0; i < count; i += 1) {
      const direction = jitter(1).normalize();
      if (bias) direction.add(bias).normalize();
      this.particles.emit(at, direction.multiplyScalar(random(...speed)), random(0.18, 0.4), random(0.28, 0.63) * this.readScale, hot, mixRgb(main, ember, Math.random()), 3.5, gravity);
    }
  }

  /** Dark ash: lingers and drifts; `gravity` > 0 falls, < 0 rises like smoke. */
  private puffAsh(at: THREE.Vector3, velocity: THREE.Vector3, life: number, size: number, gravity = -0.3): void {
    this.ash?.emit(at, velocity, life, size * 1.3 * this.readScale, ASH, ASH, 1.4, gravity);
  }

  private ashBurst(at: THREE.Vector3, count: number, speed: [number, number]): void {
    if (!this.ash) return;
    for (let i = 0; i < count; i += 1) {
      this.puffAsh(at.clone().add(jitter(0.3 * this.size)), jitter(1).normalize().multiplyScalar(random(...speed)), random(0.7, 1.3), random(0.7, 1.3));
    }
  }

  /** A bright bloom that swells and fades: the frame of contact. */
  private flash(at: THREE.Vector3, size: number, life: number): void {
    const flash = this.flashes.find((candidate) => candidate.age >= candidate.life) ?? this.flashes[0];
    flash.age = 0;
    flash.life = life;
    flash.size = size * this.size;
    flash.sprite.position.copy(at);
    flash.sprite.visible = true;
  }

  /** Long, fast sparks thrown along a direction: the line of a hit. */
  private streak(at: THREE.Vector3, direction: THREE.Vector3, count: number): void {
    const { hot, main } = this.colours;
    for (let i = 0; i < count; i += 1) {
      const velocity = direction.clone().multiplyScalar(random(28, 48)).add(jitter(5));
      this.particles.emit(at.clone().add(jitter(0.4 * this.size)), velocity, random(0.25, 0.4), random(0.5, 0.9) * this.readScale, hot, main, 2.5);
    }
  }

  /**
   * Big, readable cues for what just happened (see outcomes.ts). `own` and `opponent`
   * are the two fighters' body centres in world space.
   */
  outcome(kind: FighterOutcome, own: THREE.Vector3, opponent: THREE.Vector3): void {
    const s = this.readScale;
    const toward = opponent.clone().sub(own).setZ(0);
    if (toward.lengthSq() < 1e-6) toward.set(1, 0, 0);
    toward.normalize();
    const away = toward.clone().negate();
    const across = new THREE.Vector3(-toward.y, toward.x, 0);
    const tip = this.anchor('fx_lance_tip', new THREE.Vector3());
    const chest = this.anchor('fx_chest', new THREE.Vector3());
    const hit = (scale: number): void => {
      // Dunks drive in from the lance; the contact sits on the target.
      const contact = opponent.clone().lerp(tip, 0.3);
      // Leave the centre legible during the shared hit pause. The falling
      // fighter supplies the second flash and the plunge trail.
      this.flash(contact, 3.0 * s * scale, 0.13);
      this.shockwave(contact, toward, 5.2 * s * scale, 0.32);
      this.shockwave(contact, SCREEN_NORMAL, 7.6 * s * scale, 0.41);
      this.burst(contact, Math.round(40 * scale), [14, 29], toward, 9);
      this.streak(contact, toward, Math.round(14 * scale));
    };
    const struck = (cometSeconds: number, count: number): void => {
      this.flash(chest, 2.15 * s, 0.12);
      this.burst(chest, count, [8, 20], away.clone().multiplyScalar(0.7), 8);
      this.ashBurst(chest, Math.round(count * 0.3), [2, 6]);
      this.cometTime = cometSeconds;
    };
    switch (kind) {
      case 'launch_hit': {
        const contact = tip.clone().lerp(opponent, 0.5);
        this.flash(contact, 4.6 * s, 0.16);
        this.shockwave(contact, toward, 4.5 * s, 0.35);
        this.shockwave(contact, SCREEN_NORMAL, 6.5 * s, 0.45);
        this.burst(contact, 44, [10, 26], toward.clone().multiplyScalar(0.9), 4);
        this.streak(contact, toward, 12);
        this.shake = Math.max(this.shake, 0.75);
        break;
      }
      case 'launched':
        struck(0.62, 28);
        this.shake = Math.max(this.shake, 0.5);
        break;
      case 'clash': {
        // Both fighters fire at the same midpoint, so their colours mix in one burst.
        const middle = own.clone().lerp(opponent, 0.5);
        this.flash(middle, 5 * s, 0.2);
        this.shockwave(middle, SCREEN_NORMAL, 7 * s, 0.4);
        this.burst(middle, 30, [8, 22], across.clone().multiplyScalar(0.8), 3);
        this.burst(middle, 30, [8, 22], across.clone().multiplyScalar(-0.8), 3);
        this.shake = Math.max(this.shake, 0.55);
        break;
      }
      case 'dunk_hit':
        hit(1);
        this.shake = Math.max(this.shake, 0.9);
        break;
      case 'dunked':
        struck(0.72, 22);
        this.shake = Math.max(this.shake, 0.7);
        break;
      case 'round_won':
        hit(1.4);
        this.shockwave(opponent, SCREEN_NORMAL, 14 * s, 0.8);
        this.shake = 1;
        break;
      case 'round_lost':
        struck(1.2, 120);
        this.shake = 1;
        break;
      case 'launch_break':
        // Bursting free of a launch: a radial blast from the body's centre.
        this.flash(own, 7 * s, 0.25);
        this.shockwave(own, SCREEN_NORMAL, 9 * s, 0.4);
        this.shockwave(own, SCREEN_NORMAL, 5 * s, 0.25);
        this.burst(own, 57, [14, 30]);
        this.ashBurst(own, 30, [3, 8]);
        this.exposure = 0;
        this.cometTime = 0;
        this.shake = Math.max(this.shake, 0.5);
        break;
      case 'parried': {
        this.flare = 1;
        const guard = this.shield.visible ? this.shield.position.clone() : chest.clone().addScaledVector(toward, 1.5 * this.size);
        // Leave the contact glint at the block, then clear the counter's path.
        this.flash(guard, 3.8 * s, 0.085);
        this.shockwave(guard, SCREEN_NORMAL, 4.8 * s, 0.19);
        this.burst(guard, 16, [8, 20], toward);
        this.shake = Math.max(this.shake, 0.45);
        break;
      }
      case 'got_parried': {
        // Stunned: knocked back from the guard and held exposed.
        const head = this.anchor('fx_eye_l', new THREE.Vector3());
        this.burst(head, 24, [3, 8], away.clone().multiplyScalar(0.6));
        this.exposureHold = 0.6;
        this.shake = Math.max(this.shake, 0.3);
        break;
      }
    }
    this.rimFlash = 1;
  }

  /**
   * The Abyssal Reel's line from the club out to `end`, in world space: `strength` (0..1)
   * fades it, and `hauling` runs its pulses back toward the fighter. Null hides it.
   */
  setReelLine(end: THREE.Vector3 | null, strength = 1, hauling = false): void {
    this.reelStrength = end ? Math.max(0, Math.min(1, strength)) : 0;
    if (end) this.reelEnd.copy(end);
    this.reelHauling = hauling;
  }

  /** The Reel's arms bite: a flash, a ring and sparks where they caught, and a jolt. */
  reelCatch(at: THREE.Vector3): void {
    const s = this.readScale;
    this.flash(at, 5 * s, 0.22);
    this.shockwave(at, SCREEN_NORMAL, 5.5 * s, 0.35);
    this.burst(at, 40, [6, 16]);
    this.rimFlash = 1;
    this.shake = Math.max(this.shake, 0.4);
  }

  /** Caught by a Reel: sparks off the body and held exposed while it is hauled in. */
  reeled(): void {
    const chest = this.anchor('fx_chest', new THREE.Vector3());
    this.burst(chest, 24, [3, 9]);
    this.exposureHold = 0.6;
    this.shake = Math.max(this.shake, 0.3);
  }

  /** Gone from sight (the Void Step's void): the eyes, blade and thruster glows hide and stop shedding sparks. */
  setCloaked(cloaked: boolean): void {
    this.cloaked = cloaked;
  }

  /**
   * The Void Step's smear from `from` (where it vanished) toward `to` (where it arrives),
   * in world space; `strength` (0..1) fades it, and null hides it.
   */
  setVoidSmear(from: THREE.Vector3 | null, to: THREE.Vector3 | null, strength = 1): void {
    this.smearStrength = from && to ? Math.max(0, Math.min(1, strength)) : 0;
    if (from) this.smearFrom.copy(from);
    if (to) this.smearTo.copy(to);
  }

  /** Into the void: a flash, an inward ring and sparks sucked toward where the body was. */
  voidVanish(at: THREE.Vector3, toward: THREE.Vector3): void {
    const s = this.readScale;
    const { hot, main } = this.colours;
    this.flash(at, 4 * s, 0.16);
    this.shockwave(at, SCREEN_NORMAL, 3.2 * s, 0.22);
    for (let i = 0; i < 30; i += 1) {
      const offset = jitter(1).normalize().multiplyScalar(random(1.2, 2.4) * this.size);
      const life = random(0.12, 0.2);
      this.particles.emit(at.clone().add(offset), offset.clone().multiplyScalar(-1 / (life * this.size)).addScaledVector(toward, random(4, 10)), life, random(0.3, 0.55) * s, hot, main, 0);
    }
  }

  /** Back behind the target: a flash at the eye, a ring and a fan of sparks thrown on along the step. */
  voidArrive(at: THREE.Vector3, along: THREE.Vector3): void {
    const s = this.readScale;
    const { hot, main } = this.colours;
    const eye = this.anchor(this.anchors.has('fx_eye') ? 'fx_eye' : 'fx_eye_l', new THREE.Vector3());
    this.flash(eye, 3.2 * s, 0.24);
    this.flash(at, 4.5 * s, 0.2);
    this.shockwave(at, SCREEN_NORMAL, 4 * s, 0.28);
    for (let i = 0; i < 26; i += 1) {
      this.particles.emit(at, along.clone().multiplyScalar(random(4, 12)).add(jitter(5)), random(0.18, 0.36), random(0.3, 0.55) * s, hot, main, 3);
    }
    this.rimFlash = 1;
    this.shake = Math.max(this.shake, 0.2);
  }

  /** World positions of anchors over the body (head, chest, back, feet, wing, weapon), for the wall skim. */
  bodyPoints(): readonly THREE.Vector3[] {
    this.probes.forEach((node, i) => node.getWorldPosition(this.probePoints[i]));
    return this.probePoints;
  }

  /**
   * The body meeting the well's wall this frame (wallSkim.ts), or null: set each frame by
   * the match runtime. A fresh strike glints on the wall, throws a spray of sparks along
   * the travel and jolts the camera a touch; a skim carrying on streams sparks off the
   * wall, leaving cinders along its path (see update). Harder and faster scrapes throw more.
   */
  setWallSkim(skim: WallSkimFrame | null): void {
    this.skim = skim;
    if (!skim) return;
    this.skimStrength = THREE.MathUtils.clamp((skim.speed + skim.impact) / SKIM_FULL_SPEED, 0.4, 1.3);
    this.skimAt.copy(skim.point).addScaledVector(skim.normal, SKIM_LIFT * this.size);
    if (!skim.first) return;
    const s = this.skimStrength;
    const at = this.skimAt;
    this.flash(at, 4.5 * s * this.readScale, 0.2);
    this.shockwave(at, skim.normal, 3.6 * s * this.readScale, 0.3);
    // A splash fanned wide across the wall and bounced off it, and a few long streaks.
    for (let i = 0; i < Math.round(34 * s); i += 1) this.skimSpark(skim, at, 1.1, 4, 2.5);
    for (let i = 0; i < Math.round(5 * s); i += 1) this.skimSpark(skim, at, 1.6, 1, 1);
    // The Hollow scrapes up a cloud of ash; the Abyssal smears ink along the wall.
    for (let i = 0; this.ash && i < Math.round(8 * s); i += 1) {
      this.puffAsh(at, this.alongWall(skim, random(1, 4), 1.2), random(0.7, 1.2), random(0.7, 1.1));
    }
    for (let i = 0; this.ink && i < Math.round(10 * s); i += 1) {
      this.ink.emit(at.clone().add(this.alongWall(skim, 0, 0.5 * this.size)), this.alongWall(skim, random(2, 5), 2), random(0.5, 0.9), random(1, 1.6) * this.readScale, INK, INK, 2.4, 0);
    }
    this.rimFlash = Math.max(this.rimFlash, 0.6);
    this.shake = Math.max(this.shake, 0.3 * Math.min(1, s));
  }

  /** `speed` along the skim's travel, scattered by `scatter` across the wall but never into it. */
  private alongWall(skim: WallSkimFrame, speed: number, scatter: number): THREE.Vector3 {
    const spread = jitter(scatter);
    spread.addScaledVector(skim.normal, -spread.dot(skim.normal));
    return spread.addScaledVector(skim.travel, speed);
  }

  /**
   * A spark scraped off the wall: thrown along the travel at `pace` times the body's own
   * speed (below 1 it falls behind, so the streak runs back along the path), fanned
   * across the wall and bounced off it.
   */
  private skimSpark(skim: WallSkimFrame, at: THREE.Vector3, pace: number, fan: number, bounce: number): void {
    const { hot, main, ember } = this.colours;
    // Emitted speeds are scaled by the effect size; the body's speed is in world units.
    const along = (Math.min(skim.speed, SKIM_MAX_SPARK_SPEED) * pace * random(0.5, 1.5) + random(3, 8)) / this.size;
    const start = at.clone().add(this.alongWall(skim, 0, 0.4 * this.size));
    const velocity = this.alongWall(skim, along, 2.5 * fan).addScaledVector(skim.normal, random(1.5, 6) * bounce);
    this.particles.emit(start, velocity, random(0.22, 0.45), random(0.4, 0.8) * this.readScale, hot, mixRgb(main, ember, Math.random()), 3);
  }

  setVisible(visible: boolean): void {
    this.group.visible = visible;
    if (!visible) {
      this.rimFlash = 0;
      this.shake = 0;
      this.glowIntensity = 0;
    }
  }

  /** Drop every transient effect, for rewinds and seeks. */
  reset(): void {
    this.particles.clear();
    this.ash?.clear();
    this.ink?.clear();
    this.reelStrength = 0;
    this.smearStrength = 0;
    for (const trail of [this.lanceTrail, this.wingTrail, ...this.footTrails]) trail.clear();
    this.skim = null;
    this.skimClock = 0;
    this.skimCount = 0;
    for (const wave of this.shockwaves) wave.age = wave.life;
    this.shieldOpacity = 0;
    this.wallOpacity = 0;
    this.flare = 0;
    this.rimFlash = 0;
    this.shake = 0;
    this.exposure = 0;
    this.exposureHold = 0;
    this.comet.clear();
    this.cometTime = 0;
    this.jetLevel = 0;
    this.feetShare = 0;
    this.boosting = false;
    for (const line of this.speedLines) line.age = line.life;
    for (const flash of this.flashes) flash.age = flash.life;
    this.previousClip = '';
  }

  /**
   * Advance one frame. `forward` and `up` are the fighter's facing and head directions in
   * the arena plane, after mirroring and aim roll.
   */
  update(dt: number, clip: string, frame: number, forward: THREE.Vector3, up: THREE.Vector3, viewPosition: THREE.Vector3): void {
    this.elapsed += dt;
    const { toView, size } = this;
    this.particles.scale = size;
    if (this.ash) this.ash.scale = size;
    if (this.ink) this.ink.scale = size;
    for (const ribbon of [this.lanceTrail, this.wingTrail, ...this.footTrails, this.comet]) ribbon.scale = this.viewScale;
    const { main, hot, ember } = this.colours;
    if (clip !== this.previousClip) {
      this.previousClip = clip;
      this.previousFrame = frame;
    }
    const cues = this.timeline.clips[clip] ?? [];
    const strength: Record<string, number> = {};
    for (const cue of cues) {
      if (cue.frame !== undefined) {
        if (crossed(cue.frame, this.previousFrame, frame)) this.fire(cue.type, forward, up);
      } else {
        strength[cue.type] = Math.max(strength[cue.type] ?? 0, windowStrength(cue, frame));
      }
    }
    this.previousFrame = frame;
    const thrust = strength.thrust ?? 0;
    const boost = strength.boost ?? 0;
    const tumble = strength.tumble ?? 0;
    const charge = strength.charge ?? 0;
    this.exposureHold = Math.max(0, this.exposureHold - dt);
    const exposedTarget = this.exposureHold > 0 ? 1 : strength.exposed ?? 0;
    this.exposure += (exposedTarget - this.exposure) * Math.min(1, dt * 10);
    const exposure = this.exposure;

    // The blade, eyes and embers carry the fighter's state: they swell while charging and
    // striking, and gutter while exposed.
    // The Bell wakes at its iris and fires from the moving shard.
    const chargeOrigin = clip === 'BL_intro' ? 'fx_eye'
      : clip === 'BL_shard' ? 'fx_shard_launch' : 'fx_lance_tip';
    const tip = this.anchor(chargeOrigin, new THREE.Vector3());
    const flicker = 0.85 + 0.15 * Math.sin(this.elapsed * 31) * Math.sin(this.elapsed * 17);
    const sputter = exposure > 0.05 ? 1 - exposure * (0.55 + 0.35 * Math.max(0, Math.sin(this.elapsed * 23) * Math.sin(this.elapsed * 7.3))) : 1;
    this.bladeGlow.position.copy(tip);
    this.bladeGlow.scale.setScalar((1.2 + (charge * 1.32 + thrust * 1.03) * this.readScale + this.flare * 0.6) * flicker * sputter * size);
    this.glowPosition.copy(tip);
    this.glowIntensity = (0.35 + charge * 0.6 + thrust * 0.9 + this.rimFlash * 0.6) * flicker * sputter;
    this.anchor('fx_eye_l', this.eyeGlows[0].position);
    this.anchor('fx_eye_r', this.eyeGlows[1].position);
    const eyeLevel = (0.5 + 0.05 * Math.sin(this.elapsed * 3) + charge * 0.15) * (1 - exposure * 0.45);
    for (const eye of this.eyeGlows) {
      eye.scale.setScalar(eyeLevel * size);
      (eye.material as THREE.SpriteMaterial).opacity = 0.9 * (1 - exposure * 0.5 * (0.6 + 0.4 * Math.sin(this.elapsed * 13)));
    }
    this.emberClock += dt;
    if (this.emberClock > 0.09 && !this.cloaked) {
      this.emberClock = 0;
      // Embers rise from a live blade and fall from a guttering one.
      const rise = exposure > 0.3 ? -random(0.4, 1.4) : random(0.4, 1.2);
      this.particles.emit(tip, new THREE.Vector3(random(-0.4, 0.4), rise, random(-0.4, 0.4)), random(0.4, 0.8), random(0.25, 0.45), main, ember, 1.5, exposure > 0.3 ? 2.5 : -0.6);
    }
    if (exposure > 0.3 && Math.random() < dt * 10 * exposure) {
      const seam = this.anchor(Math.random() < 0.5 ? 'fx_chest' : 'fx_back', new THREE.Vector3()).add(jitter(0.5 * size));
      this.particles.emit(seam, new THREE.Vector3(random(-0.6, 0.6), -random(0.5, 2), random(-0.3, 0.3)), random(0.5, 0.9), random(0.2, 0.32), ember, ember, 1.2, 3);
      // A cooling Hollow sheds ash.
      this.puffAsh(seam, new THREE.Vector3(random(-0.4, 0.4), -random(0.2, 0.8), random(-0.2, 0.2)), random(0.9, 1.4), random(0.5, 0.8), 1.2);
    }
    // Wind-up tell: light converges into the lance tip from around the fighter.
    if (charge > 0.1) {
      for (let i = 0; i < 2; i += 1) {
        // Speeds are scaled on emit, so start the spark at the scaled offset to land on the tip.
        const offset = jitter(1).normalize().multiplyScalar(random(1.25, 2.2) * this.readScale);
        const life = random(0.16, 0.26);
        this.particles.emit(tip.clone().addScaledVector(offset, size), offset.clone().multiplyScalar(-1 / life), life, random(0.3, 0.5) * charge * this.readScale, hot, main, 0);
      }
    }

    // Lance thrust: a hot streak behind the tip and sparks thrown back along the shaft.
    const butt = this.anchor('fx_lance_butt', new THREE.Vector3());
    const shaft = tip.clone().sub(butt).normalize();
    this.lanceTrail.update(dt, tip, thrust > 0.2, viewPosition, thrust);
    if (thrust > 0.2) {
      for (let i = 0; i < 3; i += 1) {
        this.particles.emit(tip, shaft.clone().multiplyScalar(-random(5, 11)).add(jitter(2)), random(0.15, 0.3), random(0.3, 0.6), hot, ember, 4);
      }
      if (Math.random() < 0.6) this.puffAsh(tip, shaft.clone().multiplyScalar(-random(1, 3)).add(jitter(0.6)), random(0.4, 0.7), random(0.5, 0.8));
    }

    // Thrusters fire from where they would push the fighter: the back thruster driving it
    // forward or down, twin jets from the soles of its feet (swung forward in the retreat
    // pose, trailing beneath in the climb) pushing it back or up. They idle low while
    // walking and burn long while boosting, white-hot on a super boost; a boost kicks off
    // with a flash, a ring and a burst, and leaves wind streaks in the air.
    const { drive } = this;
    const boosting = drive.boost || drive.superBoost;
    const exhaust = drive.direction.lengthSq() > 1e-6 ? drive.direction.clone().normalize().negate() : forward.clone().negate();
    const heading = forward.dot(exhaust) * -1;
    const climb = up.dot(exhaust) * -1;
    const feetShare = (Math.max(0, -heading) + Math.max(0, climb)) / Math.max(1e-6, Math.abs(heading) + Math.abs(climb));
    this.feetShare += (feetShare - this.feetShare) * Math.min(1, dt * 12);
    const soles = [this.anchor('fx_foot_l', new THREE.Vector3()), this.anchor('fx_foot_r', new THREE.Vector3())];
    const backNozzle = this.anchor('fx_back', new THREE.Vector3());
    // Kicks, sparks and the glow come from whichever nozzle is doing most of the work.
    const back = this.feetShare > 0.5 ? soles[0].clone().lerp(soles[1], 0.5) : backNozzle;
    const jetTarget = Math.max(boosting ? 1 : 0.45 * Math.min(1, drive.move), boost, drive.lift);
    this.jetLevel += (jetTarget - this.jetLevel) * Math.min(1, dt * (jetTarget > this.jetLevel ? 30 : 8));
    const power = drive.superBoost ? this.boostScale : 1;
    if (boosting && !this.boosting) {
      const kick = drive.superBoost ? 1.6 : 1;
      this.flash(back, 3.4 * kick, 0.2);
      this.shockwave(back, exhaust, 3.8 * kick, 0.32);
      if (drive.superBoost) this.shockwave(back.clone().addScaledVector(exhaust, 1.5 * size), exhaust, 6.5, 0.45);
      const side = new THREE.Vector3(-exhaust.y, exhaust.x, 0);
      for (let i = 0; i < Math.round(28 * kick); i += 1) {
        const angle = random(0, Math.PI * 2);
        const spray = side.clone().multiplyScalar(Math.cos(angle)).add(SCREEN_NORMAL.clone().multiplyScalar(Math.sin(angle) * 0.6)).addScaledVector(exhaust, 0.8);
        this.particles.emit(back, spray.multiplyScalar(random(10, 22) * kick), random(0.2, 0.4), random(0.45, 0.8), hot, main, 3.5);
      }
      this.ashBurst(back, 10, [3, 7]);
      this.shake = Math.max(this.shake, drive.superBoost ? 0.3 : 0.15);
      this.rimFlash = Math.max(this.rimFlash, 0.6);
    }
    this.boosting = boosting;
    const level = this.jetLevel;
    const roar = 0.86 + 0.14 * Math.sin(this.elapsed * 53) * Math.sin(this.elapsed * 29);
    const heat = drive.superBoost ? 1 : level * 0.5;
    const backShare = 1 - this.feetShare;
    this.jet.place(backNozzle, exhaust, (0.9 + 4.4 * level) * power * roar * size * backShare, (0.6 + 0.6 * level) * Math.sqrt(power) * size,
      (0.5 + 0.8 * level) * Math.min(1, backShare * 2), heat, this.elapsed, viewPosition);
    for (const [i, jet] of this.footJets.entries()) {
      jet.place(soles[i], exhaust, (0.7 + 3.2 * level) * power * roar * size * this.feetShare, (0.4 + 0.4 * level) * Math.sqrt(power) * size,
        (0.5 + 0.8 * level) * Math.min(1, this.feetShare * 2), heat, this.elapsed + i * 0.37, viewPosition);
    }
    if (level > 0.05 && Math.random() < dt * 60 * Math.min(1, level * 1.5)) {
      for (let i = 0; i < Math.max(1, Math.round(level * 4 * power)); i += 1) {
        const plume = exhaust.clone().multiplyScalar(random(8, 16) * (0.5 + level) * power).add(jitter(1.5));
        this.particles.emit(back, plume, random(0.15, 0.35), random(0.3, 0.6) * (0.6 + 0.6 * level) * Math.sqrt(power), hot, ember, 3);
      }
    }
    this.speedLineClock -= dt;
    if (boosting && this.speedLineClock <= 0) {
      this.speedLineClock = drive.superBoost ? 0.022 : 0.04;
      const line = this.speedLines.find((candidate) => candidate.age >= candidate.life) ?? this.speedLines[0];
      const travelDirection = exhaust.clone().negate();
      const offset = new THREE.Vector3(-travelDirection.y, travelDirection.x, 0).multiplyScalar(random(-2.2, 2.2) * size);
      line.at.copy(this.anchor('fx_chest', new THREE.Vector3())).add(offset).addScaledVector(travelDirection, random(0.5, 3) * size).add(new THREE.Vector3(0, 0, random(-1, 1) * size));
      line.direction.copy(exhaust);
      line.age = 0;
      line.life = random(0.16, 0.26);
      line.length = random(2.5, 4.5) * size * power;
    }
    for (const line of this.speedLines) {
      if (line.age >= line.life) {
        line.jet.mesh.visible = false;
        continue;
      }
      line.age += dt;
      const t = Math.min(1, line.age / line.life);
      line.jet.place(line.at, line.direction, line.length * (0.6 + 0.4 * t), 0.14 * size, 0.55 * Math.sin(Math.PI * t), 1, this.elapsed, viewPosition);
    }

    // Wing lift, glide and tumble: a trail off the leading feather and loose sparks.
    const wingTip = this.anchor('fx_wing_tip', new THREE.Vector3());
    const lift = strength.lift ?? 0;
    const trail = Math.max(strength.trail ?? 0, lift, boost, tumble * 0.6);
    const travel = exhaust.clone().multiplyScalar((boost > 0.2 || boosting ? 16 : 7) * size);
    this.wingTrail.update(dt, wingTip, trail > 0.2, viewPosition, trail, travel);
    if (lift > 0.2) {
      for (let i = 0; i < 2; i += 1) {
        const downdraft = up.clone().multiplyScalar(-random(3, 6)).add(new THREE.Vector3(random(-1.5, 1.5), 0, random(-1, 1)));
        this.particles.emit(wingTip, downdraft, random(0.3, 0.55), random(0.3, 0.55), main, ember, 2.5);
      }
    }
    if (((strength.trail ?? 0) > 0.2 || tumble > 0.2) && Math.random() < dt * 14) {
      this.particles.emit(wingTip, forward.clone().multiplyScalar(-random(1, 3)).add(jitter(0.8)), random(0.5, 0.9), random(0.2, 0.35), hot, main, 1.2);
    }

    // Boost: a glow at the nozzle, foot streaks and buffeting sparks.
    const thrusting = Math.max(boost, boosting ? 1 : 0);
    this.backGlow.position.copy(back);
    this.backGlow.scale.setScalar((0.78 * level + 1.58 * thrusting) * flicker * power * size);
    (this.backGlow.material as THREE.SpriteMaterial).opacity = 0.31 * level + 0.37 * thrusting;
    for (const [i, footTrail] of this.footTrails.entries()) {
      // Full strength when boosting, faint in a glide so motion still reads when the
      // far-side wingtip trail is hidden behind the body.
      const streak = Math.max(thrusting, (strength.trail ?? 0) * 0.45);
      footTrail.update(dt, this.anchor(i === 0 ? 'fx_foot_l' : 'fx_foot_r', new THREE.Vector3()), streak > 0.1, viewPosition, streak, travel);
    }
    if (thrusting > 0.2 && this.ash && Math.random() < 0.7) {
      this.puffAsh(back.clone().add(jitter(0.3 * size)), exhaust.clone().multiplyScalar(random(2, 5)).add(jitter(0.8)), random(0.6, 1.0), random(0.8, 1.4));
    }
    if (thrusting > 0.2) {
      for (let i = 0; i < Math.round(5 * power); i += 1) {
        const plume = exhaust.clone().multiplyScalar(random(10, 18) * power).addScaledVector(up, random(-1, 2)).add(jitter(1.5));
        this.particles.emit(back, plume, random(0.2, 0.4), random(0.5, 0.95) * Math.sqrt(power), hot, ember, 3);
      }
    }

    // Guard shield and Bastion wall: hex energy fields set between the facing and the
    // viewer, so they read from the side camera instead of edge-on.
    toView.subVectors(viewPosition, tip).setY(0).normalize();
    this.shieldOpacity += ((strength.shield ?? 0) - this.shieldOpacity) * Math.min(1, dt * 18);
    // Never delay the first guarded frame or imply protection during the release.
    this.wallOpacity = this.bastionActive === undefined ? (strength.wall ?? 0) : Number(this.bastionActive);
    this.flare = Math.max(0, this.flare - dt * 4);
    const wingMid = this.anchor('fx_wing_mid', new THREE.Vector3());
    const fieldNormal = forward.clone().multiplyScalar(0.55).add(toView.clone().multiplyScalar(0.8)).normalize();
    const shieldCentre = wingMid.clone().addScaledVector(forward, 1.3 * size).addScaledVector(up, 0.5 * size);
    this.placeField(this.shield, this.shieldOpacity, shieldCentre, fieldNormal, up, 2.0 * size);
    // The Bastion wall stands in front of the body and spans it, feet to crest, measured
    // along the body's own up so it stays aligned as the fighter rolls.
    const along = (name: string): number => this.anchor(name, new THREE.Vector3()).dot(up);
    const crest = Math.max(along('fx_eye_l'), along('fx_eye_r')) + 0.8 * size;
    const feet = Math.min(along('fx_foot_l'), along('fx_foot_r')) - 0.2 * size;
    const chest = this.anchor('fx_chest', new THREE.Vector3());
    const wallCentre = chest.clone().addScaledVector(up, (crest + feet) / 2 - chest.dot(up)).addScaledVector(forward, 2.05 * size);
    this.placeField(this.wall, this.wallOpacity, wallCentre, fieldNormal, up, Math.max(2 * size, crest - feet) / WALL_HEIGHT);
    for (const [field, opacity] of [[this.shield, this.shieldOpacity], [this.wall, this.wallOpacity]] as const) {
      if (opacity > 0.3 && Math.random() < dt * 20) {
        const edge = new THREE.Vector3(random(-1, 1), random(-1, 1), 0).normalize().multiplyScalar(field.scale.x * 0.95);
        edge.applyQuaternion(field.quaternion).add(field.position);
        this.particles.emit(edge, jitter(1.2), random(0.2, 0.4), random(0.25, 0.45), hot, main, 3);
      }
    }

    // The Reel's line, from the club tip out along its aim or onto its catch.
    this.tether.place(tip, this.reelEnd, 0.7 * size * this.readScale, this.reelStrength, this.reelHauling ? -1 : 1, this.elapsed, viewPosition);
    // The Void Step's smear, and while it is gone nothing glows where the body isn't.
    this.smear.place(this.smearFrom, this.smearTo, 1.1 * size * this.readScale, this.smearStrength, 1, this.elapsed, viewPosition);
    for (const sprite of [...this.eyeGlows, this.bladeGlow, this.backGlow]) sprite.visible = !this.cloaked;
    if (this.cloaked) this.glowIntensity = 0;
    if (this.reelStrength > 0.5 && Math.random() < dt * 30) {
      const along = tip.clone().lerp(this.reelEnd, Math.random());
      this.particles.emit(along, jitter(2), random(0.15, 0.3), random(0.25, 0.45), hot, main, 2);
    }

    // Ink Shroud: void ink clouds round the closed bud while the shield is up.
    if (this.ink && (strength.shield ?? 0) > 0.2 && Math.random() < dt * 40) {
      const chest = this.anchor('fx_chest', new THREE.Vector3());
      const drift = jitter(1).normalize().multiplyScalar(random(0.6, 2));
      this.ink.emit(chest.clone().add(jitter(0.9 * size)), drift, random(0.6, 1.1), random(1.2, 2.1) * this.readScale, INK, INK, 1.6, -0.2);
    }

    // Skimming the well's wall: sparks stream off it back along the travel, cinders glow
    // where it passed (the Hollow's with embers and ash, the Abyssal's with ink).
    const { skim } = this;
    if (skim) {
      const at = this.skimAt;
      this.skimClock += dt * SKIM_SPARKS_PER_SECOND * this.skimStrength;
      for (; this.skimClock >= 1; this.skimClock -= 1) {
        this.skimSpark(skim, at, 0.5, 1.5, 1.4);
        this.skimCount = (this.skimCount + 1) % SKIM_CINDER_EVERY;
        if (this.skimCount === 0) {
          const drift = this.alongWall(skim, Math.min(skim.speed, SKIM_MAX_SPARK_SPEED) * 0.08 / size, 0.3).addScaledVector(skim.normal, 0.3);
          this.particles.emit(at.clone().add(this.alongWall(skim, 0, 0.3 * size)), drift, random(0.35, 0.6), random(0.5, 0.85) * this.readScale, hot, ember, 5);
        }
      }
      if (this.ash && Math.random() < dt * 18) {
        this.puffAsh(at, this.alongWall(skim, random(0.5, 2), 0.6).addScaledVector(skim.normal, random(0.5, 1.5)), random(0.8, 1.3), random(0.6, 1), -0.3);
        this.particles.emit(at, this.alongWall(skim, random(1, 3), 1).addScaledVector(skim.normal, random(0.5, 2)), random(0.5, 0.9), random(0.25, 0.4), ember, ember, 1.5, -0.6);
      }
      if (this.ink && Math.random() < dt * 12) {
        this.ink.emit(at.clone().add(this.alongWall(skim, 0, 0.4 * size)), this.alongWall(skim, random(1, 3), 1), random(0.5, 0.8), random(0.9, 1.4) * this.readScale, INK, INK, 2, 0);
      }
    } else {
      this.skimClock = 0;
    }

    // After a launch or dunk, a comet streak from the chest traces the flight.
    this.cometTime = Math.max(0, this.cometTime - dt);
    this.comet.update(dt, this.anchor('fx_chest', new THREE.Vector3()), this.cometTime > 0, viewPosition, Math.min(1, this.cometTime * 2.5));
    for (const flash of this.flashes) {
      if (flash.age >= flash.life) {
        flash.sprite.visible = false;
        continue;
      }
      flash.age += dt;
      const t = Math.min(1, flash.age / flash.life);
      flash.sprite.scale.setScalar(flash.size * (0.55 + 0.45 * (1 - (1 - t) ** 2)));
      (flash.sprite.material as THREE.SpriteMaterial).opacity = (1 - t) ** 2;
    }
    for (const wave of this.shockwaves) {
      if (wave.age >= wave.life) {
        wave.mesh.visible = false;
        continue;
      }
      wave.age += dt;
      const t = Math.min(1, wave.age / wave.life);
      wave.mesh.scale.setScalar(wave.size * (0.25 + 0.75 * (1 - (1 - t) ** 3)));
      const uniforms = (wave.mesh.material as THREE.ShaderMaterial).uniforms;
      uniforms.uOpacity.value = 1.08 * (1 - t) ** 1.7;
      uniforms.uWidth.value = 0.084 - 0.061 * t;
    }

    this.particles.update(dt);
    this.ash?.update(dt);
    this.ink?.update(dt);
    this.rimFlash = Math.max(this.rimFlash - dt * 3.5, thrust * 0.45, boost * 0.25);
    this.shake = Math.max(0, this.shake - dt * 2.5);
  }

  private placeField(field: THREE.Mesh, opacity: number, at: THREE.Vector3, normal: THREE.Vector3, up: THREE.Vector3, size: number): void {
    field.visible = opacity > 0.01;
    if (!field.visible) return;
    const material = field.material as THREE.ShaderMaterial;
    material.uniforms.uOpacity.value = opacity;
    material.uniforms.uFlare.value = this.flare;
    material.uniforms.uTime.value = this.elapsed;
    const pop = 0.82 + 0.18 * Math.min(1, opacity * 1.6) + this.flare * 0.08;
    field.scale.setScalar(size * pop);
    field.position.copy(at);
    field.up.copy(up);
    field.lookAt(at.clone().add(normal));
  }

  private fire(type: string, forward: THREE.Vector3, up: THREE.Vector3): void {
    const tip = this.anchor('fx_lance_tip', new THREE.Vector3());
    const butt = this.anchor('fx_lance_butt', new THREE.Vector3());
    const shaft = tip.clone().sub(butt).normalize();
    const { hot, main } = this.colours;
    // These are local accents only. The simulation owns projectile travel
    // and contact, including a missed shot.
    if (type === 'wake' && this.anchors.has('fx_eye')) {
      const eye = this.anchor('fx_eye', new THREE.Vector3());
      this.flash(eye, 1.85, 0.13);
      this.shockwave(eye, SCREEN_NORMAL, 1.14, 0.21);
    } else if ((type === 'toll' || type === 'peal') && this.anchors.has('fx_ring')) {
      const lip = this.anchor('fx_ring', new THREE.Vector3());
      const toll = type === 'toll';
      this.shockwave(lip, SCREEN_NORMAL, toll ? 4.5 : 2.45, toll ? 0.34 : 0.23);
      if (toll) this.shockwave(lip, up, 3.65, 0.26);
    } else if (type === 'shard' && this.anchors.has('fx_shard_launch')) {
      const release = this.anchor('fx_shard_launch', new THREE.Vector3());
      this.flash(release, 1.9, 0.12);
      this.burst(release, 9, [3, 7], forward.clone().negate());
    } else if (type === 'impact') {
      // The strike itself. Whether it landed shows in the outcome effects, so a whiff
      // reads as a whiff.
      this.shockwave(tip, shaft, 1.6 * this.readScale, 0.2);
      this.burst(tip, 14, [4, 10], shaft.clone().multiplyScalar(-0.6), 4);
      this.rimFlash = Math.max(this.rimFlash, 0.5);
    } else if (type === 'flare') {
      this.flare = 1;
      // The flare lands on whichever field is up: the guard shield or the Bastion wall.
      const field = this.wallOpacity > this.shieldOpacity ? this.wall : this.shield;
      const centre = field.position.clone();
      const normal = new THREE.Vector3(0, 0, 1).applyQuaternion(field.quaternion);
      this.shockwave(centre, normal, field === this.wall ? 4.2 : 3.4, 0.3);
      for (let i = 0; i < 30; i += 1) {
        const spray = jitter(1).normalize().addScaledVector(normal, 0.8).normalize();
        this.particles.emit(centre, spray.multiplyScalar(random(4, 10)), random(0.2, 0.45), random(0.3, 0.6), hot, main, 3);
      }
      this.rimFlash = Math.max(this.rimFlash, 0.7);
      this.shake = 0.15;
      if (this.ink) {
        for (let i = 0; i < 26; i += 1) {
          const spray = jitter(1).normalize().multiplyScalar(random(3, 7));
          this.ink.emit(centre, spray, random(0.7, 1.2), random(1.4, 2.4) * this.readScale, INK, INK, 2.4, 0);
        }
      }
    } else if (type === 'shatter') {
      // Guard broken: shards burst off the chest, thrown back from the facing.
      const chest = this.anchor('fx_chest', new THREE.Vector3());
      this.burst(chest, 40, [5, 12], forward.clone().multiplyScalar(-0.8).addScaledVector(up, 0.3), 8);
      this.ashBurst(chest, 18, [1, 4]);
      this.shockwave(chest, forward.clone().add(new THREE.Vector3(0, 0, 0.6)).normalize(), 2.6, 0.28);
      this.rimFlash = 0.9;
      this.shake = 0.3;
    } else if (type === 'slam') {
      // Dunked: a heavy downward impact with a wide ring.
      const chest = this.anchor('fx_chest', new THREE.Vector3());
      this.shockwave(chest, up, 4.6, 0.45);
      this.shockwave(chest, new THREE.Vector3(0, 0, 1), 2.4, 0.3);
      this.burst(chest, 60, [6, 18], up.clone().multiplyScalar(-0.9), 10);
      this.ashBurst(chest, 24, [2, 5]);
      this.rimFlash = 1;
      this.shake = 0.45;
    } else if (type === 'unfurl') {
      // Recover: the wing snaps open with a ring and a fan of sparks.
      const wingMid = this.anchor('fx_wing_mid', new THREE.Vector3());
      this.shockwave(wingMid, new THREE.Vector3(0, 0, 1), 3.0, 0.32);
      this.burst(wingMid, 26, [3, 8], up.clone().multiplyScalar(0.5));
      this.rimFlash = Math.max(this.rimFlash, 0.5);
    }
  }

  dispose(): void {
    this.particles.dispose();
    this.group.traverse((node: THREE.Object3D) => {
      const mesh = node as THREE.Mesh;
      if (mesh.geometry && mesh !== (this.particles.points as unknown as THREE.Mesh)) mesh.geometry.dispose();
      const material = mesh.material as THREE.Material | undefined;
      if (material && mesh !== (this.particles.points as unknown as THREE.Mesh)) material.dispose();
    });
  }
}
