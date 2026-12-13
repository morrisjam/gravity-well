import * as THREE from 'three';
import { describe, expect, test } from 'vitest';
import {
  FighterAim, ORBIT_BACK_LIMIT, ORBIT_FRONT_LIMIT, ORBIT_LEAN_LIMIT, TURN_SECONDS, approachAngle, bodyRoll, leanRoll,
  orbitFacingAngle, orbitModelTurn, orbitScreenAngle, orbitYaw, thrustRoll, wrapAngle, type BodyDirection, type OrbitView,
} from './aim';

const deg = (radians: number): number => (radians * 180) / Math.PI;
const rad = (degrees: number): number => (degrees * Math.PI) / 180;

/** Screen direction of the fighter's facing after rolling, matching FighterRig. */
function facingAfterRoll(facing: number, roll: number): number {
  return deg(Math.atan2(facing * Math.sin(roll), facing * Math.cos(roll)));
}

describe('fighter aiming', () => {
  test('rolls the body so the facing points at the opponent on either side', () => {
    expect(deg(bodyRoll(1, 10, 0))).toBeCloseTo(0);
    expect(deg(bodyRoll(1, 10, 10))).toBeCloseTo(45);
    expect(facingAfterRoll(1, bodyRoll(1, 10, -10))).toBeCloseTo(-45);
    // Mirrored, an opponent up and to the left is still faced head-on.
    expect(facingAfterRoll(-1, bodyRoll(-1, -10, 10))).toBeCloseTo(135);
  });

  test('never turns the body past straight up or down for an opponent just behind', () => {
    expect(deg(bodyRoll(1, -1.5, 8))).toBeCloseTo(90);
    expect(deg(bodyRoll(1, -1.5, -8))).toBeCloseTo(-90);
    expect(Math.abs(deg(bodyRoll(1, -1.5, 0)))).toBeLessThanOrEqual(90);
  });

  test('aims an attack by its thrust angle, not the body facing', () => {
    // A thrust 70 degrees below the facing, opponent straight ahead: lean back 70.
    const roll = thrustRoll(1, 10, 0, rad(-70));
    expect(deg(roll)).toBeCloseTo(70);
    expect(deg(roll + rad(-70))).toBeCloseTo(0);
    // Mirrored, the thrust mirrors too and still lands on the opponent.
    const mirrored = thrustRoll(-1, -10, 5, rad(-70));
    const thrustWorld = Math.atan2(Math.sin(mirrored + Math.PI + rad(70)), Math.cos(mirrored + Math.PI + rad(70)));
    expect(deg(thrustWorld)).toBeCloseTo(deg(Math.atan2(5, -10)));
  });

  test('eases along the shorter way round', () => {
    expect(deg(wrapAngle(rad(270)))).toBeCloseTo(-90);
    const eased = approachAngle(rad(170), rad(-170), 10, 0.05);
    expect(Math.abs(deg(eased))).toBeGreaterThan(170);
    expect(approachAngle(0.4, 0.4, 10, 0.016)).toBeCloseTo(0.4);
    expect(approachAngle(0, 1, 10, 0)).toBe(0);
  });

  test('the head leads the body round toward a moving opponent', () => {
    const aim = new FighterAim(1);
    aim.update(10, 0, undefined, true, 0);
    for (let i = 0; i < 4; i += 1) aim.update(10, 10, undefined, false, 1 / 60);
    expect(deg(aim.look)).toBeGreaterThan(deg(aim.roll));
    expect(deg(aim.headTurn)).toBeGreaterThan(5);
    for (let i = 0; i < 120; i += 1) aim.update(10, 10, undefined, false, 1 / 60);
    expect(deg(aim.roll)).toBeCloseTo(45, 1);
    expect(deg(aim.headTurn)).toBeCloseTo(0, 1);
  });

  test('flipping sides turns round through the camera instead of snapping', () => {
    const aim = new FighterAim(1);
    aim.update(3, 10, undefined, true, 0);
    const startRoll = aim.roll;
    aim.update(-4, 10, undefined, false, 1 / 60);
    expect(aim.facing).toBe(-1);
    // Early in the turn the old facing still shows, barely turned.
    let shown = aim.shown;
    expect(shown.facing).toBe(1);
    expect(shown.roll).toBeCloseTo(startRoll, 0);
    expect(shown.yaw).toBeGreaterThan(0.9);
    // Midway it faces the camera, straightened, as the mirror changes.
    while (aim.turnProgress < 0.5) aim.update(-4, 10, undefined, false, 1 / 1000);
    shown = aim.shown;
    expect(shown.yaw).toBeLessThan(0.1);
    expect(Math.abs(shown.roll)).toBeLessThan(0.05);
    expect(shown.steady).toBeLessThan(0.05);
    // Then it ends side-on, facing the new way.
    for (let t = 0; t < TURN_SECONDS; t += 1 / 60) aim.update(-4, 10, undefined, false, 1 / 60);
    shown = aim.shown;
    expect(shown.facing).toBe(-1);
    expect(shown.yaw).toBe(1);
    expect(shown.steady).toBe(1);
  });

  test('stays facing an opponent stacked just behind, straight above or below', () => {
    const aim = new FighterAim(1);
    aim.update(3, 20, undefined, true, 0);
    aim.update(-3, 20, undefined, false, 1 / 60);
    expect(aim.facing).toBe(1);
    aim.update(-8, 20, undefined, false, 1 / 60);
    expect(aim.facing).toBe(-1);
  });

  test('holds the facing through an attack and aims the thrust instead', () => {
    const aim = new FighterAim(1);
    aim.update(10, 0, undefined, true, 0);
    aim.update(-10, 0, rad(-70), false, 1 / 60);
    expect(aim.facing).toBe(1);
    for (let i = 0; i < 120; i += 1) aim.update(10, 0, rad(-70), false, 1 / 60);
    expect(deg(aim.roll)).toBeCloseTo(70, 1);
  });

  test('leans only part way in neutral and lets the head look the rest', () => {
    const aim = new FighterAim(1);
    aim.update(1.5, 20, undefined, true, 0);
    expect(deg(aim.roll)).toBeCloseTo(60);
    expect(deg(aim.look)).toBeGreaterThan(80);
  });

  test('leans into movement: forward when advancing, back when retreating', () => {
    expect(deg(leanRoll(1, 0, 1, 0))).toBeCloseTo(-14);
    expect(deg(leanRoll(1, 0, -1, 0))).toBeCloseTo(14);
    expect(deg(leanRoll(-1, 0, -1, 0))).toBeCloseTo(14);
    expect(leanRoll(1, 0, 0, 1)).toBeCloseTo(0);
    // Boosts lean further, up to a limit.
    expect(deg(leanRoll(1, 0, 3, 0))).toBeCloseTo(-21);
  });
});

describe('Orbit aiming', () => {
  const view: OrbitView = { elevation: rad(25), pitch: rad(26), sideTurn: rad(62) };
  /** Settle on an opponent `dx, dy` away. */
  function settled(dx: number, dy: number, facing = 1, thrust?: BodyDirection): FighterAim {
    const aim = new FighterAim(facing);
    aim.updateOrbit(dx, dy, thrust, true, 0, view);
    for (let i = 0; i < 120; i += 1) aim.updateOrbit(dx, dy, thrust, false, 1 / 60, view);
    return aim;
  }
  /**
   * The model's chest as drawn, in the camera's frame, built the way FighterRig builds it:
   * roll about the view axis, tip toward the viewer, then the model's signed turn.
   */
  function chest(aim: FighterAim): THREE.Vector3 {
    const { facing, roll, yaw, orbit, through } = aim.shown;
    const turn = orbitModelTurn(view.sideTurn, orbit, yaw, through);
    return new THREE.Vector3(facing * Math.sin(turn), 0, Math.cos(turn))
      .applyAxisAngle(new THREE.Vector3(1, 0, 0), view.elevation)
      .applyAxisAngle(new THREE.Vector3(0, 0, 1), roll);
  }

  test('turns in depth by just enough to point the facing at a screen angle', () => {
    expect(orbitYaw(0, view.elevation)).toBeCloseTo(0);
    expect(deg(orbitFacingAngle(orbitYaw(rad(20), view.elevation), view.elevation))).toBeCloseTo(20);
    expect(deg(orbitFacingAngle(orbitYaw(rad(-10), view.elevation), view.elevation))).toBeCloseTo(-10);
    // Straight up or down would mean square to the camera, so the turn stops short.
    expect(orbitYaw(rad(90), view.elevation)).toBeCloseTo(ORBIT_BACK_LIMIT);
    expect(orbitYaw(rad(-90), view.elevation)).toBeCloseTo(-ORBIT_FRONT_LIMIT);
    // The facing as a body direction agrees, mirrored or not.
    expect(orbitScreenAngle({ x: 1, y: 0, z: 0 }, 1, 0.7, view)).toBeCloseTo(orbitFacingAngle(0.7, view.elevation));
  });

  test('a glide can limit front-on foreshortening without changing attack aim', () => {
    for (const facing of [1, -1]) {
      const aim = new FighterAim(facing);
      const glide = { ...view, frontLimit: rad(6) };
      aim.updateOrbit(8 * facing, -14, undefined, true, 0, glide);
      expect(aim.orbit).toBeCloseTo(-glide.frontLimit);
      expect(aim.facing).toBe(facing);
      aim.updateOrbit(8 * facing, -14, { x: 1, y: 0, z: 0 }, true, 0, view);
      expect(aim.orbit).toBeCloseTo(-ORBIT_FRONT_LIMIT);
    }
  });

  test('side by side, neither turns in depth nor leans', () => {
    for (const [dx, facing] of [[12, 1], [-12, -1]]) {
      const aim = settled(dx, 0, facing);
      expect(aim.orbit).toBeCloseTo(0);
      expect(aim.roll).toBeCloseTo(0);
      expect(aim.headTurn).toBeCloseTo(0);
    }
  });

  test('stacked, turns its back or front partway and leans, never lying flat', () => {
    // Below the opponent: back toward the camera, at the limit.
    const below = settled(0.5, 20);
    expect(below.orbit).toBeCloseTo(ORBIT_BACK_LIMIT, 2);
    // Above: front toward the camera, at its own limit.
    const above = settled(0.5, -20);
    expect(above.orbit).toBeCloseTo(-ORBIT_FRONT_LIMIT, 2);
    for (const [aim, dy] of [[below, 20], [above, -20]] as const) {
      // Always some lean, but the body stays nearer upright than flat (classic leans 60).
      expect(Math.abs(deg(aim.roll))).toBeGreaterThan(5);
      expect(Math.abs(aim.roll)).toBeLessThanOrEqual(ORBIT_LEAN_LIMIT + 1e-6);
      // The head looks the rest of the way, straight up or down the screen.
      const facingShown = aim.roll + orbitFacingAngle(aim.orbit, view.elevation);
      expect(deg(facingShown + aim.headTurn)).toBeCloseTo(deg(Math.atan2(dy * Math.cos(view.pitch), 0.5)), 1);
    }
    // Leaning toward the opponent: back for one climbing above, forward for one diving below.
    expect(below.roll).toBeGreaterThan(0);
    expect(above.roll).toBeLessThan(0);
  });

  test('carries on smoothly as the opponent crosses over, the lean switching sides', () => {
    const aim = new FighterAim(1);
    aim.updateOrbit(6, 18, undefined, true, 0, view);
    const dt = 1 / 240;
    let previous = chest(aim);
    let largestStep = 0;
    let mostAway = 1;
    const leanBefore = aim.roll;
    for (let t = 0; t < 1.5; t += dt) {
      // The opponent passes overhead, right to left.
      aim.updateOrbit(6 - 12 * Math.min(1, t / 0.8), 18, undefined, false, dt, view);
      const now = chest(aim);
      largestStep = Math.max(largestStep, deg(now.angleTo(previous)));
      mostAway = Math.min(mostAway, now.z);
      previous = now;
      expect(Math.abs(aim.shown.roll)).toBeLessThanOrEqual(ORBIT_LEAN_LIMIT + 1e-6);
    }
    expect(aim.facing).toBe(-1);
    // Turned away from the camera, it swings round through its back, never popping.
    expect(mostAway).toBeLessThan(-0.85);
    expect(largestStep).toBeLessThan(6);
    // Still turned away, now leaning the other way.
    expect(aim.orbit).toBeCloseTo(ORBIT_BACK_LIMIT, 1);
    expect(Math.sign(aim.roll)).toBe(-Math.sign(leanBefore));
  });

  test('a crossing during a strike turns the rig without rolling over or snapping to the other side', () => {
    const thrust = { x: 0.68, y: -0.28, z: 0.68 };
    const aim = settled(10, 18, 1, thrust);
    for (let i = 0; i < 30; i += 1) {
      const previous = chest(aim);
      aim.updateOrbit(-12, -4, thrust, false, 1 / 60, view);
      expect(deg(previous.angleTo(chest(aim)))).toBeLessThan(30);
      expect(Math.abs(deg(aim.shown.roll))).toBeLessThanOrEqual(60);
    }
    expect(aim.shown.facing).toBe(-1);
    expect(aim.turnProgress).toBe(1);
    expect(Math.abs(deg(settled(1, 16, 1, thrust).roll))).toBeCloseTo(60);
  });

  test('an off-centre thrust tracks reachable opponents on either side of the rig', () => {
    const thrust = new THREE.Vector3(0.66, -0.02, 0.75).normalize();
    for (const [dx, dy, facing] of [[12, 0, 1], [8, 9, 1], [2, -16, 1], [-12, 4, -1], [-12, 0, -1]]) {
      const aim = settled(dx, dy, facing, thrust);
      // Build the same hierarchy as FighterRig. Undo the right-facing
      // reference rotation before applying the actual turn in depth.
      const aimGroup = new THREE.Object3D();
      aimGroup.quaternion.setFromAxisAngle(new THREE.Vector3(1, 0, 0), view.pitch)
        .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), aim.roll))
        .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), view.elevation));
      const model = new THREE.Object3D();
      model.rotation.y = aim.facing * (view.sideTurn + aim.orbit);
      aimGroup.add(model);
      aimGroup.updateMatrixWorld(true);
      const world = thrust.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), -view.sideTurn).transformDirection(model.matrixWorld);
      // As the camera sees it: screen up is the arena's +y tipped toward the viewer.
      const screenUp = new THREE.Vector3(0, Math.cos(view.pitch), Math.sin(view.pitch));
      const drawn = Math.atan2(world.dot(screenUp), world.x);
      expect(deg(wrapAngle(drawn - Math.atan2(dy * Math.cos(view.pitch), dx)))).toBeCloseTo(0, 0);
      expect(deg(wrapAngle(orbitScreenAngle(thrust, aim.facing, aim.orbit, view) + aim.roll - drawn))).toBeCloseTo(0, 1);
    }
  });
});
