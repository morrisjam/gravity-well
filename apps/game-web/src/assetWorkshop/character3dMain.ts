import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { OutlineEffect } from 'three/examples/jsm/effects/OutlineEffect.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { createScene, applyStageAtmospherePreset, resizeScene } from '../view/scene';
import { loadStageModelAssets } from '../view/stageModelRuntime';
import { DEFAULT_ASSET_MANIFEST } from '../view/assets/defaultManifest';
import { cleanupRender } from '../view/render';
import { ONLINE_ALPHA_STAGE_ATMOSPHERE_ID, STAGE_ATMOSPHERE_OPTIONS, resolveStageAtmosphere } from '../view/stageAtmosphere';
import { FighterFx, ParticleField, type FxTimeline } from './character3dFx';
import vanguardUrl from './generated/vanguard-v2.glb?url';
import fxTimelineUrl from './generated/vanguard-v2.fx.json?url';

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
const DEFAULT_RIM = new THREE.Color().setRGB(0.10, 0.15, 0.28, THREE.LinearSRGBColorSpace);
const FLASH_RIM = new THREE.Color('#ffb020');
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
const effectsSelect = document.querySelector<HTMLSelectElement>('#effects')!;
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

// Fighters render in their own pass with their own key light, so stage lighting only
// steers the cel bands through the colours chosen below. The outline pass draws ink
// lines a fixed pixel width; effects render last, additively, over both.
const characterScene = new THREE.Scene();
const fxScene = new THREE.Scene();
const keyLight = new THREE.DirectionalLight(0xffffff, Math.PI);
keyLight.position.set(2, 6, 7);
characterScene.add(keyLight);
const stageRim = DEFAULT_RIM.clone();
const outlineEffect = new OutlineEffect(context.renderer, {
  defaultThickness: 0.0035,
  defaultColor: OUTLINE_COLOR.toArray(),
  defaultAlpha: 1,
  defaultKeepAlive: true,
});
outlineEffect.autoClear = false;
const particles = new ParticleField();
fxScene.add(particles.points);

/** Match the stage: key light from the stage's key direction, rim tinted by its accent. */
function selectStage(): void {
  applyStageAtmospherePreset(context, stagePreset.value);
  const tokens = resolveStageAtmosphere(stagePreset.value).tokens;
  keyLight.color.set(0xffffff).lerp(new THREE.Color(tokens.keyLightColor), 0.35);
  const key = new THREE.Vector3(tokens.keyLightPositionX, tokens.keyLightPositionY, tokens.keyLightPositionZ);
  // Keep the key in front of the fighters so their faces stay in the lit band.
  if (key.lengthSq() < 1e-6 || key.z < 2) key.set(key.x, Math.max(4, key.y), Math.max(6, key.z));
  keyLight.position.copy(key.normalize().multiplyScalar(10));
  const accent = new THREE.Color(tokens.ringColor).lerp(new THREE.Color(tokens.backgroundEffectTint), 0.5);
  stageRim.copy(DEFAULT_RIM).lerp(accent.multiplyScalar(0.45), 0.6);
}
selectStage();
stagePreset.addEventListener('change', selectStage);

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

function toonMaterial(source: THREE.MeshStandardMaterial, rim: THREE.Color): THREE.Material {
  const color = source.color.clone().multiplyScalar(BASE_BRIGHTEN);
  const material = new THREE.MeshToonMaterial({ color, gradientMap: bands, name: source.name });
  material.onBeforeCompile = (shader) => {
    shader.uniforms.rimColor = { value: rim };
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

const allMaterials: THREE.Material[] = [];
/** Give one fighter its own cel materials, so its rim can flash independently. */
function stylise(model: THREE.Object3D, rim: THREE.Color): void {
  const own = new Map<string, THREE.Material>();
  model.traverse((object: THREE.Object3D) => {
    const mesh = object as THREE.Mesh;
    if (!mesh.isMesh) return;
    mesh.frustumCulled = false; // animated bounds outgrow the bind pose
    const source = mesh.material as THREE.MeshStandardMaterial;
    if (!own.has(source.name)) {
      const styled = FLAT_MATERIALS.has(source.name) ? flatMaterial(source) : toonMaterial(source, rim);
      styled.userData.outlineParameters = { visible: !UNOUTLINED_MATERIALS.has(source.name) };
      own.set(source.name, styled);
      allMaterials.push(styled);
    }
    mesh.material = own.get(source.name)!;
  });
}

function countTriangles(model: THREE.Object3D): number {
  let triangles = 0;
  model.traverse((object: THREE.Object3D) => {
    const mesh = object as THREE.Mesh;
    if (!mesh.isMesh) return;
    const index = mesh.geometry.index;
    triangles += (index ? index.count : mesh.geometry.attributes.position.count) / 3;
  });
  return triangles;
}

function setOutlineWidth(): void {
  const thickness = Number(outline.value) / 10000;
  for (const material of allMaterials) {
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
  rim: THREE.Color;
  fx: FighterFx;
  facing: number;
}

function createFighter(source: THREE.Object3D, clips: THREE.AnimationClip[], x: number, timeline: FxTimeline): Fighter {
  const model = cloneSkinned(source);
  model.scale.setScalar(MODEL_SCALE);
  const rim = stageRim.clone();
  stylise(model, rim);
  const root = new THREE.Group();
  root.position.set(x, FEET_Y, 0);
  root.add(model);
  characterScene.add(root);
  const mixer = new THREE.AnimationMixer(model);
  const actions = new Map(clips.map((clip) => [clip.name, mixer.clipAction(clip)] as const));
  const fx = new FighterFx(model, particles, timeline);
  fxScene.add(fx.group);
  characterScene.add(fx.bladeLight);
  return { root, model, mixer, actions, rim, fx, facing: 1 };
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
  fighter.facing = mode === 'right' ? 1 : -1;
}

const lookAt = new THREE.Vector3(0, 2.6, 0);
function placeCamera(shake: number): void {
  const pitch = THREE.MathUtils.degToRad(Number(tilt.value));
  const yaw = THREE.MathUtils.degToRad(Number(orbit.value));
  const d = Number(distance.value) * Math.max(1, 1 / context.camera.aspect);
  const wobble = shake * shake * 0.6;
  context.camera.position.set(
    lookAt.x + Math.sin(yaw) * Math.cos(pitch) * d + (Math.random() - 0.5) * wobble,
    lookAt.y - Math.sin(pitch) * d + (Math.random() - 0.5) * wobble,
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
// Workshop-only handle for automated captures and debugging in the browser console.
(window as unknown as { vanguardWorkshop: unknown }).vanguardWorkshop = { fighters };
const clipStart = new Map<string, number>();
let fps = 24;
let frame = 0;
let previous = performance.now();
let time = 0;
let fpsFrames = 0;
let fpsStart = previous;
let summary = '';
const viewport = new THREE.Vector2();

function animate(now: number): void {
  const delta = Math.min(0.05, (now - previous) / 1000);
  previous = now;
  const running = !paused && document.visibilityState === 'visible';
  const scaled = running ? delta * Number(speed.value) / 100 : 0;
  if (running) time += delta;
  for (const fighter of fighters) if (fighter.root.visible) fighter.mixer.update(scaled);
  characterScene.updateMatrixWorld();
  const effects = effectsSelect.value === 'on';
  let shake = 0;
  context.renderer.getDrawingBufferSize(viewport);
  for (const fighter of fighters) {
    const visible = fighter.root.visible && effects;
    fighter.fx.setVisible(visible);
    const action = fighter.current;
    if (visible && action) {
      const name = action.getClip().name;
      const clipFrame = 1 + (action.time - (clipStart.get(name) ?? 0)) * fps;
      fighter.fx.update(scaled, name, clipFrame, fighter.facing, context.camera);
    }
    fighter.rim.copy(stageRim).lerp(FLASH_RIM, fighter.fx.rimFlash * 0.55);
    shake = Math.max(shake, fighter.fx.shake);
  }
  particles.update(scaled, context.camera, viewport.y);
  context.stageBackgroundModel.root.userData.gameTime = time;
  const well = context.gravityWell.material as THREE.ShaderMaterial;
  well.uniforms.uTime.value = time * 0.5;
  placeCamera(shake);
  const renderer = context.renderer;
  renderer.autoClear = true;
  renderer.render(context.scene, context.camera);
  renderer.autoClear = false;
  renderer.clearDepth();
  outlineEffect.render(characterScene, context.camera);
  renderer.render(fxScene, context.camera);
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
  const [gltf, timeline] = await Promise.all([
    new GLTFLoader().loadAsync(vanguardUrl),
    fetch(fxTimelineUrl).then((response) => response.json() as Promise<FxTimeline>),
    loadStageModelAssets(context.stageBackgroundModel),
  ]);
  selectStage();
  fps = timeline.fps;
  const clips: THREE.AnimationClip[] = gltf.animations;
  // Exported clip times start at their first frame; cue frames are counted from it.
  for (const clip of clips) clipStart.set(clip.name, clip.tracks[0]?.times[0] ?? 0);
  for (const clip of clips) clipSelect.add(new Option(clip.name.replace(/^VG_/, '').replace('_', ' '), clip.name));
  clipSelect.value = clips.some((clip) => clip.name === 'VG_idle') ? 'VG_idle' : clips[0].name;
  fighters.push(
    createFighter(gltf.scene, clips, -FIGHTER_X, timeline),
    createFighter(gltf.scene, clips, FIGHTER_X, timeline),
  );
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
  summary = `GLB / ${Math.round(countTriangles(gltf.scene)).toLocaleString()} triangles / ${clips.length} clips`;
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
  for (const material of allMaterials) material.dispose();
  bands.dispose();
  cleanupRender(context);
}, { once: true });
