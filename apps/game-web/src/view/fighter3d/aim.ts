// Aiming for rigged fighters. Bodies roll about the camera's view axis so fighters face
// each other wherever they are in the arena, and attacks roll further so the lance's
// thrust, measured from the clip, points at the opponent. Angles are radians in the
// arena plane; `facing` is +1 (model faces +x) or -1 (model faces -x).

/** Wrap an angle into (-PI, PI]. */
export function wrapAngle(angle: number): number {
  return Math.atan2(Math.sin(angle), Math.cos(angle));
}

/**
 * Body roll that points a fighter's facing at an opponent `dx, dy` away. Kept within a
 * quarter turn either way, so an opponent just behind (inside the facing dead zone)
 * reads as straight above or below rather than flipping the fighter upside down.
 */
export function bodyRoll(facing: number, dx: number, dy: number): number {
  const sign = facing < 0 ? -1 : 1;
  return Math.atan2(sign * dy, Math.max(0, sign * dx));
}

/**
 * Roll that points an attack at the opponent: `thrust` is the lance's angle at impact in
 * the unmirrored clip, measured from the facing direction.
 */
export function thrustRoll(facing: number, dx: number, dy: number, thrust: number): number {
  const sign = facing < 0 ? -1 : 1;
  return wrapAngle(Math.atan2(sign * dy, sign * dx) - sign * thrust);
}

/** Ease `current` toward `target` along the shorter way round, at `rate` per second. */
export function approachAngle(current: number, target: number, rate: number, dt: number): number {
  return wrapAngle(current + wrapAngle(target - current) * (1 - Math.exp(-rate * dt)));
}

/**
 * Facing flips only once the opponent is clearly behind: past this horizontal gap, and
 * past this fraction of their distance (about 15 degrees behind straight up or down), so
 * fighters stacked one above the other don't flip back and forth.
 */
const FACING_DEAD_ZONE = 2;
const FACING_BEHIND = 0.26;
/** A flip plays as a turn: the body swings round through facing the camera. */
export const TURN_SECONDS = 0.2;
/** Closer than this the direction to the opponent is noise, so aim holds. */
const AIM_MIN_DISTANCE = 1.2;
/** Turn rates (per second): the head leads, the body follows, attacks snap round. */
const HEAD_TURN_RATE = 22;
const BODY_TURN_RATE = 8;
const ATTACK_TURN_RATE = 16;
/** Limit a sudden change of target during a close pass or arena wrap. */
const ORBIT_MAX_RATE = Math.PI * 3;
/**
 * Outside attacks the body only leans this far toward the opponent; the head turns the
 * rest of the way. Fully rolled bodies read as lying down in neutral, but an opponent
 * above or below is met diving or climbing.
 */
const NEUTRAL_ROLL_LIMIT = Math.PI / 3;
/** Lean per unit of movement intent (1 is a full-speed walk), and the most intent counted. */
const LEAN_PER_INTENT = (14 * Math.PI) / 180;
const MAX_INTENT = 1.5;

/**
 * Roll that leans the body into its movement: head forward when advancing, back when
 * retreating. `ix, iy` is the movement intent, 1 at a full-speed walk (see sway.ts).
 */
export function leanRoll(facing: number, roll: number, ix: number, iy: number): number {
  const sign = facing < 0 ? -1 : 1;
  const along = sign * (ix * Math.cos(roll) + iy * Math.sin(roll));
  return -sign * Math.max(-MAX_INTENT, Math.min(MAX_INTENT, along)) * LEAN_PER_INTENT;
}

// Orbit orientation (the default; preferences.ts). Rather than rolling flat toward an
// opponent above or below, a fighter stands up in the camera's frame, seen from a little
// above, and turns about its own up to face them in depth: its back to the camera to face
// up the screen, its front to face down, as if the two circled a point between them. The
// turn stops short of straight away from or toward the camera and a lean in the screen
// makes up some of the rest, so a fighter is never upright square to the camera nor lying
// flat. Orbit angles are in the camera's frame (x right, y screen up, z toward the viewer).

/**
 * Most the facing turns into the screen (back to the camera) or out of it (front to it).
 * The model already turns its chest 28 degrees toward the camera (fighterRig.ts), so it
 * has less room to turn toward it: these leave the chest at least 32 degrees short of
 * square to the camera, and 58 short of square away from it.
 */
export const ORBIT_BACK_LIMIT = (60 * Math.PI) / 180;
export const ORBIT_FRONT_LIMIT = (30 * Math.PI) / 180;
/** Outside attacks the lean stops here; the head looks the rest of the way. */
export const ORBIT_LEAN_LIMIT = (30 * Math.PI) / 180;

/** How the camera sees a fighter, for Orbit aiming. */
export interface OrbitView {
  /** How far the fighter's up tips toward the viewer, in the camera's frame. */
  elevation: number;
  /** The camera's pitch: screen up is the arena's +y tipped this far toward the viewer. */
  pitch: number;
  /** The model's turn from facing the camera when side-on: its three-quarter view. */
  sideTurn: number;
  /** A forward-leaning pose can need a more side-on view to stay legible. */
  frontLimit?: number;
  backLimit?: number;
}

/** A direction in the fighter's unmirrored frame: x along the facing, y up, z toward the viewer. */
export interface BodyDirection {
  x: number;
  y: number;
  z: number;
}

/**
 * Screen angle of a thrust measured in the right-facing three-quarter pose.
 * Undo that pose before turning to the left. Reflecting the measurement
 * would put a single wing or an off-centre weapon on the wrong side.
 */
export function orbitScreenAngle(direction: BodyDirection, facing: number, yaw: number, view: OrbitView): number {
  const turn = facing < 0 ? -2 * view.sideTurn - yaw : yaw;
  const x = direction.x * Math.cos(turn) + direction.z * Math.sin(turn);
  const z = direction.z * Math.cos(turn) - direction.x * Math.sin(turn);
  return Math.atan2(direction.y * Math.cos(view.elevation) - z * Math.sin(view.elevation), x);
}

/** Screen angle, from side-on toward screen up, of a facing turned `yaw` into the screen. */
export function orbitFacingAngle(yaw: number, elevation: number): number {
  return Math.atan2(Math.sin(yaw) * Math.sin(elevation), Math.cos(yaw));
}

/** The turn into the screen that points the facing at screen angle `angle` (from side-on), within the limits. */
export function orbitYaw(angle: number, elevation: number, frontLimit = ORBIT_FRONT_LIMIT, backLimit = ORBIT_BACK_LIMIT): number {
  const yaw = Math.atan2(Math.sin(angle), Math.cos(angle) * Math.sin(elevation));
  return Math.max(-frontLimit, Math.min(backLimit, yaw));
}

/**
 * The model's turn from facing the camera, as drawn: its three-quarter `sideTurn` plus the
 * facing's `yaw`, scaled by `scale` toward `through` (0, facing the camera, or PI, facing
 * away), where the two facings meet (see FighterAim.shown).
 */
export function orbitModelTurn(sideTurn: number, yaw: number, scale: number, through: number): number {
  return through + (sideTurn + yaw - through) * scale;
}

/**
 * One fighter's aim: facing, body roll and head look toward the opponent. The body rolls
 * to face them, or during an attack rolls so the lance's thrust lands on them, while the
 * head turns faster and leads it round. Presentation only; reset on rewinds.
 */
export class FighterAim {
  facing: number;
  /** Body roll and head look, as rolls in the arena plane (Orbit: in the screen). */
  roll = 0;
  look = 0;
  /** Orbit only: the facing's turn into the screen, positive turning the back to the camera. */
  orbit = 0;
  /** Roll toward the opponent, before leaning into movement. */
  private aimTarget = 0;
  private lookTarget = 0;
  private orbitTarget = 0;
  /** Orbit only: the turned facing's screen angle, as a roll, which the head turns from. */
  private facingOffset = 0;
  /** The facing before the last flip, and time since it, while the turn plays. */
  private turnFrom = 0;
  private turnTime = Infinity;
  /** Orbit only: 0 or PI, whether the current turn swings round through the front or the back. */
  private turnThrough = 0;
  private orbitAtTurn: { yaw: number; roll: number; head: number } | null = null;

  constructor(private readonly defaultFacing: number) {
    this.facing = defaultFacing;
  }

  /** Head turn relative to the body. */
  get headTurn(): number {
    return wrapAngle(this.look - this.roll - this.facingOffset);
  }

  /** How far through the current turn, 1 when not turning. */
  get turnProgress(): number {
    return Math.min(1, this.turnTime / TURN_SECONDS);
  }

  /**
   * The aim as drawn. A turn swings the body round through facing the camera: the first
   * half still shows the old facing, mirrored back from the new aim, and the roll and
   * head turn straighten toward the middle, where the mirror changes unseen. `yaw` scales
   * the model's three-quarter turn: 1 side-on, 0 facing the camera. `steady` is 1 outside
   * turns and 0 at their middle, for anything else that should straighten with them.
   * In Orbit, `orbit` is the facing's turn into the screen and `through` where the turn
   * swings round: PI, facing away, for a fighter already turned past side-on.
   */
  get shown(): { facing: number; roll: number; headTurn: number; yaw: number; steady: number; orbit: number; through: number } {
    const progress = this.turnProgress;
    if (progress >= 1) return { facing: this.facing, roll: this.roll, headTurn: this.headTurn, yaw: 1, steady: 1, orbit: this.orbit, through: 0 };
    const before = progress < 0.5 ? -1 : 1;
    const outgoing = progress < 0.5 ? this.orbitAtTurn : null;
    const steady = this.orbitAtTurn ? Math.abs(1 - 2 * progress) : 1 - Math.sin(Math.PI * progress);
    return {
      facing: progress < 0.5 ? this.turnFrom : this.facing,
      roll: (outgoing?.roll ?? before * this.roll) * steady,
      headTurn: (outgoing?.head ?? before * this.headTurn) * steady,
      yaw: this.orbitAtTurn ? steady : Math.abs(Math.cos(Math.PI * progress)),
      steady,
      orbit: outgoing?.yaw ?? this.orbit,
      through: this.turnThrough,
    };
  }

  /**
   * Turn once the opponent is clearly behind. Only Classic locks the
   * facing during a strike. A turn in progress always finishes first.
   */
  private turnToward(dx: number, dy: number, attacking: boolean, snap: boolean, dt: number): boolean {
    if (snap) {
      this.facing = this.defaultFacing;
      this.turnTime = Infinity;
    }
    this.turnTime += dt;
    // Attacks finish any turn at once, so the thrust aims from the new facing.
    if (attacking) this.turnTime = Infinity;
    const behind = -this.facing * dx;
    if (!attacking && this.turnProgress >= 1 && behind > Math.max(FACING_DEAD_ZONE, FACING_BEHIND * Math.hypot(dx, dy))) {
      this.turnFrom = this.facing;
      this.turnTime = snap ? Infinity : 0;
      this.facing = -this.facing;
      this.roll = -this.roll;
      this.look = -this.look;
      return true;
    }
    return false;
  }

  /**
   * `dx, dy` to the opponent; `thrust` is the current clip's thrust angle when it is an
   * attack. `snap` jumps straight to the targets (first frame, rewinds). `ix, iy` is the
   * fighter's movement intent, for leaning into movement.
   */
  update(dx: number, dy: number, thrust: number | undefined, snap: boolean, dt: number, ix = 0, iy = 0): void {
    // The classic aim is by roll alone.
    this.orbit = 0;
    this.orbitAtTurn = null;
    this.facingOffset = 0;
    this.turnToward(dx, dy, thrust !== undefined, snap, dt);
    if (Math.hypot(dx, dy) > AIM_MIN_DISTANCE) {
      this.aimTarget = thrust === undefined
        ? Math.max(-NEUTRAL_ROLL_LIMIT, Math.min(NEUTRAL_ROLL_LIMIT, bodyRoll(this.facing, dx, dy)))
        : thrustRoll(this.facing, dx, dy, thrust);
      // Outside attacks the head looks straight at the opponent, past the body's limit.
      this.lookTarget = thrust === undefined ? wrapAngle(Math.atan2(this.facing * dy, this.facing * dx)) : this.aimTarget;
    }
    // Attacks aim exactly; otherwise the body leans into its movement.
    const rollTarget = thrust === undefined ? this.aimTarget + leanRoll(this.facing, this.roll, ix, iy) : this.aimTarget;
    if (snap) {
      this.roll = rollTarget;
      this.look = this.lookTarget;
      return;
    }
    this.roll = approachAngle(this.roll, rollTarget, thrust === undefined ? BODY_TURN_RATE : ATTACK_TURN_RATE, dt);
    this.look = approachAngle(this.look, this.lookTarget, HEAD_TURN_RATE, dt);
  }

  /**
   * Orbit's `update`: the body turns in depth toward the opponent and leans in the screen
   * (rolls about the camera's view axis) for the rest, up to a limit outside attacks. In an
   * attack `thrust` is the lance's direction at impact in the body (fighterRig.ts
   * thrustDirection). Aim along it up to the body's roll limit.
   */
  updateOrbit(dx: number, dy: number, thrust: BodyDirection | undefined, snap: boolean, dt: number, view: OrbitView, ix = 0, iy = 0): void {
    const head = this.headTurn;
    const turning = this.turnToward(dx, dy, false, snap, dt);
    // turnToward has reflected the internal roll into the new facing.
    // Keep the actual outgoing pose until the chest reaches mid-turn.
    if (turning) this.orbitAtTurn = { yaw: this.orbit, roll: -this.roll, head };
    const { elevation } = view;
    // The camera's pitch foreshortens the arena's y on screen.
    const sy = dy * Math.cos(view.pitch);
    if (Math.hypot(dx, dy) > AIM_MIN_DISTANCE) {
      // From side-on toward screen up; an opponent just behind reads as straight above or below.
      const angle = Math.atan2(sy, Math.max(0, this.facing * dx));
      this.orbitTarget = orbitYaw(angle, elevation, view.frontLimit, view.backLimit);
      // A wrap can change both sides and height. Choose the shorter arc
      // using both ends of the turn and keep it for the entire crossover.
      if (turning) this.turnThrough = 2 * view.sideTurn + this.orbit + this.orbitTarget > Math.PI ? Math.PI : 0;
      const turned = orbitFacingAngle(this.orbitTarget, elevation);
      if (!thrust) {
        this.aimTarget = this.facing * Math.max(-ORBIT_LEAN_LIMIT, Math.min(ORBIT_LEAN_LIMIT, angle - turned));
      } else {
        const correction = wrapAngle(Math.atan2(sy, dx) - orbitScreenAngle(thrust, this.facing, this.orbitTarget, view));
        // The line of an off-axis weapon can point nearly into the lens.
        // Keep the pelvis below the shoulders even then.
        this.aimTarget = Math.max(-NEUTRAL_ROLL_LIMIT, Math.min(NEUTRAL_ROLL_LIMIT, correction));
      }
      // Outside attacks the head looks straight at the opponent; in them, along the body.
      this.lookTarget = thrust === undefined
        ? wrapAngle(Math.atan2(this.facing * sy, this.facing * dx))
        : wrapAngle(this.aimTarget + this.facing * turned);
    }
    const facingAngle = this.facing * orbitFacingAngle(this.orbit, elevation);
    const rollTarget = thrust === undefined ? this.aimTarget + leanRoll(this.facing, this.roll + facingAngle, ix, iy) : this.aimTarget;
    if (snap) {
      this.orbit = this.orbitTarget;
      this.roll = rollTarget;
      this.look = this.lookTarget;
    } else {
      const rate = thrust === undefined ? BODY_TURN_RATE : ATTACK_TURN_RATE;
      const step = ORBIT_MAX_RATE * dt;
      const ease = 1 - Math.exp(-rate * dt);
      this.orbit += Math.max(-step, Math.min(step, (this.orbitTarget - this.orbit) * ease));
      this.roll += Math.max(-step, Math.min(step, (rollTarget - this.roll) * ease));
      this.look = approachAngle(this.look, this.lookTarget, HEAD_TURN_RATE, dt);
    }
    this.facingOffset = this.facing * orbitFacingAngle(this.orbit, elevation);
  }
}
