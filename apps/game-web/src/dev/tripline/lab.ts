import { createEmptyPlayerInput } from '../../input/frame';
import { applyBalanceScenario } from '../../sim/balanceScenarios';
import { ARENA_RADIUS, OPPONENT_BY_ID, PLAYER_IDS } from '../../sim/constants';
import { fingerprintDeterministicValue } from '../../sim/fingerprint';
import { framesToSeconds } from '../../sim/moveData';
import { createInitialState, step } from '../../sim/sim';
import type { FrameInput, GameState, PlayerId, PlayersById, PlayerState, Vec2 } from '../../sim/types';

export const NAME = 'Lacuna';
export const DT = framesToSeconds(1);
export const WINDUP = 10;
export const ARM = 18;
const LIVE = 90;
const COST = 8;
const HALF = 8;
const RIG = 'vanguard';

export interface Line {
  owner: PlayerId;
  a: Vec2;
  b: Vec2;
  deploy: number;
  arm: number;
  expire: number;
}

export interface Lab {
  game: GameState;
  mirror: boolean;
  tick: number;
  lines: PlayersById<Line | null>;
  held: PlayersById<boolean>;
  boostUnlock: PlayersById<number>;
}

export function createLab(opponent = 'duelist', empty = false, chase = false): Lab {
  const mirror = opponent === 'mirror';
  const game = createInitialState({ seed: 601, loadout: { P1: RIG, P2: mirror ? RIG : opponent } });
  applyBalanceScenario(game, chase ? 'zero_fuel_chase' : 'long_neutral');
  if (empty) game.players.P2.fuel = 0;
  return {
    game, mirror, tick: 0, lines: { P1: null, P2: null },
    held: { P1: false, P2: false }, boostUnlock: { P1: 0, P2: 0 },
  };
}

// Snapshot and hash only the preview. Replay tests supply both seats' inputs.
export const snapshotLab = (lab: Lab): Lab => structuredClone(lab);
export const checksumLab = (lab: Lab) => fingerprintDeterministicValue(lab);

export function placement(owner: PlayerId, from: Vec2, target: Vec2, tick: number): Line | null {
  const dx = target.x - from.x;
  const dy = target.y - from.y;
  const distance = Math.hypot(dx, dy);
  if (!distance) return null;
  const x = dx / distance;
  const y = dy / distance;
  // Project the disc onto the perpendicular at a fixed distance along the aim axis.
  const offset = from.x * x + from.y * y + 12;
  const centre = -from.x * y + from.y * x;
  const extent = Math.sqrt(Math.max(0, ARENA_RADIUS ** 2 - offset ** 2));
  const low = Math.max(-extent, centre - HALF);
  const high = Math.min(extent, centre + HALF);
  if (high - low < HALF) return null;
  const point = (s: number) => ({ x: x * offset - y * s, y: y * offset + x * s });
  const deploy = tick + WINDUP;
  const arm = deploy + ARM;
  return { owner, a: point(low), b: point(high), deploy, arm, expire: arm + LIVE };
}

// Include arrival on the bar, exclude departure and motion along it.
export function crosses({ a, b }: Line, from: Vec2, to: Vec2): boolean {
  const x = b.x - a.x;
  const y = b.y - a.y;
  const side = (p: Vec2) => x * (p.y - a.y) - y * (p.x - a.x);
  const start = side(from);
  const end = side(to);
  if (!start || start * end > 0) return false;
  const t = start / (start - end);
  const along = (from.x - a.x + t * (to.x - from.x)) * x + (from.y - a.y + t * (to.y - from.y)) * y;
  return along >= 0 && along <= x * x + y * y;
}

// step has no pre-boundary observer. Sample only the first x/y write pair,
// and only if it is updatePlayer's velocity integration. A Void Step replaces
// pos, a haul/reset writes a different delta, and later wraps and separation
// never enter the sweep. Remove the accessor before returning to the caller.
function watchMovement(player: PlayerState, line: Line) {
  const from = player.pos;
  let y = from.y;
  let first = true;
  let result: 'catch' | 'pass' | null = null;
  const sample = {
    x: from.x,
    get y() { return y; },
    set y(value: number) {
      y = value;
      if (!first) return;
      first = false;
      if (sample.x === from.x + player.vel.x * DT && y === from.y + player.vel.y * DT
        && crosses(line, from, sample)) {
        result = player.boostActive && player.superBoost <= 0 ? 'catch' : 'pass';
      }
    },
  };
  player.pos = sample;
  return () => {
    if (player.pos === sample) player.pos = { x: sample.x, y };
    return result;
  };
}

function chaseLocked(game: GameState): boolean {
  return PLAYER_IDS.some(id => {
    const p = game.players[id];
    return p.helpless > 0 || p.recovering > 0 || p.breakFlash > 0;
  });
}

export function unavailable(lab: Lab, id: PlayerId): string {
  const p = lab.game.players[id];
  if (chaseLocked(lab.game)) return 'Chase locked';
  if (p.cool.special > 0) return 'Cooldown';
  if (p.fuel < COST) return 'Need 8 fuel';
  if (lab.lines[id] || p.stunned || p.endLag || p.parry || p.parryStartup || p.launchStartup
    || p.launchActive || p.dunkStartup || p.dunkActive || p.superBoost) return 'Busy';
  return '';
}

export type Signal = { owner: PlayerId; kind: 'plant' | 'arm' | 'catch' | 'pass' | 'cancel' | 'expire' | 'rim' };

export function stepLab(lab: Lab, input: FrameInput): Signal[] {
  const { game, tick, lines } = lab;
  const signals: Signal[] = [];
  if (game.winner) return signals;
  const frame = { p1: { ...input.p1 }, p2: { ...input.p2 } };
  const sweeps = [];
  const locked = chaseLocked(game);
  for (const owner of PLAYER_IDS) {
    const keys = owner === 'P1' ? frame.p1 : frame.p2;
    // The normal boost cooldown alone would swallow steering while the
    // button stays held. Mask only that button for the next twelve inputs.
    if (tick < lab.boostUnlock[owner]) keys.boost = false;
    if (owner === 'P2' && !lab.mirror) continue;
    const press = keys.special && !lab.held[owner];
    lab.held[owner] = keys.special;
    keys.special = false;
    const p = game.players[owner];
    const target = game.players[OPPONENT_BY_ID[owner]];
    if (press && !unavailable(lab, owner)) {
      const line = placement(owner, p.pos, target.pos, tick);
      if (line) {
        p.fuel -= COST;
        p.endLag = framesToSeconds(WINDUP);
        lines[owner] = line;
        signals.push({ owner, kind: 'plant' });
      } else signals.push({ owner, kind: 'rim' });
    }
    const line = lines[owner];
    if (!line) continue;
    if (tick < line.deploy) keys.boost = keys.superBoost = false;
    if (tick >= line.arm) sweeps.push({ owner, target, read: watchMovement(target, line) });
  }

  step(game, frame, DT);
  lab.tick++;
  const results = sweeps.map(({ owner, target, read }) => ({ owner, target, kind: read() }));
  if (locked || chaseLocked(game) || game.winner) {
    for (const owner of PLAYER_IDS) {
      if (lines[owner]) signals.push({ owner, kind: 'cancel' });
      lines[owner] = null;
    }
    return signals;
  }

  for (const { owner, target, kind } of results) {
    if (!kind) continue;
    lines[owner] = null;
    signals.push({ owner, kind });
    if (kind === 'catch') {
      target.vel.x *= 0.25;
      target.vel.y *= 0.25;
      target.boostActive = false;
      target.boostHeldTime = 0;
      target.boostDir = { x: 0, y: 0 };
      lab.boostUnlock[target.id] = lab.tick + 12;
    }
  }
  for (const owner of PLAYER_IDS) {
    const line = lines[owner];
    if (!line) continue;
    const p = game.players[owner];
    if (lab.tick <= line.deploy && p.stunned > 0) {
      lines[owner] = null;
      signals.push({ owner, kind: 'cancel' });
    } else if (lab.tick === line.deploy) {
      p.endLag = framesToSeconds(16);
      p.cool.special = framesToSeconds(150);
    } else if (lab.tick === line.arm) {
      signals.push({ owner, kind: 'arm' });
    } else if (lab.tick === line.expire) {
      lines[owner] = null;
      signals.push({ owner, kind: 'expire' });
    }
  }
  return signals;
}

// Long neutral puts the opening bar at x = -32. Brake a couple of units
// upstream so holding left carries the pilot through on momentum alone.
export function approach(lab: Lab, brake: boolean) {
  const keys = createEmptyPlayerInput();
  keys.moveX = -1;
  keys.boost = !brake || lab.game.players.P2.pos.x > -29;
  return keys;
}
