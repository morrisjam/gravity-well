import * as THREE from 'three';
import { DEFAULT_FX_STYLE, FighterFx, type FxStyle, type FxTimeline } from './fighterFx';
import { FighterMaterials, createAfterimageMaterial, isOutlined, type FighterShading } from './toonMaterials';
import type { FighterPalette } from './palettes';
import { CLIP_FPS, type ClipFrame } from './clipMapping';
import { orbitModelTurn, type BodyDirection } from './aim';
import { prepareFighterGeometry, parseFighterGlb, type FighterClipData, type FighterTrackData, type TrackPath } from './fighterGlb';
import vanguardModelUrl from './generated/vanguard-v2.glb?url';
import vanguardCuesUrl from './generated/vanguard-v2.fx.json?url';
import duelistModelUrl from './generated/duelist-v1.glb?url';
import duelistCuesUrl from './generated/duelist-v1.fx.json?url';
import abyssalModelUrl from './generated/abyssal-v1.glb?url';
import abyssalCuesUrl from './generated/abyssal-v1.fx.json?url';
import voidSeerModelUrl from './generated/void-seer-v1.glb?url';
import voidSeerCuesUrl from './generated/void-seer-v1.fx.json?url';
import bellModelUrl from './generated/bell-v1.glb?url';
import bellCuesUrl from './generated/bell-v1.fx.json?url';

// A rigged fighter instance: its own node hierarchy over shared geometry, cel materials
// with outline shells, poses sampled straight from the baked clips, and its effects.

/** The Blender model is 1.9 m tall, so about 7 world units: a fifth up on the sprites' 6. */
export const FIGHTER_MODEL_SCALE = 3.72;
/** Effects were sized for a 3.1 scale model; they grow with it. */
const FX_SIZE = FIGHTER_MODEL_SCALE / 3.1;
const FEET_OFFSET_Y = -0.3;
/** Fighters roll about their middle (in model metres above the feet), not their feet. */
const AIM_PIVOT_METRES = 1.0;
/** World height of the body's centre above the fighter's position. */
export const FIGHTER_CENTRE_HEIGHT = AIM_PIVOT_METRES * FIGHTER_MODEL_SCALE + FEET_OFFSET_Y;
type BoneList<T extends readonly unknown[]> = ReadonlyArray<readonly [string, ...T]>;
/**
 * Head turns split between the neck and head, and stop where a neck would. The Abyssal
 * has no neck: it turns its whole body toward the opponent and the eye cluster with it.
 */
const HUMANOID_LOOK_BONES: BoneList<[number]> = [['neck', 0.4], ['head', 0.6]];
const LOOK_BONES: Readonly<Record<string, BoneList<[number]>>> = {
  abyssal: [['body', 0.7], ['eyes', 0.3]],
  // The Bell's eye turns a little in its socket; the bell itself hangs from its crown.
  bell: [['eye', 0.35]],
};
export const HEAD_TURN_LIMIT = THREE.MathUtils.degToRad(50);
/** Same three-quarter turn the sprites were drawn in: facing right, chest toward camera. */
const FACING_DEGREES = 62;
/** The model's turn from facing the camera when side-on, for Orbit aiming (aim.ts). */
export const FIGHTER_SIDE_TURN = THREE.MathUtils.degToRad(FACING_DEGREES);
/**
 * Secondary motion (see sway.ts): degrees each bone turns about the view axis, toward the
 * facing positive, per unit of movement intent along the facing, and per unit rising and
 * falling. Moving forward the body bends in and legs, feet and the free arm trail;
 * climbing the legs hang straight, diving they tuck; wings sweep back.
 */
const HUMANOID_SWAY_BONES: BoneList<[number, number, number]> = [
  ['spine', -4, 0, 0], ['chest', -5, 2, 0],
  ['thigh.L', -10, -5, 9], ['thigh.R', -12, -6, 11],
  ['shin.L', -5, 5, -14], ['shin.R', -6, 6, -16],
  ['foot.L', -8, -6, 4], ['foot.R', -8, -6, 4],
  ['upper_arm.L', -9, -4, 6], ['upper_arm.R', -9, -4, 6],
  ['wing_root', 8, 4, -6], ['wing_root.L', 8, 4, -6], ['wing_root.R', 8, 4, -6],
];
/**
 * The Abyssal streamlines: moving forward its six tentacles and the whip roots trail back
 * and the fins sweep; rising they trail down, diving up.
 */
const ABYSSAL_SWAY_BONES: BoneList<[number, number, number]> = [
  ...[1, 2, 3, 4, 5, 6].map((k) => [`tentacle_${k}_1`, -10, 6, -6] as const),
  ['whip.L_1', -6, 3, -3], ['whip.R_1', -6, 3, -3],
  ['fin.L', 6, 0, 0], ['fin.R', 6, 0, 0],
  ['mantle_2', -2, 0, 0], ['mantle_3', -2, 0, 0],
];
/**
 * The Void Seer moves like the humanoids, with its two pairs of fin-vanes sweeping back and
 * its tail trailing, rising and falling against the climb.
 */
const VOID_SEER_SWAY_BONES: BoneList<[number, number, number]> = [
  ...HUMANOID_SWAY_BONES.filter(([name]) => !name.startsWith('wing_root')),
  ['fin_upper_1.L', 8, 4, -6], ['fin_upper_1.R', 8, 4, -6],
  ['fin_lower_1.L', 6, 3, -4], ['fin_lower_1.R', 6, 3, -4],
  ['tail_1', -6, 4, -6], ['tail_3', -5, 4, -5], ['tail_5', -4, 3, -4],
];
/** The Bell's underside trails: the clapper spine, the cables and the censers on their chains. */
const BELL_SWAY_BONES: BoneList<[number, number, number]> = [
  ['spine_2', -5, 4, -4],
  ...[1, 2, 3, 4].map((k) => [`cable_${k}_1`, -8, 5, -5] as const),
  ...['L', 'C', 'R'].map((side) => [`chain_${side}_1`, -10, 6, -6] as const),
];
const SWAY_BONES: Readonly<Record<string, BoneList<[number, number, number]>>> = { abyssal: ABYSSAL_SWAY_BONES, void_seer: VOID_SEER_SWAY_BONES, bell: BELL_SWAY_BONES };
/** Bones that hold a weapon stay out of the sway, by character. */
const SWAY_EXCLUDED: Readonly<Record<string, readonly string[]>> = { vanguard: ['upper_arm.R'], void_seer: ['upper_arm.R'] };
/**
 * Idle life on top of the clip (see setDrift): each bone drifts about the view axis by up
 * to the given degrees, at its own rate in cycles per second and phase in turns, so a
 * hovering fighter breathes, its free arm floats and its legs hang loose out of step.
 */
const HUMANOID_DRIFT_BONES: BoneList<[number, number, number]> = [
  ['spine', 1.2, 0.31, 0], ['chest', 1.6, 0.31, 0.12], ['neck', 1.6, 0.26, 0.4], ['head', 2.2, 0.22, 0.62],
  ['upper_arm.L', 4, 0.41, 0.2], ['forearm.L', 7, 0.41, 0.36], ['hand.L', 8, 0.53, 0.5],
  ['upper_arm.R', 4, 0.37, 0.7], ['forearm.R', 7, 0.37, 0.86], ['hand.R', 8, 0.49, 0.1],
  ['thigh.L', 6, 0.27, 0], ['shin.L', 10, 0.27, 0.2], ['foot.L', 9, 0.27, 0.36],
  ['thigh.R', 6, 0.33, 0.55], ['shin.R', 10, 0.33, 0.75], ['foot.R', 9, 0.33, 0.9],
  ['wing_root', 2.5, 0.24, 0.3], ['wing_root.L', 3.5, 0.24, 0.3], ['wing_root.R', 3.5, 0.26, 0.8],
  ['wing_fore.L', 4, 0.24, 0.45], ['wing_fore.R', 4, 0.26, 0.95],
];
/**
 * The Abyssal hovers like something underwater: the mantle breathes, the fins scull, the
 * tentacles undulate in a wave round the crown (each a little later than the last, more
 * toward the tips), and the free whip's club sways.
 */
const ABYSSAL_DRIFT_BONES: BoneList<[number, number, number]> = [
  ['mantle_2', 1.2, 0.28, 0], ['mantle_3', 1.5, 0.28, 0.1],
  ['fin.L', 5, 0.36, 0.2], ['fin.R', 5, 0.36, 0.7],
  ...[1, 2, 3, 4, 5, 6].flatMap((k) => [2, 3, 4].map((j) => [`tentacle_${k}_${j}`, 2 + j * 1.5, 0.3 + k * 0.015, k / 6 + (j - 2) * 0.12] as const)),
  ['whip.L_6', 3, 0.33, 0.25], ['whip.L_7', 3, 0.33, 0.4], ['whip.L_8', 3, 0.33, 0.55], ['club.L', 3, 0.33, 0.7],
];
/**
 * The Void Seer hovers coiled: the humanoid breath, the vanes feathering out of step with
 * each other, and the tail swaying in a slow wave down its length.
 */
const VOID_SEER_DRIFT_BONES: BoneList<[number, number, number]> = [
  ...HUMANOID_DRIFT_BONES.filter(([name]) => !name.startsWith('wing_')),
  ['fin_upper_1.L', 3, 0.24, 0.3], ['fin_upper_2.L', 3.5, 0.24, 0.42], ['fin_upper_1.R', 3, 0.26, 0.8], ['fin_upper_2.R', 3.5, 0.26, 0.92],
  ['fin_lower_1.L', 2.5, 0.29, 0.1], ['fin_lower_1.R', 2.5, 0.31, 0.6],
  ...[2, 3, 4, 5, 6, 7, 8].map((k) => [`tail_${k}`, 1.5 + k * 0.6, 0.27, k * 0.09] as const),
];
/** The Bell's censers swing out of step on their chains, and the clapper sways. */
const BELL_DRIFT_BONES: BoneList<[number, number, number]> = [
  ['chain_L_1', 4, 0.31, 0], ['chain_C_1', 3, 0.27, 0.35], ['chain_R_1', 4, 0.33, 0.7],
  ['spine_3', 1.5, 0.22, 0.2], ['spine_5', 2, 0.22, 0.4],
  ...[1, 2, 3, 4].map((k) => [`cable_${k}_2`, 3, 0.25 + k * 0.02, k * 0.25] as const),
];
const DRIFT_BONES: Readonly<Record<string, BoneList<[number, number, number]>>> = { abyssal: ABYSSAL_DRIFT_BONES, void_seer: VOID_SEER_DRIFT_BONES, bell: BELL_DRIFT_BONES };
/**
 * Bones that turn steadily about their own length, in turns a second, replacing the clip's
 * turn so the orbit never snaps between clips: the Bell's halo carries its four shards
 * round once every 48 clip frames, as its hover loops were baked.
 */
const SPIN_BONES: Readonly<Record<string, BoneList<[number]>>> = { bell: [['halo', CLIP_FPS / 48]] };
const SPIN_AXIS = new THREE.Vector3(0, 1, 0);
/**
 * Bones kept out of the drift, by character: Vanguard's lance arm holds its line, and the
 * Abyssal's right whip, whose club carries its strikes (fx_lance_tip), and the Void Seer's
 * talon arm.
 */
const DRIFT_EXCLUDED: Readonly<Record<string, readonly string[]>> = {
  vanguard: ['upper_arm.R', 'forearm.R', 'hand.R'],
  abyssal: ['whip.R_1', 'whip.R_2', 'whip.R_3', 'whip.R_4', 'whip.R_5', 'whip.R_6', 'whip.R_7', 'whip.R_8', 'club.R'],
  void_seer: ['upper_arm.R', 'forearm.R', 'hand.R'],
};
/**
 * Degrees each fighter leans head toward the camera and feet down into the well, so it
 * reads as a body in the cone rather than a flat 2D sprite. It is about the body's own
 * side axis, inside its roll, so it holds whichever way the fighter points; the vortex
 * camera pitches 18 degrees, which this first has to undo. The Duelist's hunch already
 * carries some of it, and the Abyssal's idle already tilts its mantle up 18 degrees. The
 * Void Seer's coiled crouch and back-swept helm sit between Vanguard and the Hollow.
 */
const WELL_LEAN_DEGREES: Readonly<Record<string, number>> = { vanguard: 32, duelist: 26, abyssal: 22, void_seer: 28, bell: 20 };
/**
 * Orbit orientation (aim.ts) stands fighters up in the camera's frame instead, so there is
 * no pitch to undo: degrees each one's up tips toward the viewer. More than the well lean
 * leaves once the vortex camera's pitch is undone, for a view from a little above, with the
 * same differences between characters.
 */
const ORBIT_ELEVATION_DEGREES: Readonly<Record<string, number>> = { vanguard: 25, duelist: 19, abyssal: 15, void_seer: 21, bell: 12 };
// Keep the authored lean within 35 degrees of the screen plane.
// A completely end-on pose gets the full counter-tilt.
const PROFILE_DEPTH = Math.sin(THREE.MathUtils.degToRad(35));
const PROFILE_TILT = THREE.MathUtils.degToRad(66);
const PROFILE_TILT_RATE = 4.5 * Math.PI;
/** The Void Step's afterimage: how long it takes to fade, and how bright it starts. */
const AFTERIMAGE_SECONDS = 0.32;
const AFTERIMAGE_OPACITY = 0.7;
const SIDE_AXIS = new THREE.Vector3(1, 0, 0);
const FLASH_COLOUR = new THREE.Color('#ffb020');
const VIEW_AXIS = new THREE.Vector3(0, 0, 1);
const PATH_INDEX: Record<TrackPath, number> = { translation: 0, rotation: 1, scale: 2 };

const MODEL_URLS: Record<string, { model: string; cues: string }> = {
  vanguard: { model: vanguardModelUrl, cues: vanguardCuesUrl },
  duelist: { model: duelistModelUrl, cues: duelistCuesUrl },
  abyssal: { model: abyssalModelUrl, cues: abyssalCuesUrl },
  void_seer: { model: voidSeerModelUrl, cues: voidSeerCuesUrl },
  bell: { model: bellModelUrl, cues: bellCuesUrl },
};

/** Characters with a rigged model, in roster order. */
export const RIGGED_MODEL_IDS: readonly string[] = Object.keys(MODEL_URLS);

/** Effect styles by character: the Hollow (Duelist) burns and sheds ash; the Abyssal inks; the Void Seer's are clean energy, like Vanguard's. */
const FX_STYLES: Readonly<Record<string, FxStyle>> = {
  duelist: { guard: 'ember', ash: true },
  abyssal: { guard: 'hex', ash: false, ink: true },
};

export interface FighterAsset {
  characterId: string;
  data: ReturnType<typeof prepareFighterGeometry>;
  timeline: FxTimeline;
  /** Per clip: track lookup by node * 3 + path, for blending two clips. */
  trackIndex: Map<string, Map<number, FighterTrackData>>;
}

const assets = new Map<string, Promise<FighterAsset>>();

export function loadFighterAsset(characterId: string): Promise<FighterAsset> {
  const urls = MODEL_URLS[characterId];
  if (!urls) return Promise.reject(new Error(`No rigged model for ${characterId}`));
  let pending = assets.get(characterId);
  if (!pending) {
    pending = Promise.all([
      fetch(urls.model).then((response) => response.arrayBuffer()),
      fetch(urls.cues).then((response) => response.json() as Promise<FxTimeline>),
    ]).then(([buffer, timeline]) => {
      const data = prepareFighterGeometry(parseFighterGlb(buffer));
      const trackIndex = new Map<string, Map<number, FighterTrackData>>();
      for (const clip of data.clips.values()) {
        trackIndex.set(clip.name, new Map(clip.tracks.map((track) => [track.node * 3 + PATH_INDEX[track.path], track])));
      }
      return { characterId, data, timeline, trackIndex };
    });
    pending.catch(() => assets.delete(characterId));
    assets.set(characterId, pending);
  }
  return pending;
}

const sampled = { v: new THREE.Vector3(), q: new THREE.Quaternion(), v2: new THREE.Vector3(), q2: new THREE.Quaternion() };

/** Sample a track at `time` into `vector` (translation/scale) or `quaternion` (rotation). */
function sampleTrack(track: FighterTrackData, time: number, vector: THREE.Vector3, quaternion: THREE.Quaternion): void {
  const { times, values } = track;
  let i = 0;
  if (time >= times[times.length - 1]) i = times.length - 1;
  else if (time > times[0]) {
    let low = 0;
    let high = times.length - 1;
    while (high - low > 1) {
      const mid = (low + high) >> 1;
      if (times[mid] <= time) low = mid;
      else high = mid;
    }
    i = low;
  }
  const j = Math.min(i + 1, times.length - 1);
  const alpha = j === i ? 0 : (time - times[i]) / (times[j] - times[i]);
  if (track.path === 'rotation') {
    quaternion.fromArray(values, i * 4);
    sampled.q2.fromArray(values, j * 4);
    quaternion.slerp(sampled.q2, Math.min(1, Math.max(0, alpha)));
  } else {
    vector.fromArray(values, i * 3);
    sampled.v2.fromArray(values, j * 3);
    vector.lerp(sampled.v2, Math.min(1, Math.max(0, alpha)));
  }
}

// Local joint rotations in degrees layered over the baked clip for match presentations.
export type Gesture = readonly (readonly [bone: string, x: number, y?: number, z?: number])[];

export type FacingMode = 'mirror' | 'turn';

export class FighterRig {
  /** Position and scale this from outside; facing lives on an inner group. */
  readonly root = new THREE.Group();
  readonly materials: FighterMaterials;
  readonly fx: FighterFx;
  /** Arena-plane unit vectors of the fighter's facing and head after mirroring and roll. */
  readonly forward = new THREE.Vector3(1, 0, 0);
  readonly up = new THREE.Vector3(0, 1, 0);
  private turnLag = 0;
  private readonly turnBones: { node: THREE.Object3D; rest: THREE.Quaternion; angle: number; spread: boolean }[] = [];
  private readonly aimGroup = new THREE.Group();
  private readonly facingGroup = new THREE.Group();
  private readonly model = new THREE.Group();
  private readonly head: THREE.Object3D | undefined;
  private readonly hips: THREE.Object3D | undefined;
  private readonly nodes: THREE.Object3D[];
  private readonly boneMatrices: THREE.Matrix4[];
  private readonly lastPose: THREE.Quaternion[];
  private readonly skinSpace: THREE.Object3D;
  private readonly temp = new THREE.Matrix4();
  /** Per attack clip: the lance's angle at impact, measured from the facing direction. */
  private readonly thrustAngles = new Map<string, number>();
  /** The same in 3D, side-on and unmirrored, for Orbit aiming. */
  private readonly thrustDirections = new Map<string, BodyDirection>();
  private facingSign = 1;
  /** Tip out of the arena plane, about an axis in it, applied over the roll. */
  private readonly tiltAxis = new THREE.Vector3(1, 0, 0);
  private tilt = 0;
  private readonly rollTurn = new THREE.Quaternion();
  private readonly leanTurn = new THREE.Quaternion();
  /** Head toward the camera, feet into the well (WELL_LEAN_DEGREES). */
  private readonly lean: number;
  /** Orbit's tip toward the viewer (ORBIT_ELEVATION_DEGREES), and its frame while in use. */
  readonly orbitElevation: number;
  private orbit: { pitch: number; yaw: number; through: number } | null = null;
  private readonly orbitPitch = new THREE.Quaternion();
  /** -1 when a 'turn' facing points the model left by yaw, flipping its body-relative turns. */
  private turnSign = 1;
  private roll = 0;
  private headTurn = 0;
  private readonly lookBones: { node: THREE.Object3D; rest: THREE.Quaternion; share: number }[];
  private readonly swayBones: { node: THREE.Object3D; rest: THREE.Quaternion; along: number; rise: number; fall: number }[];
  private readonly driftBones: { node: THREE.Object3D; rest: THREE.Quaternion; swing: number; rate: number; phase: number }[];
  private readonly spinBones: { node: THREE.Object3D; rest: THREE.Quaternion; rate: number }[];
  /** Idle drift: how much (0..1) and the time it runs on, from setDrift. */
  private driftAmount = 0;
  private driftTime = 0;
  /** Movement intent along the facing and up the body, from setSway. */
  private swayAlong = 0;
  private swayRise = 0;
  /** Directional movement loops blended over the clip, from setMoveLayers. */
  private readonly moveLayers: { clip: FighterClipData; time: number; weight: number }[] = [];
  /**
   * The Void Step's afterimage (setCloaked, leaveAfterimage): the last pose seen before the
   * fighter vanished, and the ghost left holding it, built on first use.
   */
  private readonly lastSeen = { skin: new THREE.Matrix4(), bones: [] as THREE.Matrix4[], valid: false };
  private afterimage: { group: THREE.Group; material: THREE.ShaderMaterial; age: number } | null = null;
  private cloaked = false;
  private readonly lookAxis = { relative: new THREE.Matrix4(), rotation: new THREE.Quaternion(), axis: new THREE.Vector3(), turn: new THREE.Quaternion(), scale: new THREE.Vector3(), position: new THREE.Vector3() };

  constructor(private readonly asset: FighterAsset, palette: FighterPalette,
    { detail = 'combat', shading }: { detail?: 'combat' | 'close'; shading?: FighterShading } = {}) {
    const { data } = asset;
    this.root.name = 'rigged-fighter';
    this.model.scale.setScalar(FIGHTER_MODEL_SCALE);
    this.model.position.y = FEET_OFFSET_Y;
    this.nodes = data.nodes.map((node) => {
      const object = new THREE.Group();
      object.name = node.name;
      object.position.copy(node.translation);
      object.quaternion.copy(node.rotation);
      object.scale.copy(node.scale);
      return object;
    });
    data.nodes.forEach((node, index) => (node.parent >= 0 ? this.nodes[node.parent] : this.model).add(this.nodes[index]));
    this.boneMatrices = data.joints.map(() => new THREE.Matrix4());
    this.lastPose = this.nodes.map(node => node.quaternion.clone());
    this.lookBones = (LOOK_BONES[asset.characterId] ?? HUMANOID_LOOK_BONES).flatMap(([name, share]) => {
      const index = data.nodes.findIndex((node) => node.name === name);
      return index < 0 ? [] : [{ node: this.nodes[index], rest: data.nodes[index].rotation.clone(), share }];
    });
    const excluded = new Set(SWAY_EXCLUDED[asset.characterId] ?? []);
    this.swayBones = (SWAY_BONES[asset.characterId] ?? HUMANOID_SWAY_BONES).flatMap(([name, along, rise, fall]) => {
      const index = excluded.has(name) ? -1 : data.nodes.findIndex((node) => node.name === name);
      const toRadians = THREE.MathUtils.degToRad;
      return index < 0 ? [] : [{ node: this.nodes[index], rest: data.nodes[index].rotation.clone(), along: toRadians(along), rise: toRadians(rise), fall: toRadians(fall) }];
    });
    const driftExcluded = new Set(DRIFT_EXCLUDED[asset.characterId] ?? []);
    this.driftBones = (DRIFT_BONES[asset.characterId] ?? HUMANOID_DRIFT_BONES).flatMap(([name, swing, rate, phase]) => {
      const index = driftExcluded.has(name) ? -1 : data.nodes.findIndex((node) => node.name === name);
      return index < 0 ? [] : [{ node: this.nodes[index], rest: data.nodes[index].rotation.clone(), swing: THREE.MathUtils.degToRad(swing), rate, phase }];
    });
    this.spinBones = (SPIN_BONES[asset.characterId] ?? []).flatMap(([name, rate]) => {
      const index = data.nodes.findIndex((node) => node.name === name);
      return index < 0 ? [] : [{ node: this.nodes[index], rest: data.nodes[index].rotation.clone(), rate }];
    });
    this.lean = THREE.MathUtils.degToRad(WELL_LEAN_DEGREES[asset.characterId] ?? 0);
    this.orbitElevation = THREE.MathUtils.degToRad(ORBIT_ELEVATION_DEGREES[asset.characterId] ?? 20);
    this.materials = new FighterMaterials(palette, this.boneMatrices, shading);
    // Skinned primitives sit on sibling nodes under the armature with no transform of
    // their own, so one skinning palette, in that space, serves them all.
    this.skinSpace = this.nodes[data.primitives[0]?.node ?? 0];
    const parts = detail === 'close' ? data.primitives.concat(data.closePrimitives) : data.primitives;
    for (const primitive of parts) {
      const material = this.materials.get(primitive.material);
      if (!material) continue;
      const mesh = new THREE.Mesh(primitive.geometry, material);
      mesh.frustumCulled = false; // animated bounds outgrow the bind pose
      this.nodes[primitive.node].add(mesh);
      if (isOutlined(primitive.material)) {
        // Ink line: a back-face shell sharing the primitive's geometry.
        const shell = new THREE.Mesh(primitive.geometry, this.materials.outline);
        shell.frustumCulled = false;
        this.nodes[primitive.node].add(shell);
      }
    }
    this.facingGroup.add(this.model);
    this.head = this.model.getObjectByName('head');
    this.hips = this.model.getObjectByName('hips');
    this.facingGroup.position.y = -FIGHTER_CENTRE_HEIGHT;
    this.aimGroup.add(this.facingGroup);
    this.aimGroup.position.y = FIGHTER_CENTRE_HEIGHT;
    this.root.add(this.aimGroup);
    // The feet and tail trail the chest in a turn. The counter-rotation
    // at the spine leaves the upper body on the authored attack line.
    for (const [name, angle, spread] of [['hips', -28, false], ['spine', 28, false], ['tail_1', -18, false],
      ['wing_root.L', -32, true], ['wing_root.R', 32, true]] as const) {
      const node = this.model.getObjectByName(name);
      if (node) this.turnBones.push({ node, rest: node.quaternion.clone(), angle: THREE.MathUtils.degToRad(angle), spread });
    }
    this.fx = new FighterFx(this.model, asset.timeline, palette, FX_SIZE, FX_STYLES[asset.characterId] ?? DEFAULT_FX_STYLE);
    this.setFacing(1);
    this.measureThrusts();
  }

  /** Pose each attack at its impact cue, unmirrored and unrolled, and record the lance angle. */
  private measureThrusts(): void {
    const tip = this.model.getObjectByName('fx_lance_tip');
    const butt = this.model.getObjectByName('fx_lance_butt');
    const tipAt = new THREE.Vector3();
    const buttAt = new THREE.Vector3();
    for (const [clip, cues] of tip && butt ? Object.entries(this.asset.timeline.clips) : []) {
      const impact = cues.find((cue) => cue.type === 'impact')?.frame;
      if (impact === undefined || !cues.some((cue) => cue.type === 'thrust') || !this.asset.data.clips.has(clip)) continue;
      this.pose({ clip, frame: impact });
      this.root.worldToLocal(tip!.getWorldPosition(tipAt));
      this.root.worldToLocal(butt!.getWorldPosition(buttAt));
      this.thrustAngles.set(clip, Math.atan2(tipAt.y - buttAt.y, tipAt.x - buttAt.x));
      const { x, y, z } = tipAt.sub(buttAt).normalize();
      this.thrustDirections.set(clip, { x, y, z });
    }
    // A projectile special aims its shot: the line from the heart to the shard as it leaves.
    const shard = this.model.getObjectByName('fx_shard_launch');
    const heart = this.model.getObjectByName('fx_chest');
    if (!shard || !heart) return;
    for (const [clip, cues] of Object.entries(this.asset.timeline.clips)) {
      const fired = cues.find((cue) => cue.type === 'shard')?.frame;
      if (fired === undefined || !this.asset.data.clips.has(clip)) continue;
      this.pose({ clip, frame: fired });
      this.root.worldToLocal(shard.getWorldPosition(tipAt));
      this.root.worldToLocal(heart.getWorldPosition(buttAt));
      this.thrustAngles.set(clip, Math.atan2(tipAt.y - buttAt.y, tipAt.x - buttAt.x));
      const { x, y, z } = tipAt.sub(buttAt).normalize();
      this.thrustDirections.set(clip, { x, y, z });
    }
  }

  /** Scale the model and its effects together about the body centre. */
  setViewScale(scale: number): void {
    this.aimGroup.scale.setScalar(scale);
    this.fx.viewScale = scale;
  }

  /** After posing, open up a turn that would hide the torso behind the head.
   * Use the posed spine, since a glide and an upright hover can have the same
   * yaw. Rotate the whole rig and its sockets about the existing body pivot. */
  limitForeshortening(previous: number, share: number, dt?: number): number {
    if (!this.orbit || !this.head || !this.hips) return 0;
    const { position, axis, turn } = this.lookAxis;
    const spine = position.setFromMatrixPosition(this.head.matrixWorld)
      .sub(axis.setFromMatrixPosition(this.hips.matrixWorld))
      .transformDirection(this.temp.copy(this.root.matrixWorld).invert());
    const depth = spine.dot(axis.copy(VIEW_AXIS).applyQuaternion(this.orbitPitch));
    const weight = Math.max(0, Math.abs(depth) - PROFILE_DEPTH) / (1 - PROFILE_DEPTH);
    if (!weight && !previous) return 0;
    // Avoid tipping a head-down pose further into the camera.
    const upright = spine.dot(axis.set(0, 1, 0).applyQuaternion(this.rollTurn).applyQuaternion(this.orbitPitch));
    const target = -Math.sign(depth) * PROFILE_TILT * weight * share * THREE.MathUtils.smoothstep(upright, -0.6, 0);
    const step = dt === undefined ? Math.PI : PROFILE_TILT_RATE * dt;
    const tilt = THREE.MathUtils.clamp(target, previous - step, previous + step);
    axis.copy(SIDE_AXIS).applyQuaternion(this.rollTurn).applyQuaternion(this.orbitPitch);
    this.aimGroup.quaternion.premultiply(turn.setFromAxisAngle(axis, tilt));
    return tilt;
  }

  /** World position of the body's centre, the point the fighter rolls about. */
  centre(target: THREE.Vector3): THREE.Vector3 {
    return this.aimGroup.getWorldPosition(target);
  }

  /** The lance's thrust angle for an attack clip, or undefined for any other clip. */
  thrustAngle(clip: string): number | undefined {
    return this.thrustAngles.get(clip);
  }

  /** The lance's thrust direction for an attack clip, side-on and unmirrored, or undefined. */
  thrustDirection(clip: string): BodyDirection | undefined {
    return this.thrustDirections.get(clip);
  }

  get clipNames(): string[] {
    return [...this.asset.data.clips.keys()];
  }

  clipFrames(name: string): number {
    const clip = this.asset.data.clips.get(name);
    return clip ? 1 + Math.round((clip.end - clip.start) * CLIP_FPS) : 1;
  }

  /**
   * `yaw` scales the three-quarter turn, from 1 (side-on) to 0 (facing the camera), for
   * turning round (see FighterAim.shown).
   */
  setFacing(facing: number, mode: FacingMode = 'mirror', yaw = 1): void {
    // Mirroring keeps the wing on the far side like the flipped sprites; turning shows
    // the true other side, with the wing toward the camera.
    const left = facing < 0;
    this.model.rotation.y = this.orbit
      ? (left && mode === 'turn' ? -1 : 1) * orbitModelTurn(FIGHTER_SIDE_TURN, this.orbit.yaw, yaw, this.orbit.through)
      : THREE.MathUtils.degToRad((left && mode === 'turn' ? -FACING_DEGREES : FACING_DEGREES) * yaw);
    this.facingGroup.scale.set(left && mode === 'mirror' ? -1 : 1, 1, 1);
    this.facingSign = left ? -1 : 1;
    this.turnSign = left && mode === 'turn' ? -1 : 1;
    this.updateAim();
  }

  /**
   * Directional movement loops to blend over the clip on the next pose (clipMapping.ts
   * moveLayers); their weights sum to at most 1, the clip keeping the rest.
   */
  setMoveLayers(layers: ReadonlyArray<{ clip: string; frame: number; weight: number }>): void {
    this.moveLayers.length = 0;
    for (const layer of layers) {
      const clip = this.asset.data.clips.get(layer.clip);
      if (clip && layer.weight > 0) this.moveLayers.push({ clip, time: this.clipTime(clip, layer.frame), weight: layer.weight });
    }
  }

  /**
   * Secondary motion on top of the clip: `along` is movement intent along the facing
   * (positive forward), `rise` up the body; 1 is a full-speed walk (see sway.ts).
   */
  setSway(along: number, rise: number): void {
    this.swayAlong = along;
    this.swayRise = rise;
  }

  /** Signed weight of the lower body's follow-through during an Orbit turn. */
  setTurnLag(amount: number): void {
    this.turnLag = amount;
  }

  /**
   * Orbit orientation (aim.ts), or null for the classic one. The fighter stands up in the
   * frame of a camera pitched `pitch` about the arena's x axis, tipped toward the viewer by
   * its orbit elevation in place of the well lean, and rolls about the camera's view axis;
   * the model turns `yaw` into the screen, and turns swing round through `through` (see
   * FighterAim.shown). Set before setFacing and setRoll.
   */
  setOrbit(orbit: { pitch: number; yaw: number; through: number } | null): void {
    this.orbit = orbit;
  }

  /** Roll the whole fighter about its middle, in the arena plane (see aim.ts). */
  setRoll(roll: number): void {
    this.roll = roll;
    this.applyAim();
  }

  /**
   * Tip the whole fighter out of the arena plane by `angle` about `axis` (a unit vector in
   * the plane), on top of its roll: into the well when dunking or being dunked.
   */
  setTilt(axis: THREE.Vector3, angle: number): void {
    this.tiltAxis.copy(axis);
    this.tilt = angle;
    this.applyAim();
  }

  /**
   * Idle life layered on the clip: `amount` from 0 (none) to 1, running on `time` in
   * seconds (game time, so replays move the same). See DRIFT_BONES.
   */
  setDrift(amount: number, time: number): void {
    this.driftAmount = Math.max(0, amount);
    this.driftTime = time;
  }

  private applyAim(): void {
    if (this.orbit) {
      this.aimGroup.quaternion.setFromAxisAngle(this.tiltAxis, this.tilt)
        .multiply(this.orbitPitch.setFromAxisAngle(SIDE_AXIS, this.orbit.pitch))
        .multiply(this.rollTurn.setFromAxisAngle(VIEW_AXIS, this.roll))
        .multiply(this.leanTurn.setFromAxisAngle(SIDE_AXIS, this.orbitElevation));
    } else {
      this.aimGroup.quaternion.setFromAxisAngle(this.tiltAxis, this.tilt)
        .multiply(this.rollTurn.setFromAxisAngle(VIEW_AXIS, this.roll))
        .multiply(this.leanTurn.setFromAxisAngle(SIDE_AXIS, this.lean));
    }
    this.updateAim();
  }

  /**
   * Turn the head and neck about the view axis by `angle` on top of the clip, so the head
   * can lead the body round toward the opponent. Clamped to HEAD_TURN_LIMIT.
   */
  setHeadTurn(angle: number): void {
    this.headTurn = THREE.MathUtils.clamp(angle, -HEAD_TURN_LIMIT, HEAD_TURN_LIMIT);
  }

  private updateAim(): void {
    const cos = Math.cos(this.roll);
    const sin = Math.sin(this.roll);
    if (this.orbit) {
      // The turned facing as seen on screen, laid back into the arena plane (unfore-
      // shortening the camera's pitch), with up square to it as in the classic aim.
      const along = this.facingSign * Math.cos(this.orbit.yaw);
      const rise = Math.sin(this.orbit.yaw) * Math.sin(this.orbitElevation);
      this.forward.set(along * cos - rise * sin, (along * sin + rise * cos) / Math.cos(this.orbit.pitch), 0).normalize();
      this.up.set(-this.facingSign * this.forward.y, this.facingSign * this.forward.x, 0);
      return;
    }
    this.forward.set(this.facingSign * cos, this.facingSign * sin, 0);
    this.up.set(-sin, cos, 0);
  }

  private clipTime(clip: FighterClipData, frame: number): number {
    return Math.min(clip.end, clip.start + Math.max(0, frame - 1) / CLIP_FPS);
  }

  /** Set the pose from clip frames: `current` at `weight`, blended from `previous`. */
  pose(current: ClipFrame, previous: ClipFrame | null = null, weight = 1, dt?: number, gesture?: Gesture): void {
    const clip = this.asset.data.clips.get(current.clip);
    if (!clip) return;
    const time = this.clipTime(clip, current.frame);
    const from = previous ? this.asset.data.clips.get(previous.clip) : undefined;
    const fromTracks = from ? this.asset.trackIndex.get(from.name) : undefined;
    const fromTime = from ? this.clipTime(from, previous!.frame) : 0;
    const blend = from ? Math.min(1, Math.max(0, weight)) : 1;
    const { v, q } = sampled;
    const fromVector = new THREE.Vector3();
    const fromQuaternion = new THREE.Quaternion();
    // The head turn and sway are layered on each frame, so start these bones from rest in
    // case a clip has no track of its own for them.
    for (const bone of this.lookBones) bone.node.quaternion.copy(bone.rest);
    for (const bone of this.swayBones) bone.node.quaternion.copy(bone.rest);
    for (const bone of this.driftBones) bone.node.quaternion.copy(bone.rest);
    for (const bone of this.turnBones) bone.node.quaternion.copy(bone.rest);
    for (const track of clip.tracks) {
      const node = this.nodes[track.node];
      sampleTrack(track, time, v, q);
      const other = blend < 1 ? fromTracks?.get(track.node * 3 + PATH_INDEX[track.path]) : undefined;
      if (other) sampleTrack(other, fromTime, fromVector, fromQuaternion);
      if (track.path === 'rotation') node.quaternion.copy(other ? fromQuaternion.slerp(q, blend) : q);
      else if (track.path === 'translation') node.position.copy(other ? fromVector.lerp(v, blend) : v);
      else node.scale.copy(other ? fromVector.lerp(v, blend) : v);
    }
    // Movement loops: a weighted average with the clip, built up one blend at a time.
    let total = Math.max(0, 1 - this.moveLayers.reduce((sum, layer) => sum + layer.weight, 0));
    for (const layer of this.moveLayers) {
      total += layer.weight;
      const share = layer.weight / Math.max(total, 1e-6);
      for (const track of layer.clip.tracks) {
        const node = this.nodes[track.node];
        sampleTrack(track, layer.time, v, q);
        if (track.path === 'rotation') node.quaternion.slerp(q, share);
        else if (track.path === 'translation') node.position.lerp(v, share);
        else node.scale.lerp(v, share);
      }
    }
    if (gesture) {
      for (const [name, x, y = 0, z = 0] of gesture) {
        const index = this.asset.data.nodes.findIndex(node => node.name === name);
        if (index < 0) continue;
        const bone = this.nodes[index];
        // An unkeyed joint must start from bind on every sample too.
        if (!clip.tracks.some(track => track.node === index && track.path === 'rotation')) {
          bone.quaternion.copy(this.asset.data.nodes[index].rotation);
        }
        bone.rotateX(THREE.MathUtils.degToRad(x));
        bone.rotateY(THREE.MathUtils.degToRad(y));
        bone.rotateZ(THREE.MathUtils.degToRad(z));
      }
    }
    // An interrupted blend or early hit can skip a large part of a clip.
    // Limit only abrupt joint changes, before adding head turn and drift.
    // Seeks, the workshop and the reference poses use exact samples.
    const step = dt === undefined ? Math.PI : 6 * Math.PI * dt;
    for (const index of this.asset.data.joints) {
      const rotation = this.nodes[index].quaternion;
      const last = this.lastPose[index];
      if (step >= Math.PI) last.copy(rotation);
      else rotation.copy(last.rotateTowards(rotation, step));
    }
    for (const bone of this.spinBones) {
      bone.node.quaternion.copy(bone.rest).multiply(q.setFromAxisAngle(SPIN_AXIS, Math.PI * 2 * bone.rate * this.driftTime));
    }
    this.root.updateMatrixWorld(true);
    if (this.turnLag || this.headTurn || this.swayAlong || this.swayRise || this.driftAmount) this.turnInView();
    // Skinning palette in the skinned meshes' space: joint world * inverse bind.
    const toSkinSpace = this.temp.copy(this.skinSpace.matrixWorld).invert();
    const { joints, inverseBind } = this.asset.data;
    for (let i = 0; i < joints.length; i += 1) {
      this.boneMatrices[i].multiplyMatrices(toSkinSpace, this.nodes[joints[i]].matrixWorld).multiply(inverseBind[i]);
    }
  }

  /**
   * Layer the head turn and sway: rotate bones about the view axis, given in each bone's
   * parent space. Every turn is about the same axis, so a parent's turn leaves its
   * children's axes unchanged and no matrix update is needed until the end.
   */
  private turnInView(): void {
    const { relative, rotation, axis, turn, scale, position } = this.lookAxis;
    const toFacing = this.temp.copy(this.facingGroup.matrixWorld).invert();
    if (this.turnLag && this.turnBones.length) {
      for (const { node, angle, spread } of this.turnBones) {
        relative.multiplyMatrices(toFacing, node.parent!.matrixWorld).decompose(position, rotation, scale);
        axis.set(0, 1, 0).applyQuaternion(rotation.invert());
        const amount = spread ? this.turnLag ** 2 : this.turnLag;
        node.quaternion.premultiply(turn.setFromAxisAngle(axis, angle * amount));
      }
      // The head and sway below rotate around a different axis.
      this.model.updateMatrixWorld(true);
    }
    const rotate = (node: THREE.Object3D, angle: number): void => {
      if (angle === 0) return;
      relative.multiplyMatrices(toFacing, node.parent!.matrixWorld).decompose(position, rotation, scale);
      axis.set(0, 0, 1).applyQuaternion(rotation.invert());
      node.quaternion.premultiply(turn.setFromAxisAngle(axis, angle));
    };
    // Under the mirror the same screen turn is the opposite rotation in model space.
    const headAngle = this.headTurn * Math.sign(this.facingGroup.scale.x);
    for (const bone of this.lookBones) rotate(bone.node, headAngle * bone.share);
    // Sway is relative to the body, so it mirrors with it.
    const vertical = Math.abs(this.swayRise);
    for (const bone of this.swayBones) {
      rotate(bone.node, this.turnSign * (bone.along * this.swayAlong + (this.swayRise > 0 ? bone.rise : bone.fall) * vertical));
    }
    if (this.driftAmount > 0) {
      for (const bone of this.driftBones) {
        rotate(bone.node, this.turnSign * this.driftAmount * bone.swing * Math.sin(2 * Math.PI * (bone.rate * this.driftTime + bone.phase)));
      }
    }
    this.model.updateMatrixWorld(true);
  }

  /** Effects and lighting after posing. Effects live in `fx.group`, in world space. */
  updateEffects(dt: number, current: ClipFrame, viewPosition: THREE.Vector3, glowColour: THREE.Color): void {
    this.fx.update(dt, current.clip, current.frame, this.forward, this.up, viewPosition);
    this.materials.updateLighting(this.fx.rimFlash, FLASH_COLOUR, this.fx.glowPosition, glowColour, this.fx.glowIntensity, this.fx.exposure);
  }

  setPalette(palette: FighterPalette): void {
    this.materials.setPalette(palette);
    this.fx.setPalette(palette);
  }

  /**
   * Gone from sight (the Void Step's void): the body and its anchored glows hide, the
   * effects already in the air play on. While visible, each pose is kept so an afterimage
   * can hold the last one seen.
   */
  setCloaked(cloaked: boolean): void {
    this.cloaked = cloaked;
    this.facingGroup.visible = !cloaked;
    this.fx.setCloaked(cloaked);
    if (cloaked) return;
    const { lastSeen } = this;
    this.skinSpace.updateWorldMatrix(true, false);
    lastSeen.skin.copy(this.skinSpace.matrixWorld);
    this.boneMatrices.forEach((matrix, i) => (lastSeen.bones[i] ??= new THREE.Matrix4()).copy(matrix));
    lastSeen.valid = true;
  }

  get isCloaked(): boolean {
    return this.cloaked;
  }

  /** Leave a ghost of the last pose seen where it was, in `colour`, fading over AFTERIMAGE_SECONDS. */
  leaveAfterimage(colour: THREE.Color): void {
    if (!this.lastSeen.valid) return;
    if (!this.afterimage) {
      const material = createAfterimageMaterial(this.lastSeen.bones, colour);
      const group = new THREE.Group();
      group.name = 'void-afterimage';
      group.matrixAutoUpdate = false;
      for (const primitive of this.asset.data.primitives) {
        if (!this.materials.get(primitive.material)) continue;
        const mesh = new THREE.Mesh(primitive.geometry, material);
        mesh.frustumCulled = false;
        mesh.renderOrder = 9;
        group.add(mesh);
      }
      this.afterimage = { group, material, age: AFTERIMAGE_SECONDS };
    }
    const { group, material } = this.afterimage;
    if (group.parent !== this.fx.group) this.fx.group.add(group);
    (material.uniforms.uColor.value as THREE.Color).copy(colour);
    this.fx.group.updateMatrixWorld();
    group.matrix.copy(this.fx.group.matrixWorld).invert().multiply(this.lastSeen.skin);
    group.matrixWorldNeedsUpdate = true;
    this.afterimage.age = 0;
  }

  /** Fade the afterimage; `reset` drops it at once (rewinds and seeks). */
  updateAfterimage(dt: number, reset = false): void {
    const ghost = this.afterimage;
    if (!ghost) return;
    ghost.age = reset ? AFTERIMAGE_SECONDS : ghost.age + dt;
    const t = Math.min(1, ghost.age / AFTERIMAGE_SECONDS);
    ghost.group.visible = t < 1;
    ghost.material.uniforms.uOpacity.value = AFTERIMAGE_OPACITY * (1 - t) ** 1.5;
  }

  /** Geometry belongs to the shared asset and is never disposed here. */
  dispose(): void {
    this.afterimage?.material.dispose();
    this.fx.group.removeFromParent();
    this.fx.dispose();
    this.materials.dispose();
    this.root.removeFromParent();
  }
}
