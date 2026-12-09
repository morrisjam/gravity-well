import * as THREE from 'three';

// The wall skim. Near the rim the well's funnel is shallow, so a fighter dunked there, or
// falling down the funnel at the end of a round, can be driven partly into its sloping
// wall. These find where the body meets the wall and which way it is travelling along it,
// for the sparks and glint that show it scraping (fighterFx.ts setWallSkim). Pure maths
// over world positions and game time, so rewinds and replays skim the same way. The
// simulation never sees any of it.

/** How deep the surface lies below the arena plane at a radius (lighting.ts fighterWell). */
export type SurfaceDepth = (radius: number) => number;

/**
 * Seconds a skim must have been clear of the wall before touching it again counts as a
 * new strike, with its flash; a contact that drops for less carries on as the same skim.
 */
export const WALL_SKIM_COOLDOWN = 0.3;
/** Faster than this between frames (world units a second) is a wrap or a rewind, not travel. */
const MAX_PLAUSIBLE_SPEED = 220;
/** How quickly the body's velocity and the contact point follow their raw values. */
const VELOCITY_RATE = 20;
const POINT_RATE = 18;
/** Below this speed along the wall, the skim runs downhill into the well instead. */
const MIN_TRAVEL_SPEED = 1;

/** Height of a point above the well's surface: negative inside the wall. */
export function heightAboveWall(point: THREE.Vector3, surfaceDepth: SurfaceDepth): number {
  return point.z + surfaceDepth(Math.hypot(point.x, point.y));
}

/** The wall's unit normal, out of the wall (up, and in toward the throat on the funnel). */
export function wallNormal(x: number, y: number, surfaceDepth: SurfaceDepth, target: THREE.Vector3): THREE.Vector3 {
  const radius = Math.hypot(x, y);
  const step = 0.5;
  const at = Math.max(radius, step);
  const slope = (surfaceDepth(at + step) - surfaceDepth(at - step)) / (2 * step);
  if (radius < 1e-6) return target.set(0, 0, 1);
  return target.set((slope * x) / radius, (slope * y) / radius, 1).normalize();
}

export interface WallContact {
  /** Where the body crosses the wall, on its surface. */
  readonly point: THREE.Vector3;
  /** The wall's normal there. */
  readonly normal: THREE.Vector3;
  /** How far the deepest part of the body is inside the wall; negative within the skin. */
  depth: number;
}

const crossing = new THREE.Vector3();

export function createWallContact(): WallContact {
  return { point: new THREE.Vector3(), normal: new THREE.Vector3(), depth: 0 };
}

/**
 * Whether the body meets the wall, from its centre and points over its surface (anchors on
 * the head, chest, back, feet, wing and weapon), each counted `skin` thick. A body clear
 * of the wall, or one that has sunk wholly through it, meets nothing. The contact is where
 * the body cuts the surface: for each point in the wall (or within its skin of it), where
 * the line out to it from the centre (or, once the centre is under, the highest point)
 * crosses the surface, averaged by how far each is in, so it slides from limb to limb
 * rather than jumping.
 */
export function findWallContact(
  centre: THREE.Vector3,
  probes: readonly THREE.Vector3[],
  surfaceDepth: SurfaceDepth,
  skin: number,
  target: WallContact,
): WallContact | null {
  const centreHeight = heightAboveWall(centre, surfaceDepth);
  let deepestHeight = centreHeight;
  let highest = centre;
  let highestHeight = centreHeight;
  for (const probe of probes) {
    const height = heightAboveWall(probe, surfaceDepth);
    if (height < deepestHeight) deepestHeight = height;
    if (height > highestHeight) {
      highest = probe;
      highestHeight = height;
    }
  }
  if (deepestHeight > skin || highestHeight < -skin) return null;
  const { point } = target;
  point.set(0, 0, 0);
  const [high, highHeight] = centreHeight > 0 ? [centre, centreHeight] : [highest, highestHeight];
  let total = 0;
  for (let i = -1; i < probes.length; i += 1) {
    const probe = i < 0 ? centre : probes[i];
    const height = i < 0 ? centreHeight : heightAboveWall(probe, surfaceDepth);
    if (height >= skin) continue;
    const weight = skin - height;
    if (height >= 0 || highHeight <= height) point.addScaledVector(probe, weight);
    else point.addScaledVector(crossing.lerpVectors(high, probe, highHeight / (highHeight - height)), weight);
    total += weight;
  }
  point.divideScalar(total);
  point.z = -surfaceDepth(Math.hypot(point.x, point.y));
  wallNormal(point.x, point.y, surfaceDepth, target.normal);
  target.depth = -deepestHeight;
  return target;
}

/** A frame of a skim: where it scrapes, which way and how fast. */
export interface WallSkimFrame {
  /** The contact on the wall's surface, eased so a switch between limbs doesn't jump. */
  readonly point: THREE.Vector3;
  readonly normal: THREE.Vector3;
  /** Unit direction of travel along the wall. */
  readonly travel: THREE.Vector3;
  /** The body's speed along the wall, and into it, in world units a second. */
  speed: number;
  impact: number;
  /** The first frame of a skim, after the cooldown: the strike that flashes. */
  first: boolean;
}

/**
 * Follows a body's contact with the wall from frame to frame: its velocity from the
 * centre's travel, the eased contact point, and whether a contact is a fresh strike or
 * the same skim carrying on (WALL_SKIM_COOLDOWN). A skim starts only once part of the body
 * is in the wall; once going, a graze within the skin carries it on, so a body brushing
 * the surface doesn't flicker. Reset on rewinds and seeks.
 */
export class WallSkim {
  private touching = false;
  /** Seconds since the body last met the wall. */
  private sinceContact = Infinity;
  private hasLast = false;
  private readonly lastCentre = new THREE.Vector3();
  private readonly velocity = new THREE.Vector3();
  private readonly raw = new THREE.Vector3();
  private readonly frame: WallSkimFrame = {
    point: new THREE.Vector3(), normal: new THREE.Vector3(), travel: new THREE.Vector3(), speed: 0, impact: 0, first: false,
  };

  /** Drop the skim and the body's velocity, for rewinds and seeks. */
  reset(): void {
    this.touching = false;
    this.sinceContact = Infinity;
    this.hasLast = false;
    this.velocity.set(0, 0, 0);
  }

  /**
   * Advance by `dt` seconds of game time with the body's centre and this frame's contact
   * (or null). Returns the skim this frame, or null when there is none to show. The first
   * frame after a reset only takes its bearings: a body already in the wall then carries
   * on skimming without a fresh strike, as the other effects don't refire after a rewind.
   */
  update(dt: number, centre: THREE.Vector3, contact: WallContact | null, surfaceDepth: SurfaceDepth): WallSkimFrame | null {
    const known = this.hasLast && dt > 0;
    if (known) {
      this.raw.subVectors(centre, this.lastCentre).divideScalar(dt);
      if (this.raw.length() < MAX_PLAUSIBLE_SPEED) this.velocity.lerp(this.raw, 1 - Math.exp(-VELOCITY_RATE * dt));
    }
    this.lastCentre.copy(centre);
    const firstLook = !this.hasLast;
    this.hasLast = true;
    const carrying = this.touching || this.sinceContact < WALL_SKIM_COOLDOWN;
    if (!contact || (!carrying && contact.depth < 0)) {
      if (dt > 0) this.sinceContact += dt;
      this.touching = false;
      return null;
    }
    const { frame } = this;
    const fresh = !carrying;
    if (fresh || firstLook) frame.point.copy(contact.point);
    else {
      frame.point.lerp(contact.point, 1 - Math.exp(-POINT_RATE * dt));
      frame.point.z = -surfaceDepth(Math.hypot(frame.point.x, frame.point.y));
    }
    wallNormal(frame.point.x, frame.point.y, surfaceDepth, frame.normal);
    this.touching = true;
    this.sinceContact = 0;
    if (firstLook || !known) return null;
    const into = this.velocity.dot(frame.normal);
    frame.impact = Math.max(0, -into);
    // Along the wall: the body's travel with the part into the wall taken out; with none
    // to speak of, downhill toward the throat.
    frame.travel.copy(this.velocity).addScaledVector(frame.normal, -into);
    frame.speed = frame.travel.length();
    if (frame.speed > MIN_TRAVEL_SPEED) frame.travel.divideScalar(frame.speed);
    else frame.travel.set(0, 0, -1).addScaledVector(frame.normal, frame.normal.z).normalize();
    frame.first = fresh;
    return frame;
  }
}
