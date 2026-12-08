import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { OutlineEffect } from 'three/examples/jsm/effects/OutlineEffect.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { createScene, applyStageAtmospherePreset, resizeScene } from '../view/scene';
import { loadStageModelAssets } from '../view/stageModelRuntime';
import { DEFAULT_ASSET_MANIFEST } from '../view/assets/defaultManifest';
import { cleanupRender } from '../view/render';
import { ONLINE_ALPHA_STAGE_ATMOSPHERE_ID, STAGE_ATMOSPHERE_OPTIONS } from '../view/stageAtmosphere';
import vanguardUrl from './generated/vanguard-v2.glb?url';

// The Blender model is 1.9 m tall; sprite fighters read about 6 world units tall.
const MODEL_SCALE = 3.1;
const FIGHTER_X = 9;
const FEET_Y = -0.3;
// Same three-quarter turn the sprites were drawn in: facing screen right, chest toward camera.
const FACING_DEGREES = 62;

// Cel shading kept in step with the Blender toon style (linear colours).
const BANDS: ReadonlyArray<readonly [number, number, number]> = [[0.50, 0.56, 0.82], [0.78, 0.82, 0.95], [1, 1, 1]];
const BAND_EDGES = [0.125, 0.5]; // N.L thresholds between shadow, mid and lit
const BASE_BRIGHTEN = 1.18;
const RIM_COLOR = new THREE.Color().setRGB(0.10, 0.15, 0.28, THREE.LinearSRGBColorSpace);
const OUTLINE_COLOR = new THREE.Color('#0a0e1c');
const FLAT_MATERIALS = new Set(['VG_glow', 'VG_eye', 'VG_trim', 'VG_energy', 'VG_energy_halo']);
const UNOUTLINED_MATERIALS = new Set(['VG_glow', 'VG_energy', 'VG_energy_halo']);
const MAX_GLOW = 2.2;

const canvas = document.querySelector<HTMLCanvasElement>('#stage')!;
const status = document.querySelector<HTMLElement>('#status')!;
const clipSelect = document.querySelector<HTMLSelectElement>('#clip')!;
const speed = document.querySelector<HTMLInputElement>('#speed')!;
const speedValue = document.querySelector<HTMLOutputElement>('#speedValue')!;
const opponentSelect = document.querySelector<HTMLSelectElement>('#opponent')!;
const stagePreset = document.querySelector<HTMLSelectElement>('#stagePreset')!;
const tilt = document.querySelector<HTMLInputElement>('#tilt')!;
const distance = document.querySelector<HTMLInputElement>('#distance')!;
const orbit = document.querySelector<HTMLInputElement>('#orbit')!;
const outline = document.querySelector<HTMLInputElement>('#outline')!;
const motion = document.querySelector<HTMLButtonElement>('#motion')!;

const context = createScene(canvas, { stageModelEntries: DEFAULT_ASSET_MANIFEST.models });
context.camera.far = 1000;
context.camera.updateProjectionMatrix();
for (const node of Object.values(context.playerMeshes)) node.visible = false;
for (const option of STAGE_ATMOSPHERE_OPTIONS) stagePreset.add(new Option(option.label, option.id));
stagePreset.value = ONLINE_ALPHA_STAGE_ATMOSPHERE_ID;
const selectStage = (): void => { applyStageAtmospherePreset(context, stagePreset.value); };
selectStage();
stagePreset.addEventListener('change', selectStage);

// Fighters render in their own pass with their own key light, so stage lighting
// never changes the cel bands; the outline pass draws ink lines a fixed pixel width.
const characterScene = new THREE.Scene();
const keyLight = new THREE.DirectionalLight(0xffffff, Math.PI);
keyLight.position.set(2, 6, 7);
characterScene.add(keyLight);
const outlineEffect = new OutlineEffect(context.renderer, {
  defaultThickness: 0.0035,
  defaultColor: OUTLINE_COLOR.toArray(),
  defaultAlpha: 1,
  defaultKeepAlive: true,
});
outlineEffect.autoClear = false;

function bandTexture(): THREE.DataTexture {
  const size = 64;
  const data = new Uint8Array(size * 4);
  for (let i = 0; i < size; i += 1) {
    const nDotL = ((i + 0.5) / size) * 2 - 1;
    const band = nDotL < BAND_EDGES[0] ? BANDS[0] : nDotL < BAND_EDGES[1] ? BANDS[1] : BANDS[2];
    band.forEach((value, channel) => { data[i * 4 + channel] = Math.round(value * 255); });
    data[i * 4 + 3] = 255;
  }
  const texture = new THREE.DataTexture(data, size, 1, THREE.RGBAFormat);
  texture.minFilter = THREE.NearestFilter;
  texture.magFilter = THREE.NearestFilter;
  texture.generateMipmaps = false;
  texture.needsUpdate = true;
  return texture;
}

const bands = bandTexture();
// three's toon shader reads only the red channel of the gradient; read all three so
// the shadow band keeps its cool tint, then add a hard rim on grazing edges.
const tintedGradient = THREE.ShaderChunk.gradientmap_pars_fragment.replace(
  'return vec3( texture2D( gradientMap, coord ).r );',
  'return texture2D( gradientMap, coord ).rgb;',
);

function toonMaterial(source: THREE.MeshStandardMaterial): THREE.Material {
  const color = source.color.clone().multiplyScalar(BASE_BRIGHTEN);
  const material = new THREE.MeshToonMaterial({ color, gradientMap: bands, name: source.name });
  material.onBeforeCompile = (shader) => {
    shader.uniforms.rimColor = { value: RIM_COLOR };
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <gradientmap_pars_fragment>', tintedGradient)
      .replace('void main() {', 'uniform vec3 rimColor;\nvoid main() {')
      .replace('#include <opaque_fragment>',
        'outgoingLight += rimColor * step( 0.82, 1.0 - abs( dot( normal, normalize( vViewPosition ) ) ) );\n#include <opaque_fragment>');
  };
  return material;
}

function flatMaterial(source: THREE.MeshStandardMaterial): THREE.Material {
  const strength = Math.min(MAX_GLOW, source.emissiveIntensity ?? 1);
  const color = source.emissive.clone().multiplyScalar(strength);
  const halo = source.name === 'VG_energy_halo';
  return new THREE.MeshBasicMaterial({
    color,
    name: source.name,
    transparent: halo,
    opacity: halo ? 0.35 : 1,
    depthWrite: !halo,
  });
}

const materials = new Map<string, THREE.Material>();
function stylise(model: THREE.Object3D): number {
  let triangles = 0;
  model.traverse((object: THREE.Object3D) => {
    const mesh = object as THREE.Mesh;
    if (!mesh.isMesh) return;
    mesh.frustumCulled = false; // animated bounds outgrow the bind pose
    const source = mesh.material as THREE.MeshStandardMaterial;
    if (!materials.has(source.name)) {
      const styled = FLAT_MATERIALS.has(source.name) ? flatMaterial(source) : toonMaterial(source);
      styled.userData.outlineParameters = { visible: !UNOUTLINED_MATERIALS.has(source.name) };
      materials.set(source.name, styled);
    }
    mesh.material = materials.get(source.name)!;
    const index = mesh.geometry.index;
    triangles += (index ? index.count : mesh.geometry.attributes.position.count) / 3;
  });
  return triangles;
}

function setOutlineWidth(): void {
  const thickness = Number(outline.value) / 10000;
  for (const material of materials.values()) {
    const params = material.userData.outlineParameters;
    params.thickness = thickness;
    params.visible = thickness > 0 && !UNOUTLINED_MATERIALS.has(material.name);
  }
}

interface Fighter {
  root: THREE.Group;
  model: THREE.Object3D;
  mixer: THREE.AnimationMixer;
  actions: Map<string, THREE.AnimationAction>;
  current?: THREE.AnimationAction;
}

function createFighter(source: THREE.Object3D, clips: THREE.AnimationClip[], x: number): Fighter {
  const model = cloneSkinned(source);
  model.scale.setScalar(MODEL_SCALE);
  const root = new THREE.Group();
  root.position.set(x, FEET_Y, 0);
  root.add(model);
  characterScene.add(root);
  const mixer = new THREE.AnimationMixer(model);
  const actions = new Map(clips.map((clip) => [clip.name, mixer.clipAction(clip)] as const));
  return { root, model, mixer, actions };
}

function play(fighter: Fighter, name: string): void {
  const next = fighter.actions.get(name);
  if (!next || next === fighter.current) return;
  next.reset().setEffectiveWeight(1).fadeIn(0.18).play();
  fighter.current?.fadeOut(0.18);
  fighter.current = next;
}

function face(fighter: Fighter, mode: 'right' | 'mirror' | 'turn'): void {
  // Mirroring keeps the wing on the far side like the flipped sprites; turning shows
  // the true other side, with the wing toward the camera.
  fighter.model.rotation.y = THREE.MathUtils.degToRad(mode === 'turn' ? -FACING_DEGREES : FACING_DEGREES);
  fighter.root.scale.set(mode === 'mirror' ? -1 : 1, 1, 1);
}

const lookAt = new THREE.Vector3(0, 2.6, 0);
function placeCamera(): void {
  const pitch = THREE.MathUtils.degToRad(Number(tilt.value));
  const yaw = THREE.MathUtils.degToRad(Number(orbit.value));
  const d = Number(distance.value) * Math.max(1, 1 / context.camera.aspect);
  context.camera.position.set(
    lookAt.x + Math.sin(yaw) * Math.cos(pitch) * d,
    lookAt.y - Math.sin(pitch) * d,
    lookAt.z + Math.cos(yaw) * Math.cos(pitch) * d,
  );
  context.camera.lookAt(lookAt);
}

let paused = false;
motion.addEventListener('click', () => {
  paused = !paused;
  motion.setAttribute('aria-pressed', String(paused));
  motion.textContent = paused ? 'Play' : 'Pause';
});
speed.addEventListener('input', () => { speedValue.value = `${(Number(speed.value) / 100).toFixed(2)}x`; });
outline.addEventListener('input', setOutlineWidth);
const resize = (): void => resizeScene(context);
window.addEventListener('resize', resize);

const fighters: Fighter[] = [];
let frame = 0;
let previous = performance.now();
let time = 0;
let fpsFrames = 0;
let fpsStart = previous;
let summary = '';

function animate(now: number): void {
  const delta = Math.min(0.05, (now - previous) / 1000);
  previous = now;
  if (!paused && document.visibilityState === 'visible') {
    time += delta;
    const scaled = delta * Number(speed.value) / 100;
    for (const fighter of fighters) if (fighter.root.visible) fighter.mixer.update(scaled);
  }
  context.stageBackgroundModel.root.userData.gameTime = time;
  const well = context.gravityWell.material as THREE.ShaderMaterial;
  well.uniforms.uTime.value = time * 0.5;
  placeCamera();
  const renderer = context.renderer;
  renderer.autoClear = true;
  renderer.render(context.scene, context.camera);
  renderer.autoClear = false;
  renderer.clearDepth();
  outlineEffect.render(characterScene, context.camera);
  renderer.autoClear = true;
  fpsFrames += 1;
  if (now - fpsStart > 1000) {
    status.textContent = `${summary} / ${Math.round(fpsFrames * 1000 / (now - fpsStart))} fps`;
    fpsFrames = 0;
    fpsStart = now;
  }
  frame = requestAnimationFrame(animate);
}

async function start(): Promise<void> {
  const [gltf] = await Promise.all([
    new GLTFLoader().loadAsync(vanguardUrl),
    loadStageModelAssets(context.stageBackgroundModel),
  ]);
  selectStage();
  const triangles = stylise(gltf.scene);
  const clips: THREE.AnimationClip[] = gltf.animations;
  for (const clip of clips) clipSelect.add(new Option(clip.name.replace(/^VG_/, '').replace('_', ' '), clip.name));
  clipSelect.value = clips.some((clip) => clip.name === 'VG_idle') ? 'VG_idle' : clips[0].name;
  fighters.push(createFighter(gltf.scene, clips, -FIGHTER_X), createFighter(gltf.scene, clips, FIGHTER_X));
  const applyOpponent = (): void => {
    face(fighters[0], 'right');
    const mode = opponentSelect.value;
    fighters[1].root.visible = mode !== 'none';
    if (mode !== 'none') face(fighters[1], mode === 'turn' ? 'turn' : 'mirror');
  };
  const applyClip = (): void => { for (const fighter of fighters) play(fighter, clipSelect.value); };
  applyOpponent();
  applyClip();
  opponentSelect.addEventListener('change', applyOpponent);
  clipSelect.addEventListener('change', applyClip);
  setOutlineWidth();
  summary = `GLB / ${Math.round(triangles).toLocaleString()} triangles / ${clips.length} clips`;
  status.textContent = summary;
  frame = requestAnimationFrame(animate);
}

start().catch((error: unknown) => {
  status.textContent = `Model failed: ${error instanceof Error ? error.message : String(error)}`;
});

window.addEventListener('beforeunload', () => {
  cancelAnimationFrame(frame);
  window.removeEventListener('resize', resize);
  for (const fighter of fighters) fighter.mixer.stopAllAction();
  for (const material of materials.values()) material.dispose();
  bands.dispose();
  cleanupRender(context);
}, { once: true });
