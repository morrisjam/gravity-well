import * as THREE from 'three';
import type { FighterPalette } from './palettes';
import { fighterLighting } from './lighting';

// Cel materials for rigged fighters, kept in step with the Blender toon style
// (art/source/blender/vanguard_model_v2.py). They light themselves from
// `fighterLighting` instead of scene lights, so fighters render in the game's single
// pass and every stage keeps the same bands. Outlines are inverted-hull shells pushed
// out a fixed screen fraction, so ink lines keep their weight at match zoom.
// Skinning happens here too, from a per-fighter bone-matrix uniform on plain meshes, so
// the game never needs three's skinned-mesh and animation classes.

/** Material roles exported by each rig as <character prefix>_<role>, e.g. VG_armor. */
type Role = 'armor' | 'armor_dark' | 'undersuit' | 'steel' | 'steel_dark' | 'trim' | 'glow' | 'eye' | 'energy' | 'energy_halo';

const TOON_ROLES: ReadonlySet<Role> = new Set(['armor', 'armor_dark', 'undersuit', 'steel', 'steel_dark']);
const UNOUTLINED_ROLES: ReadonlySet<Role> = new Set(['glow', 'energy', 'energy_halo']);
// Flat emissive strengths, capped where the Blender emission would clip.
const FLAT_STRENGTH: Partial<Record<Role, number>> = { trim: 1.0, glow: 2.2, eye: 1.8, energy: 2.2, energy_halo: 2.0 };
// Shadow, mid and lit bands as N.L multipliers; shadows lean cool like the painted sheets.
const BANDS: ReadonlyArray<readonly [number, number, number]> = [[0.56, 0.62, 0.86], [0.80, 0.84, 0.96], [1, 1, 1]];
const BAND_EDGES = [0.125, 0.5];
const BASE_BRIGHTEN = 1.3;
// Hard key-light glints, so metal reads as metal at match zoom.
const SPECULAR: Partial<Record<Role, number>> = { armor: 0.3, armor_dark: 0.22, steel: 0.6, steel_dark: 0.3 };
export const DEFAULT_OUTLINE_THICKNESS = 0.0035;
const OUTLINE_COLOR = new THREE.Color('#0a0e1c');
const EXPOSED_RIM = new THREE.Color().setRGB(0.16, 0.16, 0.18, THREE.LinearSRGBColorSpace);

function paletteColour(palette: FighterPalette, role: Role): string {
  switch (role) {
    case 'armor': return palette.armor;
    case 'armor_dark': return palette.armorDark;
    case 'undersuit': return palette.undersuit;
    case 'steel': return palette.steel;
    case 'steel_dark': return palette.steelDark;
    case 'trim': return palette.trim;
    case 'glow': return palette.glow;
    case 'eye': return palette.eye;
    case 'energy': return palette.energy;
    case 'energy_halo': return palette.halo;
  }
}

export function roleOf(materialName: string): Role | null {
  const role = materialName.replace(/^[A-Z]{2}_/, '') as Role;
  return TOON_ROLES.has(role) || role in FLAT_STRENGTH ? role : null;
}

export function isOutlined(materialName: string): boolean {
  const role = roleOf(materialName);
  return role !== null && !UNOUTLINED_ROLES.has(role);
}

let bandTexture: THREE.DataTexture | null = null;
function bands(): THREE.DataTexture {
  if (bandTexture) return bandTexture;
  const size = 64;
  const data = new Uint8Array(size * 4);
  for (let i = 0; i < size; i += 1) {
    const nDotL = ((i + 0.5) / size) * 2 - 1;
    const band = nDotL < BAND_EDGES[0] ? BANDS[0] : nDotL < BAND_EDGES[1] ? BANDS[1] : BANDS[2];
    band.forEach((value, channel) => { data[i * 4 + channel] = Math.round(value * 255); });
    data[i * 4 + 3] = 255;
  }
  bandTexture = new THREE.DataTexture(data, size, 1, THREE.RGBAFormat);
  bandTexture.minFilter = THREE.NearestFilter;
  bandTexture.magFilter = THREE.NearestFilter;
  bandTexture.generateMipmaps = false;
  bandTexture.needsUpdate = true;
  return bandTexture;
}

// Linear blend skinning: `transformed` and `objectNormal` in the mesh's space.
const SKINNING = /* glsl */ `
  attribute vec4 aJoints;
  attribute vec4 aWeights;
  uniform mat4 uBones[BONE_COUNT];
  mat4 skinMatrix() {
    return aWeights.x * uBones[int(aJoints.x)] + aWeights.y * uBones[int(aJoints.y)]
      + aWeights.z * uBones[int(aJoints.z)] + aWeights.w * uBones[int(aJoints.w)];
  }
`;
const SKINNED = /* glsl */ `
  mat4 skin = skinMatrix();
  vec3 transformed = (skin * vec4(position, 1.0)).xyz;
  vec3 objectNormal = mat3(skin) * normal;
`;

const TOON_VERTEX = /* glsl */ `
  ${SKINNING}
  varying vec3 vWorldNormal;
  varying vec3 vWorldPosition;
  void main() {
    ${SKINNED}
    vec4 world = modelMatrix * vec4(transformed, 1.0);
    vWorldPosition = world.xyz;
    vWorldNormal = normalize(mat3(modelMatrix) * objectNormal);
    gl_Position = projectionMatrix * viewMatrix * world;
  }
`;

const FLAT_VERTEX = /* glsl */ `
  ${SKINNING}
  void main() {
    ${SKINNED}
    gl_Position = projectionMatrix * modelViewMatrix * vec4(transformed, 1.0);
  }
`;

const FLAT_FRAGMENT = /* glsl */ `
  uniform vec3 uColor;
  uniform float uOpacity;
  uniform float uExposure;
  void main() {
    // Exposed fighters' trim and glows dim along with the drained body.
    gl_FragColor = vec4(uColor * (1.0 - uExposure * 0.55), uOpacity);
    #include <colorspace_fragment>
  }
`;

const TOON_FRAGMENT = /* glsl */ `
  uniform vec3 uColor;
  uniform sampler2D uBands;
  uniform vec3 uKeyDirection;
  uniform vec3 uKeyColor;
  uniform vec3 uRimColor;
  uniform vec3 uWellPosition;
  uniform vec3 uWellColor;
  uniform float uSpecular;
  uniform vec3 uGlowPosition;
  uniform vec3 uGlowColor;
  uniform float uGlowRange;
  uniform float uExposure;
  varying vec3 vWorldNormal;
  varying vec3 vWorldPosition;
  void main() {
    vec3 n = normalize(vWorldNormal);
    vec3 v = normalize(cameraPosition - vWorldPosition);
    float nDotL = dot(n, uKeyDirection);
    vec3 colour = uColor * uKeyColor * texture2D(uBands, vec2(nDotL * 0.5 + 0.5, 0.5)).rgb;
    colour += uKeyColor * uSpecular * step(0.95, dot(n, normalize(uKeyDirection + v)));
    // A hard warm band from the energy blade on surfaces facing it.
    vec3 toGlow = uGlowPosition - vWorldPosition;
    float distanceToGlow = length(toGlow);
    float reach = clamp(1.0 - distanceToGlow / uGlowRange, 0.0, 1.0);
    colour += uColor * uGlowColor * step(0.35, dot(n, toGlow / max(distanceToGlow, 1e-4))) * reach * reach;
    // Exposed (punishable): the body drains toward a cold grey that reads at any distance.
    float luma = dot(colour, vec3(0.299, 0.587, 0.114));
    colour = mix(colour, vec3(luma) * vec3(0.72, 0.76, 0.86), uExposure * 0.7);
    float grazing = 1.0 - abs(dot(n, v));
    // The Well's backlight, on the side of the silhouette that faces its core on screen.
    // In front of the core the light rings the whole silhouette, like an eclipse.
    vec3 toWell = normalize(uWellPosition - vWorldPosition);
    vec3 across = toWell - dot(toWell, v) * v;
    float lean = length(across);
    float facing = mix(1.0, dot(n, across / max(lean, 1e-4)), smoothstep(0.04, 0.25, lean));
    colour += uWellColor * (1.0 - uExposure * 0.5) * step(0.35, grazing) * step(0.3, facing);
    colour += uRimColor * step(0.7, grazing);
    gl_FragColor = vec4(colour, 1.0);
    #include <colorspace_fragment>
  }
`;

const OUTLINE_VERTEX = /* glsl */ `
  ${SKINNING}
  uniform float uThickness;
  void main() {
    ${SKINNED}
    vec4 clip = projectionMatrix * modelViewMatrix * vec4(transformed, 1.0);
    vec2 screenNormal = normalize((normalMatrix * objectNormal).xy + 1e-6);
    float aspect = projectionMatrix[1][1] / projectionMatrix[0][0];
    clip.xy += vec2(screenNormal.x / aspect, screenNormal.y) * uThickness * clip.w;
    gl_Position = clip;
  }
`;

const OUTLINE_FRAGMENT = /* glsl */ `
  uniform vec3 uColor;
  void main() {
    gl_FragColor = vec4(uColor, 1.0);
    #include <colorspace_fragment>
  }
`;

/**
 * An afterimage of a posed fighter (the Void Seer's Void Step): every part one flat colour,
 * additive and see-through, skinned from its own frozen copy of the bone palette so it
 * holds the pose it was left in. `uOpacity` fades it.
 */
export function createAfterimageMaterial(boneMatrices: THREE.Matrix4[], colour: THREE.Color): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    name: 'fighter-afterimage',
    defines: { BONE_COUNT: boneMatrices.length },
    uniforms: { uBones: { value: boneMatrices }, uColor: { value: colour.clone() }, uOpacity: { value: 0 }, uExposure: { value: 0 } },
    vertexShader: FLAT_VERTEX,
    fragmentShader: FLAT_FRAGMENT,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
}

/** One fighter's materials. Uniforms are shared so a single update reaches every part. */
export class FighterMaterials {
  readonly outline: THREE.ShaderMaterial;
  private readonly byName = new Map<string, THREE.ShaderMaterial>();
  private readonly defines: Record<string, number>;
  private readonly bones: { value: THREE.Matrix4[] };
  private readonly shared = {
    uBands: { value: bands() as THREE.Texture },
    uKeyDirection: { value: fighterLighting.keyDirection.clone() },
    uKeyColor: { value: fighterLighting.keyColor.clone() },
    uRimColor: { value: fighterLighting.rimColor.clone() },
    uWellPosition: { value: fighterLighting.wellPosition.clone() },
    uWellColor: { value: fighterLighting.wellColor.clone() },
    uGlowPosition: { value: new THREE.Vector3() },
    uGlowColor: { value: new THREE.Color(0, 0, 0) },
    uGlowRange: { value: 3.2 },
    uExposure: { value: 0 },
  };

  /** `boneMatrices` is the fighter's skinning palette, updated in place every pose. */
  constructor(private palette: FighterPalette, boneMatrices: THREE.Matrix4[]) {
    this.defines = { BONE_COUNT: boneMatrices.length };
    this.bones = { value: boneMatrices };
    this.outline = new THREE.ShaderMaterial({
      name: 'fighter-outline',
      defines: this.defines,
      uniforms: { uBones: this.bones, uThickness: { value: DEFAULT_OUTLINE_THICKNESS }, uColor: { value: OUTLINE_COLOR.clone() } },
      vertexShader: OUTLINE_VERTEX,
      fragmentShader: OUTLINE_FRAGMENT,
      side: THREE.BackSide,
    });
  }

  /** Material for an exported material name; created on first use, then shared. */
  get(materialName: string): THREE.Material | null {
    const existing = this.byName.get(materialName);
    if (existing) return existing;
    const role = roleOf(materialName);
    if (!role) return null;
    let material: THREE.ShaderMaterial;
    if (TOON_ROLES.has(role)) {
      material = new THREE.ShaderMaterial({
        name: materialName,
        defines: this.defines,
        uniforms: { ...this.shared, uBones: this.bones, uColor: { value: new THREE.Color() }, uSpecular: { value: SPECULAR[role] ?? 0 } },
        vertexShader: TOON_VERTEX,
        fragmentShader: TOON_FRAGMENT,
      });
    } else {
      const halo = role === 'energy_halo';
      material = new THREE.ShaderMaterial({
        name: materialName,
        defines: this.defines,
        uniforms: { uBones: this.bones, uColor: { value: new THREE.Color() }, uOpacity: { value: halo ? 0.35 : 1 }, uExposure: this.shared.uExposure },
        vertexShader: FLAT_VERTEX,
        fragmentShader: FLAT_FRAGMENT,
        transparent: halo,
        depthWrite: !halo,
      });
    }
    this.byName.set(materialName, material);
    this.applyColour(materialName, material);
    return material;
  }

  private applyColour(name: string, material: THREE.ShaderMaterial): void {
    const role = roleOf(name)!;
    const colour = (material.uniforms.uColor.value as THREE.Color).set(paletteColour(this.palette, role));
    colour.multiplyScalar(TOON_ROLES.has(role) ? BASE_BRIGHTEN : FLAT_STRENGTH[role] ?? 1);
  }

  setPalette(palette: FighterPalette): void {
    this.palette = palette;
    for (const [name, material] of this.byName) this.applyColour(name, material);
  }

  /**
   * Per-frame lighting: stage key, rim and Well light, a rim flash, the blade's warm light, and
   * `exposure`, which drains the body and rim to a cold grey while the fighter is vulnerable.
   */
  updateLighting(rimFlash: number, flashColour: THREE.Color, glowPosition: THREE.Vector3, glowColour: THREE.Color, glowIntensity: number, exposure = 0): void {
    this.shared.uKeyDirection.value.copy(fighterLighting.keyDirection);
    this.shared.uKeyColor.value.copy(fighterLighting.keyColor);
    this.shared.uRimColor.value.copy(fighterLighting.rimColor).lerp(EXPOSED_RIM, exposure * 0.8).lerp(flashColour, rimFlash * 0.55);
    this.shared.uWellPosition.value.copy(fighterLighting.wellPosition);
    this.shared.uWellColor.value.copy(fighterLighting.wellColor);
    this.shared.uGlowPosition.value.copy(glowPosition);
    this.shared.uGlowColor.value.copy(glowColour).multiplyScalar(glowIntensity);
    this.shared.uExposure.value = exposure;
  }

  setOutlineThickness(thickness: number): void {
    this.outline.uniforms.uThickness.value = thickness;
    this.outline.visible = thickness > 0;
  }

  dispose(): void {
    for (const material of this.byName.values()) material.dispose();
    this.outline.dispose();
  }
}
