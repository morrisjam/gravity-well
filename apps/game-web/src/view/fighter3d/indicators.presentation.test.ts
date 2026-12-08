import * as THREE from 'three';
import { beforeEach, afterEach, describe, expect, test } from 'vitest';
import { createInitialState, getRenderSnapshot } from '../../sim/sim';
import { createPlayerIndicatorSet } from '../scene';
import { updatePlayerIndicators } from '../render';
import { setFighterRendererPreference } from './preferences';

// These tests exercise the 2D sprite renderer; 3D fighters are the game's default.
beforeEach(() => setFighterRendererPreference('sprite'));

describe('geometric indicators with rigged 3D fighters', () => {
  afterEach(() => setFighterRendererPreference('sprite'));

  test('hide for rigged fighters, whose effects carry the read, and stay for sprites', () => {
    const scene = new THREE.Scene();
    const context = { playerIndicators: { P1: createPlayerIndicatorSet(scene), P2: createPlayerIndicatorSet(scene) } };
    const snapshot = getRenderSnapshot(createInitialState());
    snapshot.players.P1.characterId = 'vanguard';
    snapshot.players.P2.characterId = 'ace';
    for (const player of [snapshot.players.P1, snapshot.players.P2]) {
      player.presentationAction = 'launch';
      player.presentationPhase = 'startup';
      player.presentationElapsedSeconds = 0.04;
    }

    updatePlayerIndicators(context, snapshot);
    expect(context.playerIndicators.P1.launch.visible).toBe(true);

    setFighterRendererPreference('3d');
    updatePlayerIndicators(context, snapshot);
    expect(Object.values(context.playerIndicators.P1).some((indicator) => indicator.visible)).toBe(false);
    // Ace has no rig yet, so it keeps its geometric read.
    expect(context.playerIndicators.P2.launch.visible).toBe(true);
  });
});
