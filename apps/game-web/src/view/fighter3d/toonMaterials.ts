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
// Keep recessed joints dark. Lift mid-tone plate colours while retaining
// separation between the lit and shaded planes of pale colourways.
const DIFFUSE: Partial<Record<Role, number>> = { armor_dark: 1.55, undersuit: 1.08, steel: 1.40, steel_dark: 1.54 };
const SPECULAR: Partial<Record<Role, number>> = { armor: 0.16, armor_dark: 0.1, steel: 0.43, steel_dark: 0.22, trim: 0.24 };
export const DEFAULT_OUTLINE_THICKNESS = 0.00225;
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
    // The fighter's off-axis projection can skew its basis. Transform
    // normals by the inverse transpose and return them to world space.
    vWorldNormal = normalize((vec4(normalMatrix * objectNormal, 0.0) * viewMatrix).xyz);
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
    vec3 v = isOrthographic ? vec3(viewMatrix[0].z, viewMatrix[1].z, viewMatrix[2].z)
                            : normalize(cameraPosition - vWorldPosition);
    float nDotL = dot(n, uKeyDirection);
    // Three cel bands with a pixel of coverage at the terminators. A hard
    // texture step flickers as the small facets roll across the light.
    float aa = clamp(fwidth(nDotL) * 0.5, 0.012, 0.13);
    float mid = smoothstep(0.125 - aa, 0.125 + aa, nDotL);
    float lit = smoothstep(0.50 - aa, 0.50 + aa, nDotL);
    vec3 shade = mix(vec3(0.32, 0.37, 0.52), vec3(0.77, 0.82, 0.95), mid);
    vec3 colour = uColor * uKeyColor * mix(shade, vec3(1.16), lit);
    // Broad, coloured skylight catches upwards-facing surfaces. Preserve
    // the dark underside, and let the armour colour show through.
    float sky = smoothstep(-0.35, 0.90, n.y);
    colour += uRimColor * (0.15 + uColor * 0.42) * sky * (1.0 - 0.6 * lit);
    // A broad reflection under a narrow glint. Filter the edge over a
    // fragment so the curved plates stay stable as they turn at match zoom.
    float nh = max(0.0, dot(n, normalize(uKeyDirection + v)));
    float width = clamp(0.5 * fwidth(nh), 0.006, 0.06);
    colour += uKeyColor * uSpecular * (0.38 * smoothstep(0.76, 0.94, nh)
        + 0.62 * smoothstep(0.95 - width, 0.95 + width, nh));
    // A hard warm band from the energy blade on surfaces facing it.
    vec3 toGlow = uGlowPosition - vWorldPosition;
    float distanceToGlow = length(toGlow);
    float reach = clamp(1.0 - distanceToGlow / uGlowRange, 0.0, 1.0);
    colour += uColor * uGlowColor * smoothstep(0.25, 0.45, dot(n, toGlow / max(distanceToGlow, 1e-4))) * reach * reach;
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
    // A little of the core colour reaches the inner planes as well as the silhouette.
    // Tint the existing material and leave the dark joints and exposed state intact.
    float bounce = smoothstep(-0.12, 0.75, facing) * (1.0 - smoothstep(0.38, 0.78, grazing));
    colour += uWellColor * (uColor * 0.40 + vec3(0.055)) * bounce * (1.0 - uExposure);
    float edge = smoothstep(0.24, 0.67, grazing) * smoothstep(0.1, 0.62, facing);
    colour += uWellColor * edge * (1.0 - 0.6 * uExposure);
    // Put a reflected colour on the dark planes opposite the core, and
    // a narrow rim on the very edge. Keep the crease between plates.
    float reflected = 1.0 - smoothstep(0.05, 0.32, luma);
    colour += uRimColor * reflected * smoothstep(0.09, 0.49, grazing)
        * (0.22 + 0.28 * sky) * (1.0 - uExposure);
    colour += uRimColor * smoothstep(0.54, 0.78, grazing);
    // Ease bright metals towards white without clipping their facets.
    vec3 highlight = max(colour - 0.76, vec3(0.0));
    colour = min(colour, vec3(0.76)) + highlight / (1.0 + highlight / 0.24);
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

/** A separate camera pass may supply its own surface shading and reprojected light. */
export interface FighterShading {
  fragmentShader: string;
  wellPosition: THREE.Vector3;
}

/** One fighter's materials. Uniforms are shared so a single update reaches every part. */
export class FighterMaterials {
  readonly outline: THREE.ShaderMaterial;
  private readonly byName = new Map<string, THREE.ShaderMaterial>();
  private readonly defines: Record<string, number>;
  private readonly bones: { value: THREE.Matrix4[] };
  private readonly shared = {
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
  constructor(private palette: FighterPalette, boneMatrices: THREE.Matrix4[], private readonly shading?: FighterShading) {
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
    if (TOON_ROLES.has(role) || (this.shading && role === 'trim')) {
      material = new THREE.ShaderMaterial({
        name: materialName,
        defines: this.defines,
        uniforms: { ...this.shared, uBones: this.bones, uColor: { value: new THREE.Color() }, uSpecular: { value: SPECULAR[role] ?? 0 } },
        vertexShader: TOON_VERTEX,
        fragmentShader: this.shading?.fragmentShader ?? TOON_FRAGMENT,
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
    const gain = role === 'armor'
      ? THREE.MathUtils.lerp(2.72, 1.30, THREE.MathUtils.smoothstep(Math.max(colour.r, colour.g, colour.b), 0.10, 0.72))
      : DIFFUSE[role] ?? FLAT_STRENGTH[role] ?? 1;
    // Keep the Duelist's dark wings readable on ice. Taper off for pale skins.
    const liftWings = name.startsWith('DU_') && (role === 'undersuit' || role === 'armor_dark' || role === 'steel_dark');
    const lift = liftWings ? 1.05 * (1 - THREE.MathUtils.smoothstep(Math.max(colour.r, colour.g, colour.b), 0.05, 0.40)) : 0;
    colour.multiplyScalar(gain * (1 + lift));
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
    this.shared.uWellPosition.value.copy(this.shading?.wellPosition ?? fighterLighting.wellPosition);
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
