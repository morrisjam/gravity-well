import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { expect, test } from 'vitest';
import { parseFighterGlb, prepareFighterGeometry, type FighterPrimitiveData } from './fighterGlb';

function readModel(file: string) {
  const bytes = readFileSync(fileURLToPath(new URL('./generated/' + file, import.meta.url)));
  return parseFighterGlb(Uint8Array.from(bytes).buffer);
}

function triangles(parts: FighterPrimitiveData[]) {
  return parts.reduce((sum, part) => sum + part.geometry.index!.count / 3, 0);
}

const models = [
  { file: 'vanguard-v2.glb', clip: 'VG_wing_cycle', bones: ['head', 'hand.L', 'hand.R', 'chest', 'neck', 'wing_2', 'wing_3'] },
  { file: 'void-seer-v1.glb', clip: 'VS_dunk', bones: ['head', 'chest', 'forearm.L', 'claw_3.R'] },
  { file: 'duelist-v1.glb', clip: 'DU_dunk', bones: ['head', 'jaw', 'chest', 'upper_arm.R'] },
  { file: 'abyssal-v1.glb', clip: 'AB_dunk', bones: ['eyes', 'mantle_1', 'mantle_2', 'mantle_3', 'jet.L', 'tentacle_1_1'] },
  { file: 'bell-v1.glb', clip: 'BL_dunk', bones: ['body'] },
];

test.each(models)('$file keeps its fine details on the rig and out of combat', ({ file, clip, bones }) => {
  const data = readModel(file);
  const close = data.primitives.filter(p => data.nodes[p.node].name === 'close_armour');
  const field = data.primitives.filter(p => data.nodes[p.node].name === 'field_armour');
  const total = triangles(data.primitives);
  const fine = triangles(close);
  expect(fine).toBeGreaterThan(0);
  expect(triangles(field)).toBeGreaterThan(0);
  const originalMaterials = new Set(data.primitives.filter(p => !close.includes(p) && !field.includes(p)).map(p => p.material));
  const { primitives, closePrimitives, joints, clips } = prepareFighterGeometry(data);
  expect(triangles(primitives)).toBe(total - fine);
  expect(triangles(closePrimitives)).toBe(fine);
  expect(primitives).toHaveLength(originalMaterials.size);
  expect(new Set(primitives.map(p => p.material))).toEqual(originalMaterials);
  for (const part of closePrimitives) expect(originalMaterials.has(part.material)).toBe(true);
  expect(clips.has(clip)).toBe(true);
  const attached = new Set<string>();
  for (const { geometry } of closePrimitives) {
    const indices = geometry.getAttribute('aJoints');
    const weights = geometry.getAttribute('aWeights');
    for (let i = 0; i < indices.array.length; i++) {
      if (weights.array[i] > 0) attached.add(data.nodes[joints[indices.array[i]]].name);
    }
  }
  for (const name of bones) expect(attached.has(name), name).toBe(true);
});

test('fighters without an extra layer keep their complete geometry', () => {
  const data = readModel('bell-v1.glb');
  data.primitives = data.primitives.filter(p => !data.nodes[p.node].name.startsWith('close_'));
  const total = triangles(data.primitives);
  const { primitives, closePrimitives } = prepareFighterGeometry(data);
  expect(closePrimitives).toHaveLength(0);
  expect(triangles(primitives)).toBe(total);
});
