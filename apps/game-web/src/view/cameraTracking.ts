import { ARENA_RADIUS, ARENA_WRAP_RADIUS } from '../sim/constants';

interface MutableCameraTrack {
  set(x: number, y: number): unknown;
}

export interface CameraFighterPosition {
  x: number;
  y: number;
}

const HALF_EXTENT = 5;
const LOW_Z = -5;
const HIGH_Z = 9;

/**
 * Bound a forecast pan to the part of the arena the lens can already see.
 * Invert the perspective fit below at the next paced distance. If the
 * feasible interval closes, centre the smallest safe frame on that axis.
 */
export function constrainCameraLead(
  center: CameraFighterPosition,
  a: CameraFighterPosition,
  b: CameraFighterPosition,
  pitch: number,
  verticalFovDegrees: number,
  aspect: number,
  distance: number,
): void {
  const sin = Math.sin(pitch);
  const cos = Math.cos(pitch);
  const slope = Math.tan(verticalFovDegrees * Math.PI / 360);
  const sy = slope * 0.76;
  const top = (sy * (distance - HIGH_Z * cos) - HIGH_Z * sin) / (cos - sy * sin);
  const backZ = sin > sy * cos ? LOW_Z : HIGH_Z;
  const bottom = (sy * (distance - backZ * cos) + backZ * sin) / (cos + sy * sin);
  const low = Math.max(a.y, b.y) + HALF_EXTENT - top;
  const high = Math.min(a.y, b.y) - HALF_EXTENT + bottom;
  // At contact the two bodies can separate in one tick. Keeping the old pan
  // when low crosses high makes the safety fit zoom past the required distance.
  center.y = low <= high
    ? Math.min(high, Math.max(low, center.y))
    : balancedCameraY(Math.min(a.y, b.y), Math.max(a.y, b.y), pitch, verticalFovDegrees, 0.76);

  const sx = slope * Math.max(0.1, aspect) * 0.91;
  const halfWidth = (y: number) =>
    sx * (distance + (y - HALF_EXTENT - center.y) * sin - HIGH_Z * cos) - HALF_EXTENT;
  const wa = halfWidth(a.y);
  const wb = halfWidth(b.y);
  const left = Math.max(a.x - wa, b.x - wb);
  const right = Math.min(a.x + wa, b.x + wb);
  // Both horizontal limits expand at the same rate as distance increases.
  center.x = left <= right ? Math.min(right, Math.max(left, center.x)) : (left + right) * 0.5;
}

// At a pitched camera's world-space midpoint the near fighter occupies
// more screen space. Equate the top and bottom distance requirements of
// the two bounding volumes to find the centre of the tightest vertical fit.
export function balancedCameraY(
  minY: number, maxY: number, pitch: number, verticalFovDegrees: number, inset: number,
): number {
  const slope = Math.tan(verticalFovDegrees * Math.PI / 360) * inset;
  const sin = Math.sin(pitch);
  const cos = Math.cos(pitch);
  const bottomZ = sin > slope * cos ? LOW_Z : HIGH_Z;
  const top = (maxY + HALF_EXTENT) * (cos - slope * sin) + HIGH_Z * (slope * cos + sin);
  const bottom = (minY - HALF_EXTENT) * (cos + slope * sin) - bottomZ * (slope * cos - sin);
  return (top + bottom) / (2 * cos);
}

// Fit a conservative character volume, not just the simulation point. The
// vertical inset also leaves room for the fuel HUD and bottom controls.
export function fitCombatCameraDistance(options: {
  players: readonly CameraFighterPosition[];
  center: CameraFighterPosition;
  pitchDegrees: number;
  verticalFovDegrees: number;
  aspect: number;
  minDistance: number;
  horizontalInset?: number;
  verticalInset?: number;
}): number {
  const pitch = options.pitchDegrees * Math.PI / 180;
  const sin = Math.sin(pitch);
  const cos = Math.cos(pitch);
  const verticalSlope = Math.tan(options.verticalFovDegrees * Math.PI / 360) * (options.verticalInset ?? 0.66);
  const horizontalSlope = Math.tan(options.verticalFovDegrees * Math.PI / 360)
    * Math.max(0.1, options.aspect) * (options.horizontalInset ?? 0.84);
  let distance = options.minDistance;
  for (const player of options.players) {
    for (const xOffset of [-HALF_EXTENT, HALF_EXTENT]) {
      for (const yOffset of [-HALF_EXTENT, HALF_EXTENT]) {
        for (const z of [LOW_Z, HIGH_Z]) {
          const x = player.x + xOffset - options.center.x;
          const y = player.y + yOffset - options.center.y;
          const forwardOffset = y * sin - z * cos;
          distance = Math.max(distance,
            Math.abs(x) / horizontalSlope - forwardOffset,
            Math.abs(y * cos + z * sin) / verticalSlope - forwardOffset);
        }
      }
    }
  }
  return distance;
}

export function cameraDampingAlpha(deltaSeconds: number, rate = 8): number {
  return 1 - Math.exp(-Math.max(0, deltaSeconds) * rate);
}

export interface CameraZoomState {
  distance: number;
  heldDistance: number;
  holdSeconds: number;
}

// Keep a wide shot through a wrap/re-engagement instead of chasing every
// separation change. The outer safety frame still wins over cosmetic easing.
export function advanceCameraZoom(
  previous: CameraZoomState | null,
  desiredDistance: number,
  safetyDistance: number,
  deltaSeconds: number,
  follow = 0,
  expandRate = 2.4,
  imminent = 0,
): CameraZoomState {
  if (!previous) {
    const distance = Math.max(desiredDistance, safetyDistance);
    return { distance, heldDistance: distance, holdSeconds: 0.65 };
  }
  const dt = Math.max(0, Math.min(0.1, deltaSeconds));
  let holdSeconds = Math.max(0, previous.holdSeconds - dt);
  let heldDistance = previous.heldDistance;
  if (desiredDistance >= heldDistance * 0.98) {
    heldDistance = Math.max(desiredDistance, heldDistance);
    holdSeconds = 0.65;
  } else if (holdSeconds === 0) {
    heldDistance = desiredDistance;
  }
  // A stale held distance must not hide a new exchange after the wrap.
  // Blend its influence out as the fighters close. Retire the old target
  // progressively so there is no rebound as they cross the threshold.
  if (follow > 0) {
    heldDistance = Math.min(heldDistance, Math.max(previous.distance, desiredDistance));
  }
  const target = desiredDistance + (Math.max(desiredDistance, heldDistance) - desiredDistance) * (1 - follow);
  const rate = target > previous.distance ? 6 + 12 * imminent : 1.8 + 2.4 * follow;
  const eased = previous.distance + (target - previous.distance) * cameraDampingAlpha(dt, rate);
  // Limit apparent scale change, rather than world units, across wide and
  // portrait views. Emergency containment remains the only exception.
  const paced = Math.min(previous.distance * Math.exp(Math.min(0.094, expandRate * dt)),
    Math.max(previous.distance * Math.exp(-(1.2 + follow) * dt), eased));
  const distance = Math.max(safetyDistance, paced);
  // A safety pullback must also get the same settling time as a predicted one.
  if (safetyDistance > heldDistance) {
    heldDistance = safetyDistance;
    holdSeconds = 0.65;
  }
  return { distance, heldDistance, holdSeconds };
}

export interface CameraBoundaryForecast {
  destination: CameraFighterPosition;
  weight: number;
  secondsToEdge: number;
}

export function forecastCameraBoundary(
  position: CameraFighterPosition,
  previous: CameraFighterPosition,
  deltaSeconds: number,
  canWrap: boolean,
  horizonSeconds = 1,
): CameraBoundaryForecast | null {
  if (!canWrap || deltaSeconds <= 0 || deltaSeconds > 0.1) return null;
  const dx = position.x - previous.x;
  const dy = position.y - previous.y;
  // A world-coordinate teleport is not a velocity sample.
  if (Math.hypot(dx, dy) > ARENA_RADIUS) return null;
  const vx = dx / deltaSeconds;
  const vy = dy / deltaSeconds;
  const speedSquared = vx * vx + vy * vy;
  const radialSpeed = position.x * vx + position.y * vy;
  if (speedSquared < 1 || radialSpeed <= 0) return null;
  const remaining = ARENA_WRAP_RADIUS ** 2 - position.x ** 2 - position.y ** 2;
  const secondsToEdge = Math.max(0,
    (-radialSpeed + Math.sqrt(Math.max(0, radialSpeed ** 2 + speedSquared * remaining))) / speedSquared);
  if (horizonSeconds <= 0 || secondsToEdge > horizonSeconds) return null;
  const edgeX = position.x + vx * secondsToEdge;
  const edgeY = position.y + vy * secondsToEdge;
  const scale = -(ARENA_RADIUS - 1) / Math.max(1, Math.hypot(edgeX, edgeY));
  const progress = 1 - secondsToEdge / horizonSeconds;
  return {
    secondsToEdge,
    destination: { x: edgeX * scale, y: edgeY * scale },
    weight: progress * progress * (3 - 2 * progress),
  };
}

// The arena is fixed at the simulation origin, so camera framing must use the
// fighter's real post-wrap coordinate rather than a toroidal visual alias.
export function syncCameraTrackToWorld(
  track: MutableCameraTrack,
  actualX: number,
  actualY: number,
): void {
  track.set(actualX, actualY);
}

/**
 * One orthographic window for the entire fight. Work in world units at
 * the arena plane, so a change of side or height cannot change the ratio
 * between a mech, the other mech and the rim. The camera stays at its
 * resting width during close play. Only a wider spread opens it up.
 */
export function frameRiggedPair(
  a: CameraFighterPosition, b: CameraFighterPosition,
  bounds: { minX: number; maxX: number; minY: number; maxY: number },
  center: CameraFighterPosition, previous: CameraZoomState | null,
  aspect: number, pitch: number, offsetY: number, deltaSeconds: number,
  secondsToEdge: number, launchTarget?: CameraFighterPosition,
): CameraZoomState {
  const dt = Math.min(0.1, Math.max(0, deltaSeconds));
  const width = Math.max(0.1, aspect);
  const cos = Math.cos(pitch);
  // Nine units at each end cover the silhouette, including the camera's
  // vertical bias. Reserve the outer strip of the image for the HUD.
  const padding = 9;
  const span = (x: number, y: number) => Math.max(
    124 / Math.min(1, width), (x + 2 * padding) / (0.88 * width), (y * cos + 2 * padding) / 0.84,
  );
  const dx = Math.abs(a.x - b.x), dy = Math.abs(a.y - b.y);
  const required = span(dx, dy);
  let target = span(bounds.maxX - bounds.minX, bounds.maxY - bounds.minY);
  let x = (bounds.minX + bounds.maxX) / 2;
  let y = (bounds.minY + bounds.maxY) / 2;

  // Beside the wall a launch can cross it in a handful of ticks. Start
  // opening towards the far side during the wind-up, before velocity
  // gives us an exact exit forecast. Keep horizontal launches level.
  if (launchTarget && Math.hypot(dx, dy) < 28) {
    const radius = Math.hypot(launchTarget.x, launchTarget.y);
    const lead = Math.max(0, Math.min(1, (radius - 36) / 24));
    if (lead > 0) {
      const crossing = span(2 * Math.abs(launchTarget.x), 2 * Math.abs(launchTarget.y));
      target += Math.max(0, crossing - target) * lead * 0.65;
      x *= 1 - 0.8 * lead;
      y *= 1 - 0.8 * lead;
    }
  }

  // Briefly settle on a wide view before following the return. The pair
  // always fits even if a teleport has no preceding velocity sample.
  const last = previous?.distance ?? required;
  const opening = target > last;
  const holdSeconds = opening || secondsToEdge < 0.1 ? 0.14 : Math.max(0, (previous?.holdSeconds ?? 0) - dt);
  const goal = !opening && holdSeconds > 0 ? last : target;
  const catchUp = dt > 0 ? dt / Math.max(dt, secondsToEdge) : 0;
  const blend = opening ? Math.max(catchUp, cameraDampingAlpha(dt, 11)) : cameraDampingAlpha(dt, 3.5);
  const eased = last + (goal - last) * blend;
  const distance = Math.max(required, last * Math.exp(-dt), Math.min(eased, last * Math.exp(2.25 * dt)));

  // Pan independently of zoom. Keep the eased centre in the interval
  // containing both bodies. Start looking across the rim before a wrap.
  const alpha = Math.max(catchUp, cameraDampingAlpha(dt, opening || launchTarget ? 10 : 6));
  const pan = (desired: number, current: number, p: number, q: number, room: number) => {
    const step = distance * 3.5 * dt;
    const value = previous ? current + Math.max(-step, Math.min(step, (desired - current) * alpha)) : desired;
    return Math.max(Math.max(p, q) - room, Math.min(Math.min(p, q) + room, value));
  };
  center.x = pan(x, center.x, a.x, b.x, distance * width * 0.45 - padding);
  center.y = offsetY + pan(y, center.y - offsetY, a.y, b.y, (distance * 0.42 - padding) / cos);
  return { distance, heldDistance: distance, holdSeconds };
}
