import { expect, test } from 'vitest';
import { createInitialState, getRenderSnapshot } from '../sim/sim';
import { DunkHistory } from './finalDunk';

test('the last three seconds show actual positions in order without touching the fight', () => {
  const history = new DunkHistory();
  const state = createInitialState();
  for (let frame = 0; frame < 210; frame++) {
    state.gameTime = frame / 60;
    state.players.P1.pos.x = frame;
    if (frame === 209) state.winner = 'P1';
    history.record(getRenderSnapshot(state));
  }
  const original = structuredClone(state);
  expect(history.duration).toBe(3);
  expect(history.sample(0)?.players.P1.pos.x).toBe(129);
  expect(history.sample(1)?.players.P1.pos.x).toBe(159);
  expect(history.sample(2.69)?.winner).toBe('P1');
  expect(history.sample(2.99)?.players.P2.wellFall).toBeDefined();
  expect(history.sample(3)).toBeNull();
  expect(state).toEqual(original);
  history.clear();
  expect(history.sample(0)).toBeNull();
});
