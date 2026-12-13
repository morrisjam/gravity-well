import * as THREE from 'three';

// Constrained parser for rigged fighter GLBs exported by art/source/blender/
// vanguard_model_v2.py. Like the stage parser, it reads only what the game uses (nodes,
// one skin, skinned triangle primitives and sampled animation channels) instead of
// shipping a general-purpose loader, which would pull most of three's optional classes
// into the shared core chunk.

const GLB_MAGIC = 0x46546c67;
const JSON_CHUNK = 0x4e4f534a;
const BIN_CHUNK = 0x004e4942;
const COMPONENTS: Record<string, number> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };

interface GltfAccessor {
  bufferView?: number;
  byteOffset?: number;
  componentType: number;
  count: number;
  type: string;
  normalized?: boolean;
}

interface GltfDocument {
  accessors: GltfAccessor[];
  bufferViews: Array<{ byteOffset?: number; byteLength: number; byteStride?: number }>;
  nodes: Array<{
    name?: string;
    children?: number[];
    translation?: number[];
    rotation?: number[];
    scale?: number[];
    matrix?: number[];
    mesh?: number;
    skin?: number;
  }>;
  scenes?: Array<{ nodes: number[] }>;
  scene?: number;
  meshes: Array<{ primitives: Array<{ attributes: Record<string, number>; indices?: number; material?: number; mode?: number }> }>;
  materials?: Array<{ name?: string }>;
  skins?: Array<{ joints: number[]; inverseBindMatrices?: number }>;
  animations?: Array<{
    name?: string;
    channels: Array<{ sampler: number; target: { node?: number; path: string } }>;
    samplers: Array<{ input: number; output: number; interpolation?: string }>;
  }>;
}

export interface FighterNodeData {
  name: string;
  parent: number;
  translation: THREE.Vector3;
  rotation: THREE.Quaternion;
  scale: THREE.Vector3;
}

export interface FighterPrimitiveData {
  node: number;
  material: string;
  geometry: THREE.BufferGeometry;
}

export type TrackPath = 'translation' | 'rotation' | 'scale';

export interface FighterTrackData {
  node: number;
  path: TrackPath;
  times: Float32Array;
  values: Float32Array;
}

export interface FighterClipData {
  name: string;
  start: number;
  end: number;
  tracks: FighterTrackData[];
}

export interface FighterGlbData {
  nodes: FighterNodeData[];
  roots: number[];
  joints: number[];
  inverseBind: THREE.Matrix4[];
  primitives: FighterPrimitiveData[];
  clips: Map<string, FighterClipData>;
}

function readAccessor(doc: GltfDocument, bin: Uint8Array, index: number): { data: Float32Array | Uint32Array | Uint16Array | Uint8Array; size: number } {
  const accessor = doc.accessors[index];
  const size = COMPONENTS[accessor.type];
  if (!size || accessor.bufferView === undefined) throw new Error(`Unsupported accessor ${index}`);
  const view = doc.bufferViews[accessor.bufferView];
  const Type = accessor.componentType === 5126 ? Float32Array
    : accessor.componentType === 5125 ? Uint32Array
      : accessor.componentType === 5123 ? Uint16Array
        : accessor.componentType === 5121 ? Uint8Array
          : null;
  if (!Type) throw new Error(`Unsupported component type ${accessor.componentType}`);
  const elementBytes = Type.BYTES_PER_ELEMENT * size;
  const stride = view.byteStride ?? elementBytes;
  const start = bin.byteOffset + (view.byteOffset ?? 0) + (accessor.byteOffset ?? 0);
  const data = new Type(accessor.count * size);
  if (stride === elementBytes) {
    // Copy into an aligned buffer; the binary chunk offset need not suit the element size.
    new Uint8Array(data.buffer).set(new Uint8Array(bin.buffer, start, accessor.count * elementBytes));
  } else {
    const source = new DataView(bin.buffer);
    for (let i = 0; i < accessor.count; i += 1) {
      for (let c = 0; c < size; c += 1) {
        const at = start + i * stride + c * Type.BYTES_PER_ELEMENT;
        data[i * size + c] = Type === Float32Array ? source.getFloat32(at, true)
          : Type === Uint32Array ? source.getUint32(at, true)
            : Type === Uint16Array ? source.getUint16(at, true)
              : source.getUint8(at);
      }
    }
  }
  return { data, size };
}

function floats(doc: GltfDocument, bin: Uint8Array, index: number): Float32Array {
  const { data } = readAccessor(doc, bin, index);
  if (data instanceof Float32Array) return data;
  const accessor = doc.accessors[index];
  const scale = accessor.normalized ? (data instanceof Uint8Array ? 255 : data instanceof Uint16Array ? 65535 : 1) : 1;
  return Float32Array.from(data, (value) => value / scale);
}

export function parseFighterGlb(buffer: ArrayBuffer): FighterGlbData {
  const view = new DataView(buffer);
  if (view.getUint32(0, true) !== GLB_MAGIC || view.getUint32(4, true) !== 2) throw new Error('Not a glTF 2 binary');
  let doc: GltfDocument | null = null;
  let bin: Uint8Array | null = null;
  for (let offset = 12; offset < buffer.byteLength;) {
    const length = view.getUint32(offset, true);
    const type = view.getUint32(offset + 4, true);
    const body = new Uint8Array(buffer, offset + 8, length);
    if (type === JSON_CHUNK) doc = JSON.parse(new TextDecoder().decode(body)) as GltfDocument;
    else if (type === BIN_CHUNK) bin = body;
    offset += 8 + length;
  }
  if (!doc || !bin) throw new Error('GLB is missing its JSON or binary chunk');

  const parents = new Array<number>(doc.nodes.length).fill(-1);
  doc.nodes.forEach((node, index) => node.children?.forEach((child) => { parents[child] = index; }));
  const nodes: FighterNodeData[] = doc.nodes.map((node, index) => {
    const translation = new THREE.Vector3();
    const rotation = new THREE.Quaternion();
    const scale = new THREE.Vector3(1, 1, 1);
    if (node.matrix) new THREE.Matrix4().fromArray(node.matrix).decompose(translation, rotation, scale);
    if (node.translation) translation.fromArray(node.translation);
    if (node.rotation) rotation.fromArray(node.rotation);
    if (node.scale) scale.fromArray(node.scale);
    return { name: node.name ?? `node_${index}`, parent: parents[index], translation, rotation, scale };
  });
  const roots = doc.scenes?.[doc.scene ?? 0]?.nodes ?? nodes.map((_, index) => index).filter((index) => parents[index] < 0);

  const skin = doc.skins?.[0];
  if (!skin) throw new Error('Fighter GLB has no skin');
  const inverseData = skin.inverseBindMatrices !== undefined ? floats(doc, bin, skin.inverseBindMatrices) : null;
  const inverseBind = skin.joints.map((_, i) => (inverseData ? new THREE.Matrix4().fromArray(inverseData, i * 16) : new THREE.Matrix4()));

  const primitives: FighterPrimitiveData[] = [];
  doc.nodes.forEach((node, nodeIndex) => {
    if (node.mesh === undefined) return;
    for (const primitive of doc!.meshes[node.mesh].primitives) {
      if ((primitive.mode ?? 4) !== 4 || primitive.attributes.POSITION === undefined) continue;
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.BufferAttribute(floats(doc!, bin!, primitive.attributes.POSITION), 3));
      if (primitive.attributes.NORMAL !== undefined) geometry.setAttribute('normal', new THREE.BufferAttribute(floats(doc!, bin!, primitive.attributes.NORMAL), 3));
      if (primitive.attributes.JOINTS_0 !== undefined && primitive.attributes.WEIGHTS_0 !== undefined) {
        const joints = readAccessor(doc!, bin!, primitive.attributes.JOINTS_0).data;
        geometry.setAttribute('aJoints', new THREE.BufferAttribute(Float32Array.from(joints), 4));
        geometry.setAttribute('aWeights', new THREE.BufferAttribute(floats(doc!, bin!, primitive.attributes.WEIGHTS_0), 4));
      }
      if (primitive.indices !== undefined) {
        const indices = readAccessor(doc!, bin!, primitive.indices).data;
        geometry.setIndex(new THREE.BufferAttribute(indices instanceof Uint8Array ? Uint16Array.from(indices) : indices, 1));
      }
      const material = primitive.material !== undefined ? doc!.materials?.[primitive.material]?.name ?? '' : '';
      primitives.push({ node: nodeIndex, material, geometry });
    }
  });

  const clips = new Map<string, FighterClipData>();
  for (const animation of doc.animations ?? []) {
    const tracks: FighterTrackData[] = [];
    let start = Infinity;
    let end = -Infinity;
    for (const channel of animation.channels) {
      const path = channel.target.path as TrackPath;
      if (channel.target.node === undefined || (path !== 'translation' && path !== 'rotation' && path !== 'scale')) continue;
      const sampler = animation.samplers[channel.sampler];
      const times = floats(doc, bin, sampler.input);
      start = Math.min(start, times[0]);
      end = Math.max(end, times[times.length - 1]);
      tracks.push({ node: channel.target.node, path, times, values: floats(doc, bin, sampler.output) });
    }
    const name = animation.name ?? `clip_${clips.size}`;
    clips.set(name, { name, start: Number.isFinite(start) ? start : 0, end: Number.isFinite(end) ? end : 0, tracks });
  }

  return { nodes, roots, joints: skin.joints, inverseBind, primitives, clips };
}

const MERGED_ATTRIBUTES = ['position', 'normal', 'aJoints', 'aWeights'] as const;

/** Split before batching. A close-up shares the base mesh, bones and animation
 * tracks with combat, plus a second batch for fine details on the same skin. */
export function prepareFighterGeometry(data: FighterGlbData) {
  const base: FighterPrimitiveData[] = [];
  const close: FighterPrimitiveData[] = [];
  for (const part of data.primitives) {
    const layer = data.nodes[part.node].name.startsWith('close_') ? close : base;
    layer.push(part);
  }
  return {
    ...data,
    primitives: mergePrimitivesByMaterial({ ...data, primitives: base }),
    closePrimitives: mergePrimitivesByMaterial({ ...data, primitives: close }),
  };
}

const ONE = new THREE.Vector3(1, 1, 1);

function isIdentity(node: FighterNodeData): boolean {
  return node.translation.lengthSq() < 1e-12 && Math.abs(node.rotation.w) > 1 - 1e-9 && node.scale.distanceToSquared(ONE) < 1e-12;
}

/**
 * Merge skinned primitives that share a material into one geometry each. They share one
 * skinning space (sibling nodes under the armature with no transform of their own), so
 * this only cuts draw calls; anything that doesn't fit stays as it was.
 */
export function mergePrimitivesByMaterial(data: FighterGlbData): FighterPrimitiveData[] {
  const first = data.primitives[0];
  if (!first) return data.primitives;
  const parent = data.nodes[first.node].parent;
  const mergeable = (primitive: FighterPrimitiveData): boolean => {
    const node = data.nodes[primitive.node];
    return node.parent === parent && isIdentity(node) && primitive.geometry.index !== null
      && MERGED_ATTRIBUTES.every((name) => primitive.geometry.getAttribute(name) !== undefined);
  };
  const groups = new Map<string, FighterPrimitiveData[]>();
  const kept: FighterPrimitiveData[] = [];
  for (const primitive of data.primitives) {
    if (!mergeable(primitive)) {
      kept.push(primitive);
      continue;
    }
    const group = groups.get(primitive.material) ?? [];
    group.push(primitive);
    groups.set(primitive.material, group);
  }
  for (const [material, group] of groups) {
    if (group.length === 1) {
      kept.push(group[0]);
      continue;
    }
    const geometry = new THREE.BufferGeometry();
    for (const name of MERGED_ATTRIBUTES) {
      const itemSize = group[0].geometry.getAttribute(name).itemSize;
      const total = group.reduce((sum, primitive) => sum + primitive.geometry.getAttribute(name).count, 0);
      const merged = new Float32Array(total * itemSize);
      let offset = 0;
      for (const primitive of group) {
        const source = primitive.geometry.getAttribute(name).array as Float32Array;
        merged.set(source, offset);
        offset += source.length;
      }
      geometry.setAttribute(name, new THREE.BufferAttribute(merged, itemSize));
    }
    const vertexCount = geometry.getAttribute('position').count;
    const indexCount = group.reduce((sum, primitive) => sum + primitive.geometry.index!.count, 0);
    const indices = vertexCount > 65535 ? new Uint32Array(indexCount) : new Uint16Array(indexCount);
    let indexOffset = 0;
    let vertexOffset = 0;
    for (const primitive of group) {
      const source = primitive.geometry.index!.array;
      for (let i = 0; i < source.length; i += 1) indices[indexOffset + i] = source[i] + vertexOffset;
      indexOffset += source.length;
      vertexOffset += primitive.geometry.getAttribute('position').count;
      primitive.geometry.dispose();
    }
    geometry.setIndex(new THREE.BufferAttribute(indices, 1));
    kept.push({ node: group[0].node, material, geometry });
  }
  return kept;
}
