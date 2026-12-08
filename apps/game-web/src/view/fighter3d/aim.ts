// Aiming for rigged fighters. Bodies roll about the camera's view axis so fighters face
// each other wherever they are in the arena, and attacks roll further so the lance's
// thrust, measured from the clip, points at the opponent. Angles are radians in the
// arena plane; `facing` is +1 (model faces +x) or -1 (mirrored to face -x).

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

/** Facing flips only past this horizontal gap, like the sprite renderer, to avoid flicker. */
const FACING_DEAD_ZONE = 2;
/** Closer than this the direction to the opponent is noise, so aim holds. */
const AIM_MIN_DISTANCE = 1.2;
/** Turn rates (per second): the head leads, the body follows, attacks snap round. */
const HEAD_TURN_RATE = 22;
const BODY_TURN_RATE = 8;
const ATTACK_TURN_RATE = 16;
/**
 * Outside attacks the body only leans this far toward the opponent; the head turns the
 * rest of the way. Fully rolled bodies read as lying down in neutral.
 */
const NEUTRAL_ROLL_LIMIT = Math.PI / 4;
/** Lean into movement along the facing: full lean at this speed, up to this angle. */
const LEAN_SPEED = 40;
const MAX_LEAN = (18 * Math.PI) / 180;

/**
 * Roll that leans the body into its movement: head forward when advancing, back when
 * retreating. `vx, vy` is the fighter's velocity.
 */
export function leanRoll(facing: number, roll: number, vx: number, vy: number): number {
  const sign = facing < 0 ? -1 : 1;
  const along = sign * (vx * Math.cos(roll) + vy * Math.sin(roll));
  return -sign * Math.max(-1, Math.min(1, along / LEAN_SPEED)) * MAX_LEAN;
}

/**
 * One fighter's aim: facing, body roll and head look toward the opponent. The body rolls
 * to face them, or during an attack rolls so the lance's thrust lands on them, while the
 * head turns faster and leads it round. Presentation only; reset on rewinds.
 */
export class FighterAim {
  facing: number;
  /** Body roll and head look, as rolls in the arena plane. */
  roll = 0;
  look = 0;
  /** Roll toward the opponent, before leaning into movement. */
  private aimTarget = 0;
  private lookTarget = 0;

  constructor(private readonly defaultFacing: number) {
    this.facing = defaultFacing;
  }

  /** Head turn relative to the body. */
  get headTurn(): number {
    return wrapAngle(this.look - this.roll);
  }

  /**
   * `dx, dy` to the opponent; `thrust` is the current clip's thrust angle when it is an
   * attack. `snap` jumps straight to the targets (first frame, rewinds). `vx, vy` is the
   * fighter's own velocity, for leaning into movement.
   */
  update(dx: number, dy: number, thrust: number | undefined, snap: boolean, dt: number, vx = 0, vy = 0): void {
    if (snap) this.facing = this.defaultFacing;
    // Facing only flips between attacks. Carrying the roll half a turn keeps the facing
    // direction continuous; only the mirror changes.
    if (thrust === undefined && Math.abs(dx) > FACING_DEAD_ZONE && Math.sign(dx) !== this.facing) {
      this.facing = Math.sign(dx);
      this.roll = wrapAngle(this.roll + Math.PI);
      this.look = wrapAngle(this.look + Math.PI);
    }
    if (Math.hypot(dx, dy) > AIM_MIN_DISTANCE) {
      this.aimTarget = thrust === undefined
        ? Math.max(-NEUTRAL_ROLL_LIMIT, Math.min(NEUTRAL_ROLL_LIMIT, bodyRoll(this.facing, dx, dy)))
        : thrustRoll(this.facing, dx, dy, thrust);
      // Outside attacks the head looks straight at the opponent, past the body's limit.
      this.lookTarget = thrust === undefined ? wrapAngle(Math.atan2(this.facing * dy, this.facing * dx)) : this.aimTarget;
    }
    // Attacks aim exactly; otherwise the body leans into its movement.
    const rollTarget = thrust === undefined ? this.aimTarget + leanRoll(this.facing, this.roll, vx, vy) : this.aimTarget;
    if (snap) {
      this.roll = rollTarget;
      this.look = this.lookTarget;
      return;
    }
    this.roll = approachAngle(this.roll, rollTarget, thrust === undefined ? BODY_TURN_RATE : ATTACK_TURN_RATE, dt);
    this.look = approachAngle(this.look, this.lookTarget, HEAD_TURN_RATE, dt);
  }
}
