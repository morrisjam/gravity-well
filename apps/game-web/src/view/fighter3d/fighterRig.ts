import * as THREE from 'three';
import { FighterFx, type FxTimeline } from './fighterFx';
import { FighterMaterials, isOutlined } from './toonMaterials';
import type { FighterPalette } from './palettes';
import { CLIP_FPS, type ClipFrame } from './clipMapping';
import { parseFighterGlb, type FighterClipData, type FighterGlbData, type FighterTrackData, type TrackPath } from './fighterGlb';
import vanguardModelUrl from './generated/vanguard-v2.glb?url';
import vanguardCuesUrl from './generated/vanguard-v2.fx.json?url';

// A rigged fighter instance: its own node hierarchy over shared geometry, cel materials
// with outline shells, poses sampled straight from the baked clips, and its effects.

/** The Blender model is 1.9 m tall; sprite fighters read about 6 world units tall. */
export const FIGHTER_MODEL_SCALE = 3.1;
const FEET_OFFSET_Y = -0.3;
/** Same three-quarter turn the sprites were drawn in: facing right, chest toward camera. */
const FACING_DEGREES = 62;
const FLASH_COLOUR = new THREE.Color('#ffb020');
const PATH_INDEX: Record<TrackPath, number> = { translation: 0, rotation: 1, scale: 2 };

const MODEL_URLS: Record<string, { model: string; cues: string }> = {
  vanguard: { model: vanguardModelUrl, cues: vanguardCuesUrl },
};

export interface FighterAsset {
  data: FighterGlbData;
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
      const data = parseFighterGlb(buffer);
      const trackIndex = new Map<string, Map<number, FighterTrackData>>();
      for (const clip of data.clips.values()) {
        trackIndex.set(clip.name, new Map(clip.tracks.map((track) => [track.node * 3 + PATH_INDEX[track.path], track])));
      }
      return { data, timeline, trackIndex };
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

export type FacingMode = 'mirror' | 'turn';

export class FighterRig {
  /** Position and scale this from outside; facing lives on an inner group. */
  readonly root = new THREE.Group();
  readonly materials: FighterMaterials;
  readonly fx: FighterFx;
  private readonly facingGroup = new THREE.Group();
  private readonly model = new THREE.Group();
  private readonly nodes: THREE.Object3D[];
  private readonly boneMatrices: THREE.Matrix4[];
  private readonly skinSpace: THREE.Object3D;
  private readonly temp = new THREE.Matrix4();

  constructor(private readonly asset: FighterAsset, palette: FighterPalette) {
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
    this.materials = new FighterMaterials(palette, this.boneMatrices);
    // Skinned primitives sit on sibling nodes under the armature with no transform of
    // their own, so one skinning palette, in that space, serves them all.
    this.skinSpace = this.nodes[data.primitives[0]?.node ?? 0];
    for (const primitive of data.primitives) {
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
    this.root.add(this.facingGroup);
    this.fx = new FighterFx(this.model, asset.timeline, palette);
  }

  get clipNames(): string[] {
    return [...this.asset.data.clips.keys()];
  }

  clipFrames(name: string): number {
    const clip = this.asset.data.clips.get(name);
    return clip ? 1 + Math.round((clip.end - clip.start) * CLIP_FPS) : 1;
  }

  setFacing(facing: number, mode: FacingMode = 'mirror'): void {
    // Mirroring keeps the wing on the far side like the flipped sprites; turning shows
    // the true other side, with the wing toward the camera.
    const left = facing < 0;
    this.model.rotation.y = THREE.MathUtils.degToRad(left && mode === 'turn' ? -FACING_DEGREES : FACING_DEGREES);
    this.facingGroup.scale.set(left && mode === 'mirror' ? -1 : 1, 1, 1);
  }

  private clipTime(clip: FighterClipData, frame: number): number {
    return Math.min(clip.end, clip.start + Math.max(0, frame - 1) / CLIP_FPS);
  }

  /** Set the pose from clip frames: `current` at `weight`, blended from `previous`. */
  pose(current: ClipFrame, previous: ClipFrame | null = null, weight = 1): void {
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
    for (const track of clip.tracks) {
      const node = this.nodes[track.node];
      sampleTrack(track, time, v, q);
      const other = blend < 1 ? fromTracks?.get(track.node * 3 + PATH_INDEX[track.path]) : undefined;
      if (other) sampleTrack(other, fromTime, fromVector, fromQuaternion);
      if (track.path === 'rotation') node.quaternion.copy(other ? fromQuaternion.slerp(q, blend) : q);
      else if (track.path === 'translation') node.position.copy(other ? fromVector.lerp(v, blend) : v);
      else node.scale.copy(other ? fromVector.lerp(v, blend) : v);
    }
    this.root.updateMatrixWorld(true);
    // Skinning palette in the skinned meshes' space: joint world * inverse bind.
    const toSkinSpace = this.temp.copy(this.skinSpace.matrixWorld).invert();
    const { joints, inverseBind } = this.asset.data;
    for (let i = 0; i < joints.length; i += 1) {
      this.boneMatrices[i].multiplyMatrices(toSkinSpace, this.nodes[joints[i]].matrixWorld).multiply(inverseBind[i]);
    }
  }

  /** Effects and lighting after posing. Effects live in `fx.group`, in world space. */
  updateEffects(dt: number, current: ClipFrame, facing: number, viewPosition: THREE.Vector3, glowColour: THREE.Color): void {
    this.fx.update(dt, current.clip, current.frame, facing, viewPosition);
    this.materials.updateLighting(this.fx.rimFlash, FLASH_COLOUR, this.fx.glowPosition, glowColour, this.fx.glowIntensity, this.fx.exposure);
  }

  setPalette(palette: FighterPalette): void {
    this.materials.setPalette(palette);
    this.fx.setPalette(palette);
  }

  /** Geometry belongs to the shared asset and is never disposed here. */
  dispose(): void {
    this.fx.group.removeFromParent();
    this.fx.dispose();
    this.materials.dispose();
    this.root.removeFromParent();
  }
}
