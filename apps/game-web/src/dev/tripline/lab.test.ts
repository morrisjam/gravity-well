import { expect, test } from 'vitest';
import { createEmptyFrameInput } from '../../input/frame';
import { step } from '../../sim/sim';
import { approach, checksumLab, createLab, crosses, DT, placement, snapshotLab, stepLab, type Lab } from './lab';

const idle = createEmptyFrameInput();
const press = createEmptyFrameInput();
press.p1.special = true;
const pos = (x: number, y = 0) => ({ x, y });

function advance(lab: Lab, count: number, frame = idle) {
  for (let i = 0; i < count; i++) stepLab(lab, frame);
}

function armed(opponent = 'duelist') {
  const lab = createLab(opponent);
  advance(lab, 28, press);
  return lab;
}

test('finite sweep includes tips and arrival, excludes departure, parallel and near miss', () => {
  const bar = placement('P1', pos(-12), pos(20), 0)!;
  expect(crosses(bar, pos(40), pos(-30))).toBe(true);
  expect(crosses(bar, pos(-2, 8), pos(0, 8))).toBe(true);
  expect(crosses(bar, pos(0), pos(1))).toBe(false);
  expect(crosses(bar, pos(0), pos(0, 1))).toBe(false);
  expect(crosses(bar, pos(-2, 8.01), pos(2, 8.01))).toBe(false);
  const diagonal = placement('P2', pos(20, 20), pos(0), 0)!;
  expect(crosses(diagonal, pos(0), pos(20, 20))).toBe(true);
});

test('rim clip and rejection before fuel charge', () => {
  const bar = placement('P1', pos(-12, 71), pos(0, 71), 0)!;
  expect(bar.b).toEqual(pos(0, 72));
  const lab = createLab();
  const { P1, P2 } = lab.game.players;
  P1.pos = pos(60);
  P2.pos = pos(70);
  expect(stepLab(lab, press)[0].kind).toBe('rim');
  expect(P1.fuel).toBe(P1.maxFuel);
  expect(lab.lines.P1).toBeNull();
});

test('10 windup, 16 recovery, 18 closing, 90 live, 150 cooldown and press edge', () => {
  const lab = createLab();
  const p = lab.game.players.P1;
  advance(lab, 9, press);
  expect(p.cool.special).toBe(0);
  stepLab(lab, press);
  expect(p.cool.special).toBeCloseTo(150 * DT);
  expect(p.endLag).toBeCloseTo(16 * DT);
  advance(lab, 16, press);
  expect(p.endLag).toBe(0);
  stepLab(lab, press);
  expect(stepLab(lab, press)).toEqual([{ owner: 'P1', kind: 'arm' }]);
  advance(lab, 89, press);
  expect(stepLab(lab, press)[0].kind).toBe('expire');
  advance(lab, 42, press);
  expect(p.cool.special).toBe(0);
  expect(p.fuel).toBe(p.maxFuel - 8);
  expect(lab.lines.P1).toBeNull();
  stepLab(lab, idle);
  expect(stepLab(lab, press)[0].kind).toBe('plant');
});

test.each([false, true])('scripted boost and brake at empty=%s, including owner spending last fuel', empty => {
  for (const brake of [false, true]) {
    const lab = createLab('duelist', empty);
    lab.game.players.P1.fuel = 8;
    const events = [];
    for (let i = 0; i < 90; i++) {
      events.push(...stepLab(lab, { p1: press.p1, p2: approach(lab, brake) }));
    }
    expect(events.map(e => e.kind)).toEqual(['plant', 'arm', brake ? 'pass' : 'catch']);
    expect(lab.game.players.P1.fuel).toBe(0);
    advance(lab, 80);
    stepLab(lab, press);
    expect(lab.lines.P1).toBeNull();
  }
});

test('catch quarters velocity without stun or fuel tax, allows parry and blocks just 12 boost starts', () => {
  const lab = armed();
  const p = lab.game.players.P2;
  p.pos = pos(-31.9);
  const baseline = snapshotLab(lab).game;
  const frame = { p1: idle.p1, p2: approach(lab, false) };
  step(baseline, frame, DT);
  expect(stepLab(lab, frame)[0].kind).toBe('catch');
  expect(p.vel.x).toBeCloseTo(baseline.players.P2.vel.x / 4);
  expect(p.fuel).toBe(baseline.players.P2.fuel);
  expect(p.stunned).toBe(0);
  const steer = snapshotLab(lab);
  stepLab(steer, { p1: idle.p1, p2: { ...idle.p2, moveY: 1, boost: true } });
  expect(steer.game.players.P2.vel.y).toBeGreaterThan(p.vel.y);
  const defence = snapshotLab(lab);
  stepLab(defence, { p1: idle.p1, p2: { ...idle.p2, parry: true } });
  expect(defence.game.players.P2.parryFlash).toBeGreaterThan(0);
  for (let i = 0; i < 12; i++) {
    stepLab(lab, frame);
    expect(p.boostActive).toBe(false);
  }
  stepLab(lab, frame);
  expect(p.boostActive).toBe(true);
});

test('a real projectile interrupts even the final windup frame, never a deployed line', () => {
  for (const age of [9, 10]) {
    const lab = createLab('bell');
    advance(lab, age, press);
    lab.game.projectiles.push({ id: 1, ownerId: 'P2', pos: pos(-44), vel: pos(0),
      life: 1, hitRadius: 3, stunSeconds: 0.2, fuelDamage: 1, visualId: 'shot' });
    stepLab(lab, idle);
    expect(lab.game.players.P1.stunned).toBeGreaterThan(0);
    expect(Boolean(lab.lines.P1)).toBe(age === 10);
  }
});

test('super passes, wraps and separation do not draw false chords, real rim movement counts', () => {
  const frame = createEmptyFrameInput();
  frame.p2.moveX = 1;
  frame.p2.superBoost = true;
  const lab = armed();
  const { P1, P2 } = lab.game.players;
  P2.pos = pos(75.9);
  stepLab(lab, frame);
  expect(P2.pos.x).toBeLessThan(-70);
  expect(lab.lines.P1).toBeTruthy();
  P2.pos = pos(-32.1);
  expect(stepLab(lab, frame)[0].kind).toBe('pass');
  const close = armed();
  close.game.players.P1.pos = pos(-33);
  close.game.players.P2.pos = pos(-32.1);
  advance(close, 1);
  expect(close.game.players.P2.pos.x).toBeGreaterThan(-32);
  expect(close.lines.P1).toBeTruthy();
  lab.lines.P1 = placement('P1', pos(59), pos(72), 0);
  P1.pos = pos(59);
  P2.pos = pos(70.99);
  expect(stepLab(lab, frame)[0].kind).toBe('pass');
});

test('Void Step crosses without consuming the bar', () => {
  const lab = armed('void_seer');
  const { P1, P2 } = lab.game.players;
  P1.pos = pos(-38);
  P2.pos = pos(-29);
  stepLab(lab, { p1: idle.p1, p2: press.p1 });
  advance(lab, 12);
  expect(P2.pos.x).toBeLessThan(-38);
  expect(lab.lines.P1).toBeTruthy();
});

test.each(['launch', 'dunk', 'win'])('%s clears live and pending lines before crossing', action => {
  const lab = armed('mirror');
  const { P1, P2 } = lab.game.players;
  P1.pos = pos(-36);
  P2.pos = pos(-31.9);
  if (action === 'launch') P1.launchActive = 0.1;
  else P1.dunkActive = 0.1;
  if (action === 'win') P2.fuel = 8;
  const signals = stepLab(lab, { p1: idle.p1, p2: { ...press.p1, boost: true } });
  expect(signals.map(s => s.kind)).toEqual(['plant', 'cancel', 'cancel']);
  expect(lab.lines).toEqual({ P1: null, P2: null });
  if (action === 'win') expect(lab.game.winner).toBe('P1');
  else if (action === 'launch') expect(P2.helpless).toBeGreaterThan(0);
  else expect(P2.recovering).toBeGreaterThan(0);
});

test('no plant during empty chase or launch break', () => {
  const lab = createLab('duelist', true, true);
  const p = lab.game.players.P1;
  const fuel = p.fuel;
  stepLab(lab, press);
  expect(p.fuel).toBe(fuel);
  lab.game.players.P2.launchBreaks = 1;
  stepLab(lab, { p1: idle.p1, p2: { ...idle.p2, breakLaunch: true } });
  expect(lab.game.players.P2.breakFlash).toBeGreaterThan(0);
  expect(stepLab(lab, press)).toEqual([]);
  expect(lab.lines.P1).toBeNull();
});

test('mirrors cross simultaneously, rollback from windup and live restores the same one-shot results', () => {
  const lab = createLab('mirror');
  const both = { p1: press.p1, p2: press.p1 };
  advance(lab, 4, both);
  const windup = snapshotLab(lab);
  advance(lab, 24);
  const live = snapshotLab(lab);
  const before = checksumLab(live);
  live.lines.P1!.arm++;
  expect(checksumLab(live)).not.toBe(before);
  live.lines.P1!.arm--;
  function replay(state: Lab) {
    advance(state, 28 - state.tick);
    const { P1, P2 } = state.game.players;
    P1.pos = pos(31.9, 4);
    P2.pos = pos(-31.9, -4);
    for (const p of [P1, P2]) {
      p.boostActive = true;
      p.boostDir = pos(p === P1 ? 1 : -1);
    }
    const boost = { ...idle.p1, boost: true };
    expect(stepLab(state, { p1: boost, p2: boost }).map(e => e.kind)).toEqual(['catch', 'catch']);
    expect(P1.boostActive || P2.boostActive).toBe(false);
    expect(stepLab(state, both)).toEqual([]);
    return checksumLab(state);
  }
  const expected = replay(lab);
  const restored = snapshotLab(windup);
  advance(windup, 40, both);
  expect(replay(live)).toBe(expected);
  expect(replay(restored)).toBe(expected);
});

test('empty chase is finishable with the advertised F + Y even while pressing special', () => {
  const lab = createLab('duelist', true, true);
  const keys = createEmptyFrameInput();
  keys.p1.boost = keys.p1.dunk = keys.p1.special = true;
  stepLab(lab, keys);
  keys.p1.dunk = keys.p1.special = false;
  advance(lab, 40, keys);
  expect(lab.game.winner).toBe('P1');
  expect(lab.lines.P1).toBeNull();
});

test('correcting a late release replaces a predicted catch with one pass', () => {
  const onTime = createLab();
  const delayed = createLab();
  const frames = [];
  let checkpoint: Lab;
  let correction = -1;
  for (let i = 0; i < 65; i++) {
    const frame = { p1: press.p1, p2: approach(onTime, true) };
    if (correction === -1 && !frame.p2.boost) {
      checkpoint = snapshotLab(delayed);
      correction = i;
    }
    frames.push(frame);
    stepLab(onTime, frame);
    stepLab(delayed, { p1: press.p1, p2: approach(delayed, false) });
  }
  expect(correction).toBeGreaterThan(28);
  expect(checksumLab(delayed)).not.toBe(checksumLab(onTime));
  const restored = snapshotLab(checkpoint!);
  const events = frames.slice(correction).flatMap(frame => stepLab(restored, frame));
  expect(events.map(e => e.kind)).toEqual(['pass']);
  expect(checksumLab(restored)).toBe(checksumLab(onTime));
});

test.each(['duelist', 'bell', 'vanguard', 'void_seer', 'abyssal', 'mirror'])(
  '%s can complete both opening scripts before handoff', opponent => {
    for (const brake of [true, false]) {
      const lab = createLab(opponent);
      const outcomes = [];
      while (lab.tick < 105 && lab.game.players.P2.pos.x >= -35) {
        const p2 = approach(lab, brake);
        p2.special = lab.mirror && !lab.tick;
        outcomes.push(...stepLab(lab, { p1: press.p1, p2 }));
      }
      expect(outcomes.filter(e => e.kind === 'pass' || e.kind === 'catch'))
        .toEqual([{ owner: 'P1', kind: brake ? 'pass' : 'catch' }]);
      if (lab.mirror) expect(lab.lines.P2).toBeTruthy();
    }
  },
);

test('the opening boost catch leaves time for a real forward launch', () => {
  const lab = createLab();
  const events = [];
  for (let t = 0; t < 60; t++) {
    const p1 = { ...idle.p1, special: t === 0, boost: t >= 48, launch: t === 48 };
    events.push(...stepLab(lab, { p1, p2: approach(lab, false) }));
  }
  expect(events.map(e => e.kind)).toContain('catch');
  expect(lab.game.players.P2.helpless).toBeGreaterThan(0);
});
