import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import { createAiController, tickAiController } from '../sim/ai';
import { LocalRoundReplayRecorder } from '../sim/localRoundReplayRecorder';
import { createInitialState, step } from '../sim/sim';
import type { ReplayReviewData } from '../sim/replayReview';
import { LocalRoundArchive, openLocalReplayFile, reviewSample } from './localReplay';
import { prepareReplayReviewFromPayload } from './prepareReplayReview';

it('verifies the complete sample match and opens on the first frame with a decisive finish', async () => {
  const file = new URL('../../public/replays/vigil-hollow-2026.12.replay.json', import.meta.url);
  const sample = readFileSync(file, 'utf8');
  // The full recording is a separate on-demand download from the short CI fixtures.
  expect(Buffer.byteLength(sample)).toBeLessThanOrEqual(300 * 1024);
  const fetch = vi.fn(async () => new Response(sample));
  vi.stubGlobal('fetch', fetch);
  try {
    const show = vi.fn();
    await reviewSample(show);
    expect(fetch).toHaveBeenCalledWith('./replays/vigil-hollow-2026.12.replay.json', expect.anything());
    expect(show).toHaveBeenCalledOnce();
    const [data, label] = show.mock.calls[0];
    expect(label).toBe('Vigil vs The Hollow');
    expect(data.totalFrames).toBe(3151);
    expect(data.frames[0].snapshot.winner).toBeNull();
    expect(data.frames[3150].snapshot.winner).toBe('P1');
    fetch.mockResolvedValueOnce(new Response(null, { status: 404 }));
    await expect(reviewSample(show)).rejects.toThrow('unavailable');
    expect(show).toHaveBeenCalledOnce();
  } finally {
    vi.unstubAllGlobals();
  }
});

function playRound() {
  const state = createInitialState({
    seed: 90210,
    loadout: { P1: 'void_seer', P2: 'vanguard' },
    rules: { allowDunkWin: true },
  });
  const recorder = new LocalRoundReplayRecorder({
    rulesetVersion: 'test-rules',
    simBuildHash: 'test-build',
    roundNumber: 2,
    seed: state.seed,
    loadout: state.loadout,
    fixedDt: 1 / 60,
    rules: state.rules,
    tuning: state.tuning,
    characterBalanceOverrides: state.characterBalanceOverrides,
    sourceLabel: 'AI Sparring',
  });
  let ai = createAiController({ seed: 202, profileId: 'veteran' });
  for (let frame = 0; !state.winner && frame < 1800; frame++) {
    const tick = tickAiController(state, 'P2', ai);
    ai = tick.next;
    const input = {
      p1: {
        moveX: frame < 20 ? 0.75 : 0, moveY: 0, boost: frame < 15, superBoost: false,
        special: false, launch: false, dunk: false, parry: false, breakLaunch: false,
      },
      p2: tick.input,
    };
    step(state, input, 1 / 60);
    recorder.recordFrame(input, state, { P2: tick.decision });
  }
  if (!state.winner) throw new Error('Expected a completed test round');
  return { recorder, winner: state.winner };
}

type Access = ConstructorParameters<typeof LocalRoundArchive>[0];
type Round = Parameters<Access>[1];

function device() {
  const slots = new Map<string, Round>();
  const access: Access = async (owner, save) => {
    if (save) slots.set(owner, structuredClone(save));
    return structuredClone(slots.get(owner));
  };
  return { slots, access };
}

describe('local round archive', () => {
  it('reopens a completed round after reload, including exact inputs, trace and winner', async () => {
    const { recorder, winner } = playRound();
    const { slots, access } = device();
    await new LocalRoundArchive(access).save('a', recorder, 'best_of_3', winner);
    const afterReload = new LocalRoundArchive(access);
    const show = vi.fn<(data: ReplayReviewData, label: string) => void>();
    expect((await afterReload.review('b', true, show)).headline).toContain('No local round');
    const preview = await afterReload.review('a', false, show);
    expect(preview.headline).toBe('Void Seer vs Vigil');
    expect(preview.detail).toContain('Vigil (P2) wins · Round 2 · Best of 3');
    expect(show).not.toHaveBeenCalled();
    expect(await afterReload.review('a', true, show)).toEqual(preview);
    const [data, label] = show.mock.calls[0];
    expect(label).toContain(preview.headline);
    expect(data.frames.length).toBe(recorder.frameCount);
    expect(data.frames[0].input).toEqual(slots.get('a').payload.inputTimeline[0]);
    expect(data.frames[0].aiDecisionEvents.length).toBeGreaterThan(0);
    expect(data.frames.at(-1)?.snapshot.winner).toBe(winner);
  });

  it('still imports a recorder JSON file with mandatory checksum verification', async () => {
    const payload = playRound().recorder.buildPayload();
    const file = () => new File([JSON.stringify(payload)], 'round.json');
    const open = async (raw: unknown, label: string, strict: boolean) =>
      Boolean(await prepareReplayReviewFromPayload(raw, label, strict));
    expect((await openLocalReplayFile(file(), open)).tone).toBe('success');
    delete payload.expectedChecksums;
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});
    try {
      await expect(openLocalReplayFile(file(), open)).rejects.toThrow('checksums');
    } finally {
      error.mockRestore();
    }
    await expect(openLocalReplayFile(new File(['{'], 'bad.json'), open)).rejects.toThrow('not valid JSON');
  });

  it('rejects incompatible data and recovers on replacement without touching another player', async () => {
    const { recorder, winner } = playRound();
    const { slots, access } = device();
    const archive = new LocalRoundArchive(access);
    await archive.save('a', recorder, 'endless', winner);
    await archive.save('b', recorder, 'arcade', winner);
    const original = structuredClone(slots.get('b'));
    await archive.save('b', recorder, 'balance_sparring', winner);
    const show = vi.fn();
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});
    try {
      for (const mutate of [
        (save: Round) => { save.payload.expectedChecksums[2] = (save.payload.expectedChecksums[2] ^ 1) >>> 0; },
        (save: Round) => { delete save.payload.expectedChecksums; },
        (save: Round) => { save.payload.header.payloadVersion = 999; },
        (save: Round) => { save.winner = winner === 'P1' ? 'P2' : 'P1'; },
      ]) {
        const broken = structuredClone(original);
        mutate(broken);
        slots.set('a', broken);
        expect((await archive.review('a', true, show)).tone).toBe('danger');
        expect(slots.get('a')).toBe(broken);
      }
    } finally {
      error.mockRestore();
    }
    expect(show).not.toHaveBeenCalled();
    await archive.save('a', recorder, 'endless', winner);
    await archive.review('a', true, show);
    expect(show).toHaveBeenCalledOnce();
    expect(slots.size).toBe(2);
    expect(slots.get('b')).toEqual(original);
  });

  it('keeps the previous save when over the frame limit or storage fails', async () => {
    const { recorder, winner } = playRound();
    const { slots, access } = device();
    await new LocalRoundArchive(access).save('a', recorder, 'arcade', winner);
    const original = slots.get('a');
    const archive = new LocalRoundArchive(async (owner, save) => {
      if (save) throw new Error('Quota exceeded');
      return access(owner);
    });
    await archive.save('a', recorder, 'best_of_3', winner);
    expect((await archive.review('a', false, vi.fn())).hint).toContain('Could not save');
    vi.spyOn(recorder, 'frameCount', 'get').mockReturnValue(10801);
    await archive.save('a', recorder, 'endless', winner);
    expect((await archive.review('a', false, vi.fn())).hint).toContain('three-minute');
    expect(slots.get('a')).toBe(original);
    const blocked = new LocalRoundArchive(async () => { throw new Error('Denied'); });
    expect((await blocked.review('a', true, vi.fn())).headline).toContain('unavailable');
  });
});
