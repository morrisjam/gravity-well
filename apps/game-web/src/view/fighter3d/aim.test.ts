import { describe, expect, test } from 'vitest';
import { FighterAim, TURN_SECONDS, approachAngle, bodyRoll, leanRoll, thrustRoll, wrapAngle } from './aim';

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
