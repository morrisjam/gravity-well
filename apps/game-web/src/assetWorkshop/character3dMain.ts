import * as THREE from 'three';
import { createScene, applyStageAtmospherePreset, resizeScene } from '../view/scene';
import { loadStageModelAssets } from '../view/stageModelRuntime';
import { DEFAULT_ASSET_MANIFEST } from '../view/assets/defaultManifest';
import { cleanupRender } from '../view/render';
import { ONLINE_ALPHA_STAGE_ATMOSPHERE_ID, STAGE_ATMOSPHERE_OPTIONS } from '../view/stageAtmosphere';
import { FighterAim } from '../view/fighter3d/aim';
import type { FighterOutcome } from '../view/fighter3d/outcomes';
import { FighterRig, RIGGED_MODEL_IDS, loadFighterAsset, type FacingMode, type FighterAsset } from '../view/fighter3d/fighterRig';
import { CLIP_FPS, type ClipFrame } from '../view/fighter3d/clipMapping';
import { DEFAULT_OUTLINE_THICKNESS } from '../view/fighter3d/toonMaterials';
import { FIGHTER_PALETTES, resolveFighterPalette, type FighterPalette } from '../view/fighter3d/palettes';
import { mergePrimitivesByMaterial, parseFighterGlb, type FighterTrackData } from '../view/fighter3d/fighterGlb';
import { CHARACTER_BY_ID, type CharacterId } from '../sim/characters';
import abyssalModelUrl from '../view/fighter3d/generated/abyssal-v1.glb?url';
import abyssalCuesUrl from '../view/fighter3d/generated/abyssal-v1.fx.json?url';

// Workshop for the rigged 3D fighters: the same rigs, cel materials, outlines and effects
// the match renderer uses, rendered in the game's own scene, with free clip playback.
// Clips are chosen by move ("launch"), so each fighter plays its own character's take.

const FIGHTER_X = 9;
const CROSSFADE_SECONDS = 0.15;

// Workshop-only: the Abyssal (art/source/blender/abyssal_model_v1.py) before it is wired
// into the runtime. It loads exactly as loadFighterAsset does, with one review colourway.
const WORKSHOP_MODELS: Record<string, { model: string; cues: string; palettes: readonly FighterPalette[] }> = {
  abyssal: {
    model: abyssalModelUrl,
    cues: abyssalCuesUrl,
    palettes: [{
      id: 'abyssal', label: 'Abyssal',
      armor: '#59636e', armorDark: '#2c323a', undersuit: '#141b1f', steel: '#aab3bb', steelDark: '#383f48',
      trim: '#a3b8b6', glow: '#2cf0b0', eye: '#62ffc6', energy: '#3df5c0', halo: '#12b88e', effect: '#2cf0b0',
    }],
  },
};
const MODEL_IDS = [...RIGGED_MODEL_IDS, ...Object.keys(WORKSHOP_MODELS)];
const PATH_INDEX = { translation: 0, rotation: 1, scale: 2 } as const;
const workshopAssets = new Map<string, Promise<FighterAsset>>();

function loadAsset(characterId: string): Promise<FighterAsset> {
  const urls = WORKSHOP_MODELS[characterId];
  if (!urls) return loadFighterAsset(characterId);
  let pending = workshopAssets.get(characterId);
  if (!pending) {
    pending = Promise.all([
      fetch(urls.model).then((response) => response.arrayBuffer()),
      fetch(urls.cues).then((response) => response.json() as Promise<FighterAsset['timeline']>),
    ]).then(([buffer, timeline]) => {
      const data = parseFighterGlb(buffer);
      data.primitives = mergePrimitivesByMaterial(data);
      const trackIndex = new Map<string, Map<number, FighterTrackData>>();
      for (const clip of data.clips.values()) {
        trackIndex.set(clip.name, new Map(clip.tracks.map((track) => [track.node * 3 + PATH_INDEX[track.path], track])));
      }
      return { characterId, data, timeline, trackIndex };
    });
    workshopAssets.set(characterId, pending);
  }
  return pending;
}

const palettesFor = (characterId: string): readonly FighterPalette[] => WORKSHOP_MODELS[characterId]?.palettes ?? FIGHTER_PALETTES[characterId] ?? [];
function paletteFor(characterId: string, index: number): FighterPalette {
  const local = WORKSHOP_MODELS[characterId]?.palettes;
  return local ? local[((Math.trunc(index) % local.length) + local.length) % local.length] : resolveFighterPalette(characterId, index);
}

const canvas = document.querySelector<HTMLCanvasElement>('#stage')!;
const status = document.querySelector<HTMLElement>('#status')!;
const clipSelect = document.querySelector<HTMLSelectElement>('#clip')!;
const speed = document.querySelector<HTMLInputElement>('#speed')!;
const speedValue = document.querySelector<HTMLOutputElement>('#speedValue')!;
const opponentSelect = document.querySelector<HTMLSelectElement>('#opponent')!;
const height = document.querySelector<HTMLInputElement>('#height')!;
const effectsSelect = document.querySelector<HTMLSelectElement>('#effects')!;
const outcomeSelect = document.querySelector<HTMLSelectElement>('#outcome')!;
const paletteSelects = [document.querySelector<HTMLSelectElement>('#paletteP1')!, document.querySelector<HTMLSelectElement>('#paletteP2')!];
const characterSelects = [document.querySelector<HTMLSelectElement>('#characterP1')!, document.querySelector<HTMLSelectElement>('#characterP2')!];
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
for (const select of characterSelects) {
  for (const id of MODEL_IDS) select.add(new Option(CHARACTER_BY_ID[id as CharacterId]?.displayName ?? id, id));
}
characterSelects[1].value = RIGGED_MODEL_IDS[1] ?? RIGGED_MODEL_IDS[0];

function fillPalettes(index: number): void {
  const select = paletteSelects[index];
  const keep = select.value || (index === 1 && characterSelects[0].value === characterSelects[1].value ? '1' : '0');
  const palettes = palettesFor(characterSelects[index].value);
  select.replaceChildren(...palettes.map((palette, n) => new Option(palette.label, String(n))));
  select.value = Number(keep) < palettes.length ? keep : '0';
}
fillPalettes(0);
fillPalettes(1);
outline.value = String(Math.round(DEFAULT_OUTLINE_THICKNESS * 10000));

interface WorkshopFighter {
  characterId: string;
  rig: FighterRig;
  /** Faces the other fighter, exactly as in a match. */
  aim: FighterAim;
  mode: FacingMode;
  glow: THREE.Color;
  /** Move name ("launch"); `clip` is this character's clip for it. */
  kind: string;
  clip: string;
  time: number;
  previous: ClipFrame | null;
  fade: number;
}

const fighters: WorkshopFighter[] = [];
// Workshop-only handle for automated captures and debugging in the browser console.
(window as unknown as { vanguardWorkshop: unknown }).vanguardWorkshop = { fighters };

function currentFrame(fighter: WorkshopFighter): ClipFrame {
  const frames = fighter.rig.clipFrames(fighter.clip);
  return { clip: fighter.clip, frame: 1 + ((fighter.time * CLIP_FPS) % Math.max(1, frames - 1)) };
}

/** Clip names drop their character prefix: VG_launch and DU_launch are both "launch". */
const kindOf = (clip: string): string => clip.replace(/^[A-Z]{2}_/, '');

function clipFor(rig: FighterRig, kind: string): string {
  return rig.clipNames.find((name) => kindOf(name) === kind) ?? rig.clipNames.find((name) => kindOf(name) === 'idle') ?? rig.clipNames[0];
}

function play(fighter: WorkshopFighter, kind: string): void {
  const clip = clipFor(fighter.rig, kind);
  fighter.kind = kind;
  if (clip === fighter.clip) return;
  fighter.previous = currentFrame(fighter);
  fighter.fade = 0;
  fighter.clip = clip;
  fighter.time = 0;
}

function applyPalette(index: number): void {
  const fighter = fighters[index];
  if (!fighter) return;
  const palette = paletteFor(fighter.characterId, Number(paletteSelects[index].value));
  fighter.rig.setPalette(palette);
  fighter.glow.set(palette.energy);
}

const lookAt = new THREE.Vector3(0, 3.2, 0);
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
outline.addEventListener('input', () => {
  for (const fighter of fighters) fighter.rig.materials.setOutlineThickness(Number(outline.value) / 10000);
});
paletteSelects.forEach((select, index) => select.addEventListener('change', () => applyPalette(index)));
const resize = (): void => resizeScene(context);
window.addEventListener('resize', resize);

let frame = 0;
let previous = performance.now();
let time = 0;
let fpsFrames = 0;
let fpsStart = previous;
let summary = '';
let firstFrame = true;

function animate(now: number): void {
  const delta = Math.min(0.05, (now - previous) / 1000);
  previous = now;
  const running = !paused && document.visibilityState === 'visible';
  const scaled = running ? delta * Number(speed.value) / 100 : 0;
  if (running) time += delta;
  const effects = effectsSelect.value === 'on';
  let shake = 0;
  // Height staggers the pair vertically so the aim (body roll and head lead) shows.
  const rise = Number(height.value) / 2;
  fighters.forEach((fighter, index) => fighter.rig.root.position.setY(index === 0 ? -rise : rise));
  for (const [index, fighter] of fighters.entries()) {
    if (!fighter.rig.root.visible) {
      fighter.rig.fx.setVisible(false);
      continue;
    }
    fighter.time += scaled;
    fighter.fade = Math.min(1, fighter.fade + scaled / CROSSFADE_SECONDS);
    if (fighter.fade >= 1) fighter.previous = null;
    const current = currentFrame(fighter);
    const self = fighter.rig.root.position;
    const other = fighters[1 - index].rig.root.position;
    fighter.aim.update(other.x - self.x, other.y - self.y, fighter.rig.thrustAngle(current.clip), firstFrame, scaled);
    const shown = fighter.aim.shown;
    fighter.rig.setFacing(shown.facing, fighter.mode, shown.yaw);
    fighter.rig.setRoll(shown.roll);
    fighter.rig.setHeadTurn(shown.headTurn);
    // The match's idle life (fighterRig.ts setDrift), each fighter on its own clock.
    fighter.rig.setDrift(1, time + index * 3.7);
    fighter.rig.pose(current, fighter.previous, fighter.fade);
    fighter.rig.fx.setVisible(effects);
    if (effects) fighter.rig.updateEffects(scaled, current, context.camera.position, fighter.glow);
    else fighter.rig.materials.updateLighting(0, fighter.glow, fighter.rig.fx.glowPosition, fighter.glow, 0);
    shake = Math.max(shake, fighter.rig.fx.shake);
  }
  firstFrame = false;
  context.stageBackgroundModel.root.userData.gameTime = time;
  context.stageVortex?.update(context, time, null);
  const well = context.gravityWell.material as THREE.ShaderMaterial;
  well.uniforms.uTime.value = time * 0.5;
  placeCamera(shake);
  context.renderer.render(context.scene, context.camera);
  fpsFrames += 1;
  if (now - fpsStart > 1000) {
    status.textContent = `${summary} / ${Math.round(fpsFrames * 1000 / (now - fpsStart))} fps`;
    fpsFrames = 0;
    fpsStart = now;
  }
  frame = requestAnimationFrame(animate);
}

/** Build (or rebuild, on a character change) one side's rig, keeping its place and clip. */
async function buildFighter(index: number): Promise<void> {
  const characterId = characterSelects[index].value;
  const asset = await loadAsset(characterId);
  const palette = paletteFor(characterId, Number(paletteSelects[index].value));
  const rig = new FighterRig(asset, palette);
  rig.root.position.set(index === 0 ? -FIGHTER_X : FIGHTER_X, 0, 0);
  rig.materials.setOutlineThickness(Number(outline.value) / 10000);
  context.scene.add(rig.root, rig.fx.group);
  const old = fighters[index];
  const kind = old?.kind ?? 'idle';
  if (old) {
    rig.root.visible = old.rig.root.visible;
    old.rig.dispose();
  }
  fighters[index] = {
    characterId, rig, aim: old?.aim ?? new FighterAim(index === 0 ? 1 : -1), mode: old?.mode ?? 'mirror',
    glow: new THREE.Color(palette.energy), kind, clip: clipFor(rig, kind), time: 0, previous: null, fade: 1,
  };
}

async function start(): Promise<void> {
  const [assets] = await Promise.all([Promise.all(MODEL_IDS.map((id) => loadAsset(id))), loadStageModelAssets(context.stageBackgroundModel)]);
  selectStage();
  await buildFighter(0);
  await buildFighter(1);
  // Every model's moves, so a character's own clips (the Abyssal's reel) are listed too.
  const kinds = [...new Set(assets.flatMap((asset) => [...asset.data.clips.keys()].map(kindOf)))].sort();
  for (const kind of kinds) clipSelect.add(new Option(kind.replace('_', ' '), kind));
  clipSelect.value = 'idle';
  characterSelects.forEach((select, index) => select.addEventListener('change', () => {
    fillPalettes(index);
    void buildFighter(index).then(applyOpponent);
  }));
  function applyOpponent(): void {
    const mode = opponentSelect.value;
    fighters[1].rig.root.visible = mode !== 'none';
    if (mode !== 'none') fighters[1].mode = mode as FacingMode;
  }
  const applyClip = (): void => { for (const fighter of fighters) play(fighter, clipSelect.value); };
  // P1 fires the chosen outcome and P2 its other side, as a match would.
  const counterpart: Record<string, FighterOutcome | null> = {
    launch_hit: 'launched', clash: 'clash', dunk_hit: 'dunked', launch_break: null, parried: 'got_parried', round_won: 'round_lost',
  };
  outcomeSelect.addEventListener('change', () => {
    const kind = outcomeSelect.value as FighterOutcome;
    outcomeSelect.value = '';
    if (!kind) return;
    const [p1, p2] = fighters.map((fighter) => fighter.rig.centre(new THREE.Vector3()));
    fighters[0].rig.fx.outcome(kind, p1, p2);
    const other = counterpart[kind];
    if (other && fighters[1].rig.root.visible) fighters[1].rig.fx.outcome(other, p2, p1);
  });
  applyOpponent();
  opponentSelect.addEventListener('change', applyOpponent);
  clipSelect.addEventListener('change', applyClip);
  summary = `${fighters.map((fighter) => fighter.characterId).join(' v ')} / ${kinds.length} clips / 6 palettes`;
  status.textContent = summary;
  frame = requestAnimationFrame(animate);
}

start().catch((error: unknown) => {
  status.textContent = `Model failed: ${error instanceof Error ? error.message : String(error)}`;
});

window.addEventListener('beforeunload', () => {
  cancelAnimationFrame(frame);
  window.removeEventListener('resize', resize);
  for (const fighter of fighters) fighter.rig.dispose();
  cleanupRender(context);
}, { once: true });
