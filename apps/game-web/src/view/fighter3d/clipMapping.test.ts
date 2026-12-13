import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { CHARACTER_BY_ID } from '../../sim/characters';
import type { PlayerRenderSnapshot } from '../../sim/types';
import { ABYSSAL_SEGMENTS, advanceClipMemory, BELL_SEGMENTS, CLIP_SEGMENTS, createClipMemory, DUELIST_SEGMENTS, moveLayers, phaseTimingsFromMoves, poseForState, VANGUARD_SEGMENTS, VOID_SEER_SEGMENTS } from './clipMapping';

const timings = phaseTimingsFromMoves(CHARACTER_BY_ID.vanguard.moves);

function snapshot(action: PlayerRenderSnapshot['presentationAction'], phase: PlayerRenderSnapshot['presentationPhase'], elapsed?: number, extra: Partial<PlayerRenderSnapshot> = {}) {
  return {
    presentationAction: action,
    presentationPhase: phase,
    presentationElapsedSeconds: elapsed,
    recovering: 0,
    recoveryProgress: 0,
    ...extra,
  };
}

describe('rigged fighter clip mapping', () => {
  it('eases the Duelist out of a tumble without slowing the next attack', () => {
    const memory = createClipMemory();
    const moves = phaseTimingsFromMoves(CHARACTER_BY_ID.duelist.moves);
    const at = (t: number, state: ReturnType<typeof snapshot>) =>
      advanceClipMemory(memory, state, t, moves, DUELIST_SEGMENTS);
    at(0, snapshot('helpless', 'sustain'));
    at(0.1, snapshot('idle', 'none'));
    const returning = at(0.19, snapshot('idle', 'none'));
    expect(returning.previous?.clip).toBe('DU_helpless');
    expect(returning.weight).toBeCloseTo(0.5);
    at(0.2, snapshot('launch', 'startup'));
    expect(at(0.25, snapshot('launch', 'startup')).previous).toBeNull();
  });

  it('reaches the authored impact even if a strike connects on its first active tick', () => {
    for (const [id, asset] of Object.entries({
      vanguard: 'vanguard-v2', duelist: 'duelist-v1', abyssal: 'abyssal-v1', void_seer: 'void-seer-v1', bell: 'bell-v1',
    })) {
      const url = new URL(`./generated/${asset}.fx.json`, import.meta.url);
      const timeline = JSON.parse(readFileSync(url, 'utf8'));
      for (const move of ['launch', 'dunk'] as const) {
        const { clip, startup, active } = CLIP_SEGMENTS[id][move];
        const impact = timeline.clips[clip].find((cue: { type: string }) => cue.type === 'impact').frame;
        expect(startup[1]).toBe(impact);
        expect(active[0]).toBe(impact);
        expect(active[1]).toBeGreaterThan(impact);
      }
    }
  });

  it('stretches attack segments to the move phase lengths', () => {
    const memory = createClipMemory();
    const startEnd = poseForState(snapshot('launch', 'startup', timings.launchStartup), timings.launchStartup, 0, memory, timings);
    expect(startEnd).toEqual({ clip: 'VG_launch', frame: VANGUARD_SEGMENTS.launch.startup[1] });
    const activeEnd = poseForState(snapshot('dunk', 'active', timings.dunkActive * 2), timings.dunkActive * 2, 0, memory, timings);
    expect(activeEnd.frame).toBe(VANGUARD_SEGMENTS.dunk.active[1]);
  });

  it('holds the rest hover when at rest, and settles into the stance from it slowly', () => {
    const memory = createClipMemory();
    const resting = advanceClipMemory(memory, snapshot('idle', 'none', undefined, { atRest: true }), 1, timings);
    expect(resting.current.clip).toBe('VG_rest');
    const engaging = advanceClipMemory(memory, snapshot('idle', 'none'), 1.02, timings);
    expect(engaging.current.clip).toBe('VG_idle');
    expect(engaging.previous?.clip).toBe('VG_rest');
    expect(engaging.weight).toBeLessThan(0.1);
    // A rig without a rest pose keeps its idle.
    const hollow = poseForState(snapshot('idle', 'none', undefined, { atRest: true }), 0, 1, createClipMemory(), timings, DUELIST_SEGMENTS);
    expect(hollow.clip).toBe('DU_idle');
  });

  it('continues the attack that led into attack recovery', () => {
    const memory = createClipMemory();
    advanceClipMemory(memory, snapshot('dunk', 'active', 0.01), 1, timings);
    const recovery = advanceClipMemory(memory, snapshot('attack_recovery', 'recovery', 0), 1.02, timings);
    expect(recovery.current.clip).toBe('VG_dunk');
    expect(recovery.current.frame).toBe(VANGUARD_SEGMENTS.dunk.recovery[0]);
    expect(recovery.previous).toBeNull();
  });

  it('keeps the Bastion wall up through the guard reported as parry', () => {
    const memory = createClipMemory();
    advanceClipMemory(memory, snapshot('special', 'active', 0.05), 2, timings);
    const guard = advanceClipMemory(memory, snapshot('parry', 'active'), 2.02, timings);
    expect(guard.current.clip).toBe('VG_bastion');
    const plain = createClipMemory();
    advanceClipMemory(plain, snapshot('idle', 'none'), 2, timings);
    expect(advanceClipMemory(plain, snapshot('parry', 'active'), 2.02, timings).current.clip).toBe('VG_parry');
  });

  it('splits the dunk recovery arc into dunked then recover', () => {
    const memory = createClipMemory();
    const early = poseForState(snapshot('recover', 'recovery', 0, { recovering: 0.5, recoveryProgress: 0.2 }), 0, 0, memory, timings);
    const late = poseForState(snapshot('recover', 'recovery', 0, { recovering: 0.2, recoveryProgress: 0.9 }), 0, 0, memory, timings);
    expect(early.clip).toBe('VG_dunked');
    expect(late.clip).toBe('VG_recover');
  });

  it('blends between clips and drops the blend on a rewind', () => {
    const memory = createClipMemory();
    advanceClipMemory(memory, snapshot('idle', 'none'), 3, timings);
    const switching = advanceClipMemory(memory, snapshot('boost', 'sustain', 0.02), 3.02, timings);
    expect(switching.previous?.clip).toBe('VG_idle');
    expect(switching.weight).toBe(0);
    const rewound = advanceClipMemory(memory, snapshot('idle', 'none'), 2.5, timings);
    expect(rewound.reset).toBe(true);
    expect(rewound.previous).toBeNull();
  });

  it('gives the same pose for the same snapshot after a rewind', () => {
    const live = createClipMemory(0.13);
    advanceClipMemory(live, snapshot('idle', 'none'), 4, timings);
    const first = advanceClipMemory(live, snapshot('helpless', 'sustain', 1.3), 4.02, timings).current;
    const replay = createClipMemory(0.13);
    const again = advanceClipMemory(replay, snapshot('helpless', 'sustain', 1.3), 4.02, timings).current;
    expect(again).toEqual(first);
  });

  it('plays a movement special\'s parry normally, with no guard to hold', () => {
    const duelist = phaseTimingsFromMoves(CHARACTER_BY_ID.duelist.moves);
    const memory = createClipMemory();
    advanceClipMemory(memory, snapshot('special', 'active', 0.02), 3, duelist, DUELIST_SEGMENTS);
    const parry = advanceClipMemory(memory, snapshot('parry', 'active', 0.01), 3.05, duelist, DUELIST_SEGMENTS);
    expect(parry.current.clip).toBe('DU_parry');
    const dash = advanceClipMemory(createClipMemory(), snapshot('special', 'startup', duelist.specialStartup), 4, duelist, DUELIST_SEGMENTS);
    expect(dash.current).toEqual({ clip: 'DU_dash', frame: DUELIST_SEGMENTS.special.startup[1] });
  });

  it('plays the Abyssal Reel, its arms at full stretch on the active frames, then reeling in', () => {
    expect(CLIP_SEGMENTS.abyssal).toBe(ABYSSAL_SEGMENTS);
    const moves = CHARACTER_BY_ID.abyssal.moves;
    const abyssal = phaseTimingsFromMoves(moves);
    // A catch recovers sooner than a whiff; the reel-in plays at the pace between.
    const catchRecovery = moves.special.timing.recoveryFrames / 60;
    const whiffRecovery = moves.special.reel!.recoveryOnWhiffFrames / 60;
    expect(abyssal.specialRecovery).toBeCloseTo((catchRecovery + whiffRecovery) / 2, 6);
    const memory = createClipMemory();
    const shoot = advanceClipMemory(memory, snapshot('special', 'active', abyssal.specialActive), 2, abyssal, ABYSSAL_SEGMENTS);
    expect(shoot.current).toEqual({ clip: 'AB_reel', frame: ABYSSAL_SEGMENTS.special.active[1] });
    const reelIn = advanceClipMemory(memory, snapshot('attack_recovery', 'recovery', 0), 2.2, abyssal, ABYSSAL_SEGMENTS);
    expect(reelIn.current).toEqual({ clip: 'AB_reel', frame: ABYSSAL_SEGMENTS.special.recovery[0] });
  });
});

describe('the Void Seer Void Step', () => {
  it('plays the smear through the void, then the reappearance through the arrival', () => {
    expect(CLIP_SEGMENTS.void_seer).toBe(VOID_SEER_SEGMENTS);
    const moves = CHARACTER_BY_ID.void_seer.moves;
    const seer = phaseTimingsFromMoves(moves);
    expect(seer.specialVoid).toBeCloseTo(moves.special.voidStep!.voidFrames / 60, 6);
    const { special } = VOID_SEER_SEGMENTS;
    const memory = createClipMemory();
    const voidEnd = poseForState(snapshot('special', 'active', seer.specialVoid - 1e-6), seer.specialVoid - 1e-6, 0, memory, seer, VOID_SEER_SEGMENTS);
    expect(voidEnd.frame).toBeCloseTo(special.active[1], 3);
    const arrived = poseForState(snapshot('special', 'active', seer.specialVoid), seer.specialVoid, 0, memory, seer, VOID_SEER_SEGMENTS);
    expect(arrived).toEqual({ clip: 'VS_void_step', frame: special.arrive![0] });
    const arrivalEnd = poseForState(snapshot('special', 'active', seer.specialActive), seer.specialActive, 0, memory, seer, VOID_SEER_SEGMENTS);
    expect(arrivalEnd.frame).toBe(special.arrive![1]);
    // Other specials keep one active segment.
    expect(phaseTimingsFromMoves(CHARACTER_BY_ID.abyssal.moves).specialVoid).toBe(0);
  });
});

describe('the Bell waking', () => {
  it('holds the shut-lid rest through the countdown, then opens once on Engage', () => {
    expect(CLIP_SEGMENTS.bell).toBe(BELL_SEGMENTS);
    const timings = phaseTimingsFromMoves(CHARACTER_BY_ID.bell.moves);
    const memory = createClipMemory();
    const resting = advanceClipMemory(memory, snapshot('idle', 'none', undefined, { atRest: true }), 1, timings, BELL_SEGMENTS);
    expect(resting.current.clip).toBe('BL_rest');
    const woke = advanceClipMemory(memory, snapshot('idle', 'none', undefined, { atRest: false }), 1.05, timings, BELL_SEGMENTS);
    expect(woke.current).toEqual({ clip: 'BL_intro', frame: 1 });
    const awake = { atRest: false };
    let at = 1.05;
    const stepTo = (until: number) => {
      let blend = woke;
      for (; at < until - 1e-9;) {
        at = Math.min(until, at + 0.1);
        blend = advanceClipMemory(memory, snapshot('idle', 'none', undefined, awake), at, timings, BELL_SEGMENTS);
      }
      return blend.current;
    };
    const later = stepTo(1.55);
    expect(later.clip).toBe('BL_intro');
    expect(later.frame).toBeCloseTo(13, 3);
    expect(stepTo(1.05 + 36 / 24).clip).toBe('BL_idle');
    // Fighters without a wake clip go straight to the hover.
    const seer = createClipMemory();
    advanceClipMemory(seer, snapshot('idle', 'none', undefined, { atRest: true }), 1, timings, VOID_SEER_SEGMENTS);
    expect(advanceClipMemory(seer, snapshot('idle', 'none', undefined, { atRest: false }), 1.05, timings, VOID_SEER_SEGMENTS).current.clip).toBe('VS_idle');
  });
});

describe('directional movement layers', () => {
  const weightOf = (layers: ReturnType<typeof moveLayers>, clip: string) => layers.find((layer) => layer.clip === clip)?.weight ?? 0;

  it('leans into the loop for the heading, keeping a little of the hover', () => {
    const forward = moveLayers(VANGUARD_SEGMENTS, 1, 0, false, 0);
    expect(weightOf(forward, 'VG_move_forward')).toBeCloseTo(0.9);
    expect(forward).toHaveLength(1);
    const back = moveLayers(DUELIST_SEGMENTS, -0.5, 0, false, 0);
    expect(weightOf(back, 'DU_move_back')).toBeCloseTo(0.45);
  });

  it('blends diagonals and never takes more than the whole pose', () => {
    const diagonal = moveLayers(VANGUARD_SEGMENTS, -1, 1, false, 0);
    expect(weightOf(diagonal, 'VG_move_back')).toBeCloseTo(weightOf(diagonal, 'VG_move_up'));
    expect(diagonal.reduce((sum, layer) => sum + layer.weight, 0)).toBeLessThanOrEqual(0.9 + 1e-9);
  });

  it('keeps the boost dash for a forward boost but turns other boosts fully', () => {
    expect(weightOf(moveLayers(VANGUARD_SEGMENTS, 1.5, 0, true, 0), 'VG_move_forward')).toBe(0);
    expect(weightOf(moveLayers(VANGUARD_SEGMENTS, -1.5, 0, true, 0), 'VG_move_back')).toBeCloseTo(1);
  });

  it('is still at rest', () => {
    expect(moveLayers(VANGUARD_SEGMENTS, 0, 0, false, 0)).toHaveLength(0);
  });
});

describe('Vigil wing release', () => {
  for (const special of [true, false]) {
    it('plays the outgoing ' + (special ? 'Bastion' : 'parry') + ' return into hover', () => {
      const m = createClipMemory();
      if (special) advanceClipMemory(m, snapshot('special', 'active', 0), 0.91, timings);
      const elapsed = special ? timings.specialGuard * 0.9 : timings.parryActive * 0.95;
      const guard = advanceClipMemory(m, snapshot('parry', 'active', elapsed), 1, timings);
      const first = advanceClipMemory(m, snapshot('idle', 'none'), 1.01, timings);
      expect(first.previous).toEqual(guard.current);
      const mid = advanceClipMemory(m, snapshot('idle', 'none'), 1.11, timings);
      expect(mid.current.clip).toBe('VG_idle');
      expect(mid.previous?.frame).toBeCloseTo(special ? 36 : 34);
      expect(mid.weight).toBeCloseTo(0.25);
      const late = advanceClipMemory(m, snapshot('idle', 'none'), 1.22, timings);
      expect(late.previous).toBeNull();
      expect(late.weight).toBe(1);
    });
  }
  it('lets an attack interrupt the release', () => {
    const m = createClipMemory();
    advanceClipMemory(m, snapshot('parry', 'active', timings.parryActive), 1, timings);
    advanceClipMemory(m, snapshot('idle', 'none'), 1.01, timings);
    const next = advanceClipMemory(m, snapshot('launch', 'startup', 0), 1.04, timings);
    expect(next.current.clip).toBe('VG_launch');
    expect(next.previous?.clip).toBe('VG_idle');
  });
});
