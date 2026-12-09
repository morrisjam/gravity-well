import * as THREE from 'three';
import { describe, expect, test } from 'vitest';
import { WALL_SKIM_COOLDOWN, WallSkim, createWallContact, findWallContact, heightAboveWall, wallNormal } from './wallSkim';

/** The vortex's funnel at its default depth (stageVortex.ts funnelZ), as fighterWell gives it. */
const funnel = (radius: number): number => 16 * (72 / Math.max(radius, 12) - 72 / 330);
const SKIN = 0.85;
const DT = 1 / 60;

/** A body at `radius` up the arena's +y axis, its centre `above` the wall, a foot `reach` below the centre. */
function body(radius: number, above: number, reach: number): { centre: THREE.Vector3; probes: THREE.Vector3[] } {
  const centre = new THREE.Vector3(0, radius, -funnel(radius) + above);
  // Head up toward the camera; the foot down and out toward the rim, where the wall rises.
  const probes = [
    centre.clone().add(new THREE.Vector3(0, -1, 3)),
    centre.clone().add(new THREE.Vector3(0, 2, -reach)),
  ];
  return { centre, probes };
}

describe('the wall skim finds where a body meets the well\'s wall', () => {
  test('a body driven into the wall near the rim meets it where its leg crosses the surface', () => {
    const { centre, probes } = body(60, 3, 7);
    const contact = findWallContact(centre, probes, funnel, SKIN, createWallContact());
    expect(contact).not.toBeNull();
    expect(contact!.depth).toBeGreaterThan(1);
    // On the surface, between the centre and the foot.
    expect(heightAboveWall(contact!.point, funnel)).toBeCloseTo(0, 6);
    expect(contact!.point.y).toBeGreaterThan(centre.y);
    expect(contact!.point.y).toBeLessThan(probes[1].y);
    // Out of the wall: up, and in toward the throat.
    expect(contact!.normal.z).toBeGreaterThan(0.9);
    expect(contact!.normal.y).toBeLessThan(0);
    expect(contact!.normal.length()).toBeCloseTo(1, 6);
  });

  test('a body in open space meets nothing', () => {
    // On the arena plane at the rim: the funnel lies well below its feet.
    const plane = new THREE.Vector3(0, 60, 0);
    expect(findWallContact(plane, [plane.clone().add(new THREE.Vector3(0, 2, -7))], funnel, SKIN, createWallContact())).toBeNull();
    // Dunked deep near the middle, still short of the wall.
    const deep = new THREE.Vector3(0, 20, -funnel(20) + 10);
    expect(findWallContact(deep, [deep.clone().add(new THREE.Vector3(0, 0, -7))], funnel, SKIN, createWallContact())).toBeNull();
  });

  test('a graze within the skin counts, short of it doesn\'t', () => {
    const near = body(60, 8, 7);
    const graze = findWallContact(near.centre, near.probes, funnel, SKIN, createWallContact());
    expect(graze).not.toBeNull();
    expect(graze!.depth).toBeLessThan(0);
    const clear = body(60, 9, 7);
    expect(findWallContact(clear.centre, clear.probes, funnel, SKIN, createWallContact())).toBeNull();
  });

  test('a body sunk wholly through the wall, falling into the throat, has left it', () => {
    const { centre, probes } = body(40, -12, 4);
    expect(findWallContact(centre, probes, funnel, SKIN, createWallContact())).toBeNull();
  });

  test('the wall leans in toward the throat, steeper further in', () => {
    const rim = wallNormal(0, 70, funnel, new THREE.Vector3());
    const inner = wallNormal(0, 20, funnel, new THREE.Vector3());
    expect(rim.y).toBeLessThan(0);
    expect(inner.z).toBeLessThan(rim.z);
    expect(wallNormal(0, 0, funnel, new THREE.Vector3()).toArray()).toEqual([0, 0, 1]);
  });
});

describe('the wall skim over time', () => {
  /** Step a tracker through frames of a body sliding in along +y toward the throat. */
  function slide(skim: WallSkim, frames: number, touching: (frame: number) => boolean, start = 0) {
    const results = [];
    for (let i = start; i < start + frames; i += 1) {
      const radius = 64 - i * 0.5;
      const { centre, probes } = body(radius, touching(i) ? 3 : 12, 7);
      const contact = findWallContact(centre, probes, funnel, SKIN, createWallContact());
      expect(contact !== null).toBe(touching(i));
      const frame = skim.update(DT, centre, contact, funnel);
      results.push(frame && { first: frame.first, travel: frame.travel.clone(), normal: frame.normal.clone(), speed: frame.speed });
    }
    return results;
  }

  test('strikes once on contact, then skims on along its travel', () => {
    const skim = new WallSkim();
    const frames = slide(skim, 20, (i) => i >= 5);
    expect(frames.slice(0, 5).every((frame) => frame === null)).toBe(true);
    expect(frames[5]?.first).toBe(true);
    expect(frames.slice(6).every((frame) => frame !== null && !frame.first)).toBe(true);
    const last = frames[19]!;
    // Along the wall, the way the body is going: in toward the throat (-y) and down.
    expect(last.travel.dot(last.normal)).toBeCloseTo(0, 6);
    expect(last.travel.y).toBeLessThan(0);
    expect(last.speed).toBeGreaterThan(20);
  });

  test('a contact that drops for less than the cooldown carries on as the same skim', () => {
    const gap = Math.floor(WALL_SKIM_COOLDOWN / DT) - 2;
    const skim = new WallSkim();
    const frames = slide(skim, 20 + gap, (i) => i >= 5 && (i < 10 || i >= 10 + gap));
    expect(frames.filter((frame) => frame?.first)).toHaveLength(1);
    expect(frames[10 + gap]?.first).toBe(false);
  });

  test('one clear of the wall for the cooldown strikes afresh', () => {
    const gap = Math.ceil(WALL_SKIM_COOLDOWN / DT) + 1;
    const skim = new WallSkim();
    const frames = slide(skim, 20 + gap, (i) => i >= 5 && (i < 10 || i >= 10 + gap));
    expect(frames.filter((frame) => frame?.first)).toHaveLength(2);
    expect(frames[10 + gap]?.first).toBe(true);
  });

  test('a graze alone doesn\'t start a skim, but carries one on', () => {
    const skim = new WallSkim();
    // Frames 5-7 graze within the skin, 8-11 bite into the wall, 12-15 graze again.
    const above = (i: number) => (i >= 8 && i < 12 ? 3 : i >= 5 ? 8 : 12);
    const frames = [];
    for (let i = 0; i < 16; i += 1) {
      const { centre, probes } = body(64 - i * 0.5, above(i), 7);
      frames.push(skim.update(DT, centre, findWallContact(centre, probes, funnel, SKIN, createWallContact()), funnel)?.first);
    }
    expect(frames.slice(0, 8).every((first) => first === undefined)).toBe(true);
    expect(frames[8]).toBe(true);
    expect(frames.slice(9).every((first) => first === false)).toBe(true);
  });

  test('a rewind drops the skim: the frame after only takes its bearings, and a body still in the wall skims on without a fresh strike', () => {
    const skim = new WallSkim();
    slide(skim, 12, (i) => i >= 5);
    skim.reset();
    const after = slide(skim, 6, () => true, 3);
    expect(after[0]).toBeNull();
    expect(after.slice(1).every((frame) => frame !== null && !frame.first)).toBe(true);
  });

  test('replays the same way every time', () => {
    const run = () => slide(new WallSkim(), 30, (i) => i >= 5 && i !== 14).map((frame) => frame && [frame.first, frame.speed, ...frame.travel.toArray()]);
    expect(run()).toEqual(run());
  });
});
