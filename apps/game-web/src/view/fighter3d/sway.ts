// Secondary motion for rigged fighters. The fighter's movement drives a lightly damped
// spring, so bodies lean into where they are heading, lag a beat when they set off and
// overshoot a little when they stop, while legs, feet and wings trail (FighterRig.setSway).
// Presentation only: it reads the fighter's tracked velocity, not the sim.

/** A full-speed walk, in arena units per second: movement intent 1. */
export const WALK_SPEED = 23;
/** Most intent counted, so boosts lean further than walks but not without limit. */
const MAX_INTENT = 1.5;
/** Spring frequency (radians per second) and damping ratio: a quick lean, a small overshoot. */
const FREQUENCY = 13;
const DAMPING = 0.5;
/** How fast the sway hands the body to and from the clip (per second). */
const HANDOVER_RATE = 8;
const MAX_STEP = 1 / 60;

/** Movement intent from a velocity: 1 at a full-speed walk, capped at MAX_INTENT. */
export function movementIntent(vx: number, vy: number): { x: number; y: number } {
  const speed = Math.hypot(vx, vy) / WALK_SPEED;
  const scale = speed > MAX_INTENT ? MAX_INTENT / speed : 1;
  return { x: (vx / WALK_SPEED) * scale, y: (vy / WALK_SPEED) * scale };
}

export class MotionSway {
  /** Spring-lagged movement intent in the arena plane, already faded by `weight`. */
  readonly intent = { x: 0, y: 0 };
  private readonly lagged = { x: 0, y: 0 };
  private readonly rate = { x: 0, y: 0 };
  /** 1 in free movement, 0 while a clip owns the body (attacks, launches, recovery). */
  private weight = 0;

  /**
   * `vx, vy` is the fighter's velocity; `free` whether it is moving under its own power.
   * `snap` settles at once (first frame, rewinds).
   */
  update(vx: number, vy: number, free: boolean, dt: number, snap = false): void {
    const target = free ? movementIntent(vx, vy) : { x: 0, y: 0 };
    if (snap) {
      this.lagged.x = target.x;
      this.lagged.y = target.y;
      this.rate.x = 0;
      this.rate.y = 0;
      this.weight = free ? 1 : 0;
    } else {
      // Semi-implicit Euler in small steps stays stable through long frames.
      for (let left = dt; left > 1e-6; left -= MAX_STEP) {
        const step = Math.min(MAX_STEP, left);
        for (const axis of ['x', 'y'] as const) {
          const pull = FREQUENCY * FREQUENCY * (target[axis] - this.lagged[axis]) - 2 * DAMPING * FREQUENCY * this.rate[axis];
          this.rate[axis] += pull * step;
          this.lagged[axis] += this.rate[axis] * step;
        }
      }
      this.weight += ((free ? 1 : 0) - this.weight) * (1 - Math.exp(-HANDOVER_RATE * dt));
    }
    this.intent.x = this.lagged.x * this.weight;
    this.intent.y = this.lagged.y * this.weight;
  }
}
