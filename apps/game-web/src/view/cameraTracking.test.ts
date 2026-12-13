import { readFileSync } from 'node:fs';
import { describe, expect, test, vi, type TestContext } from 'vitest';
import * as THREE from 'three';
import {
  advanceCameraZoom, balancedCameraY, cameraDampingAlpha, fitCombatCameraDistance, constrainCameraLead,
  forecastCameraBoundary, syncCameraTrackToWorld,
} from './cameraTracking';
import { createInitialState, getRenderSnapshot } from '../sim/sim';
import { updateCamera, type CombatCameraContext } from './render';
import { getFighterRendererPreference, orbitCameraPitchDegrees, setFighterRendererPreference } from './fighter3d/preferences';
import { createStageVortex } from './stageVortex';
import type { SceneContext } from './scene';
import { fighterView, fighterWell } from './fighter3d/lighting';
import { createRiggedFighter } from './fighter3d/riggedFighter';
import { FIGHTER_CENTRE_HEIGHT } from './fighter3d/fighterRig';

function createTrack(x: number, y: number) {
  return {
    x,
    y,
    set(nextX: number, nextY: number): void {
      this.x = nextX;
      this.y = nextY;
    },
  };
}

describe('camera tracking', () => {
  test.each([
    [{ x: 75, y: 0 }, { x: -71, y: 0 }],
    [{ x: 53, y: 53 }, { x: -50.2, y: -50.2 }],
  ])('rebases a boundary warp from $0 to its fixed-world position', (previous, actual) => {
    const track = createTrack(previous.x, previous.y);

    syncCameraTrackToWorld(track, actual.x, actual.y);

    expect(track).toMatchObject(actual);
  });

  test('continues to follow ordinary movement exactly', () => {
    const track = createTrack(-12, 6);

    syncCameraTrackToWorld(track, -10.5, 7.25);

    expect(track).toMatchObject({ x: -10.5, y: 7.25 });
  });
});

describe('camera transition pacing', () => {
  test.each([
    [38.11, 4.462, 35.077, -9.58, 35.05, 15.417, 50.112],
    [-28.873, 14.167, -20.393, 22.752, -40.238, 5.252, 40.488],
  ])('drops excess lead when a sudden separation outgrows the frame at (%f, %f)', (x, y, ax, ay, bx, by, last) => {
    const center = { x, y };
    const players = [{ x: ax, y: ay }, { x: bx, y: by }];
    const fit = () => fitCombatCameraDistance({
      players, center, pitchDegrees: 26, verticalFovDegrees: 52, aspect: 16 / 9,
      minDistance: 0, horizontalInset: 0.92, verticalInset: 0.77,
    });
    expect(fit()).toBeGreaterThan(last * 1.1);
    constrainCameraLead(center, players[0], players[1], 26 * Math.PI / 180, 52, 16 / 9, last * Math.exp(2.4 / 60));
    expect(fit()).toBeLessThan(last * 1.1);
  });

  test('centres a horizontal split that no pan alone can fit', () => {
    const center = { x: 15, y: 0 };
    constrainCameraLead(center, { x: -33, y: 0 }, { x: 33, y: 0 }, 26 * Math.PI / 180, 52, 4 / 3, 43);
    expect(center.x).toBeCloseTo(0);
  });

  test('holds a wide shot before easing in rather than bouncing after a wrap', () => {
    let zoom = advanceCameraZoom(null, 180, 150, 0);
    for (let i = 0; i < 30; i += 1) zoom = advanceCameraZoom(zoom, 60, 52, 1 / 60);
    expect(zoom.distance).toBe(180);
    for (let i = 0; i < 60; i += 1) {
      const previous = zoom.distance;
      zoom = advanceCameraZoom(zoom, 60, 52, 1 / 60);
      expect(zoom.distance).toBeLessThanOrEqual(previous);
      expect(previous - zoom.distance).toBeLessThan(4);
    }
    expect(zoom.distance).toBeGreaterThan(60);
    expect(zoom.distance).toBeLessThan(90);
  });

  test('eases expansion but never violates the safety frame', () => {
    const initial = advanceCameraZoom(null, 60, 52, 0);
    const eased = advanceCameraZoom(initial, 120, 55, 1 / 60);
    expect(eased.distance).toBeGreaterThan(60);
    expect(eased.distance).toBeLessThan(70);
    const emergency = advanceCameraZoom(eased, 200, 160, 1 / 60);
    expect(emergency.distance).toBe(160);
    expect(advanceCameraZoom(emergency, 60, 52, 1 / 60).distance).toBeGreaterThanOrEqual(160);
    expect(advanceCameraZoom(null, 60, 52, 0).distance).toBe(60);
  });

  test('anticipates outward travel only, with a gradual lead-in and no false velocity after wrap', () => {
    const early = forecastCameraBoundary({ x: 20, y: 0 }, { x: 19, y: 0 }, 1 / 60, true)!;
    const late = forecastCameraBoundary({ x: 74, y: 0 }, { x: 73, y: 0 }, 1 / 60, true)!;
    expect(early.destination).toEqual({ x: -71, y: -0 });
    expect(early.weight).toBeLessThan(0.1);
    expect(late.weight).toBeGreaterThan(0.99);
    expect(forecastCameraBoundary({ x: 60, y: 0 }, { x: 61, y: 0 }, 1 / 60, true)).toBeNull();
    expect(forecastCameraBoundary({ x: 60, y: 0 }, { x: 59, y: 0 }, 1 / 60, false)).toBeNull();
    expect(forecastCameraBoundary({ x: -71, y: 0 }, { x: 76, y: 0 }, 1 / 60, true)).toBeNull();
    expect(forecastCameraBoundary({ x: 60, y: 0 }, { x: 59, y: 0 }, 0, true)).toBeNull();
  });

  test.each([30, 60, 144])('smooths a real boundary jump and retains fighter visibility at %s fps', (fps) => {
    for (const aspect of [0.5, 1.6]) for (const angle of [0, Math.PI / 2, -Math.PI / 4]) {
      const positionAt = (radius: number) => ({ x: radius * Math.cos(angle), y: radius * Math.sin(angle) });
      const snapshot = getRenderSnapshot(createInitialState({ loadout: { P1: 'vanguard', P2: 'void_seer' } }));
      snapshot.players.P1.pos = positionAt(24);
      snapshot.players.P2.pos = positionAt(28);
      snapshot.players.P2.helpless = 2;
      const context: CombatCameraContext = {
        camera: new THREE.PerspectiveCamera(52, aspect, 0.1, 500),
        arenaCamera: new THREE.OrthographicCamera(),
        cameraTarget: new THREE.Vector3(), lookAtTarget: new THREE.Vector3(),
        cameraPlayerTracks: { P1: new THREE.Vector2(), P2: new THREE.Vector2() },
        launchCameraActive: false, cameraZoomState: null, cameraRenderedPitchDegrees: 18,
        cameraPitchDegrees: 18, cameraLaunchPitchBoostDegrees: 5, cameraLookAtYOffset: 2.2,
      };
      updateCamera(context, snapshot, 0, true);
      let distanceBeforeWrap = 0;
      let wrapped = false;
      for (let frame = 1; frame <= fps * 2; frame += 1) {
        const x = 28 + frame * 60 / fps;
        const justWrapped = !wrapped && x > 76;
        if (justWrapped) distanceBeforeWrap = context.cameraZoomState!.distance;
        wrapped ||= justWrapped;
        snapshot.players.P2.pos = positionAt(wrapped ? -71 + (x - 76) : x);
        const previousDistance = context.cameraZoomState!.distance;
        const camera = updateCamera(context, snapshot, 1 / fps, false);
        if (justWrapped) expect(context.cameraZoomState!.distance).toBeCloseTo(distanceBeforeWrap, 5);
        // Keep the frame through the arrival, then let it track the chase.
        if (wrapped && x < 84) {
          expect(context.cameraZoomState!.distance).toBeGreaterThanOrEqual(distanceBeforeWrap * 0.98);
        }
        expect(context.cameraZoomState!.distance).toBeGreaterThan(0);
        expect(Math.abs(context.cameraZoomState!.distance - previousDistance) / previousDistance,
          `aspect=${aspect} angle=${angle} frame=${frame} x=${x}`).toBeLessThan(0.1);
        camera.updateMatrixWorld();
        for (const player of Object.values(snapshot.players)) {
          for (const dx of [-5, 5]) for (const dy of [-5, 5]) for (const z of [-5, 9]) {
            const point = new THREE.Vector3(player.pos.x + dx, player.pos.y + dy, z).project(camera);
            expect(Math.abs(point.x)).toBeLessThanOrEqual(0.940001);
            expect(Math.abs(point.y)).toBeLessThanOrEqual(0.840001);
          }
        }
      }
      const previousPitch = context.cameraRenderedPitchDegrees;
      snapshot.players.P2.helpless = 0;
      updateCamera(context, snapshot, 1 / fps, false);
      expect(context.cameraRenderedPitchDegrees).toBe(previousPitch);
      expect(context.cameraRenderedPitchDegrees).toBe(9 + orbitCameraPitchDegrees());
      const reset = updateCamera(context, snapshot, 0, true);
      expect(reset).toBe(context.arenaCamera);
      expect(context.cameraZoomState!.holdSeconds).toBe(0);
    }
  });
});

describe('combat camera containment', () => {
  test.each([0, 18, 30, 34])('fits fighter volumes at %s degrees, including edges and portrait screens', (pitchDegrees) => {
    const encounters = [
      [{ x: 65, y: 0 }, { x: 58, y: 0 }],
      [{ x: 0, y: 65 }, { x: 7, y: 59 }],
      [{ x: 0, y: -65 }, { x: 7, y: -59 }],
      [{ x: -65, y: 0 }, { x: -58, y: 0 }],
      [{ x: 0, y: -65 }, { x: 0, y: 65 }],
      [{ x: -72, y: 0 }, { x: 72, y: 0 }],
    ];
    for (const aspect of [0.45, 1, 1.6, 2.4]) {
      for (const players of encounters) {
        // An origin-centered target also covers camera lag after an edge warp.
        for (const center of [{ x: 0, y: 0 }, {
          x: (players[0].x + players[1].x) / 2,
          y: (players[0].y + players[1].y) / 2 - 3.4,
        }]) {
          const distance = fitCombatCameraDistance({ players, center, aspect,
            verticalFovDegrees: 52, pitchDegrees, minDistance: 52 });
          const pitch = pitchDegrees * Math.PI / 180;
          const camera = new THREE.PerspectiveCamera(52, aspect, 0.1, distance + 400);
          camera.position.set(center.x, center.y - Math.sin(pitch) * distance, Math.cos(pitch) * distance);
          camera.lookAt(center.x, center.y, 0);
          camera.updateMatrixWorld();
          for (const player of players) {
            for (const dx of [-5, 5]) for (const dy of [-5, 5]) for (const z of [-5, 9]) {
              const point = new THREE.Vector3(player.x + dx, player.y + dy, z).project(camera);
              expect(Math.abs(point.x)).toBeLessThanOrEqual(0.840001);
              expect(Math.abs(point.y)).toBeLessThanOrEqual(0.660001);
              expect(Math.abs(point.z)).toBeLessThan(1);
            }
          }
        }
      }
    }
  });

  test('damping is independent of display refresh rate', () => {
    const advance = (fps: number) => {
      let value = 0;
      for (let frame = 0; frame < fps; frame += 1) value += (100 - value) * cameraDampingAlpha(1 / fps);
      return value;
    };
    expect(advance(30)).toBeCloseTo(advance(144), 10);
    expect(cameraDampingAlpha(0)).toBe(0);
  });
});

describe('rigged fighter framing', () => {
  test('a close chase releases the old wide hold progressively, with the safety distance taking priority', () => {
    const start = advanceCameraZoom(null, 249, 100, 0);
    const held = advanceCameraZoom(start, 60, 52, 1 / 60);
    const partly = advanceCameraZoom(start, 60, 52, 1 / 60, 0.5);
    const full = advanceCameraZoom(start, 60, 52, 1 / 60, 1);
    expect(held.distance).toBeGreaterThan(partly.distance);
    expect(partly.distance).toBeGreaterThan(full.distance);
    expect(advanceCameraZoom(full, 60, 248, 1 / 60, 1).distance).toBeGreaterThanOrEqual(248);
    let view = start;
    for (let i = 0; i < 32; ++i) {
      const next = advanceCameraZoom(view, 55, 50, 1 / 60, 1);
      expect(next.distance / view.distance).toBeGreaterThan(0.95);
      view = next;
    }
    expect(view.distance).toBeLessThan(90);
  });

  test('a committed attack keeps an imminent edge in view but ignores a distant projected exit', () => {
    const prev = { x: 39, y: 0 };
    const pos = { x: 40, y: 0 };
    expect(forecastCameraBoundary(pos, prev, 1 / 60, true)).not.toBeNull();
    expect(forecastCameraBoundary(pos, prev, 1 / 60, true, 0.32)).toBeNull();
    expect(forecastCameraBoundary({ x: 75, y: 0 }, { x: 74, y: 0 }, 1 / 60, true, 0.32)?.weight).toBeGreaterThan(0.95);
  });

  test.each([0.6, 4 / 3, 16 / 9])('limits lead on both axes without spending the safety margin at aspect %s', (aspect) => {
    for (const pitchDegrees of [0, 26, 34]) {
      const players = [{ x: -6, y: -3 }, { x: 5, y: 5 }];
      const center = { x: -48, y: 51 };
      constrainCameraLead(center, players[0], players[1], THREE.MathUtils.degToRad(pitchDegrees), 52, aspect, 72);
      expect(fitCombatCameraDistance({
        players, center, pitchDegrees, verticalFovDegrees: 52,
        aspect, minDistance: 0, horizontalInset: 0.92, verticalInset: 0.77,
      })).toBeLessThanOrEqual(72.00001);
    }
  });

  async function rigFixture({ onTestFinished }: TestContext, character: 'vanguard' | 'void_seer' = 'void_seer') {
    const view = { ...fighterView };
    const surface = fighterWell.surfaceDepth;
    const { P1, P2 } = getRenderSnapshot(createInitialState({ loadout: { P1: 'vanguard', P2: character } })).players;
    const outer = new THREE.Group();
    const paint = { createRadialGradient: () => ({ addColorStop: () => {} }), fillRect: () => {} };
    vi.stubGlobal('document', { createElement: () => ({ getContext: () => paint }) });
    vi.stubGlobal('fetch', async (url: string) => {
      const suffix = url.includes('.glb') ? 'glb' : 'fx.json';
      const model = character === 'vanguard' ? 'vanguard-v2' : 'void-seer-v1';
      const bytes = readFileSync(new URL(`./fighter3d/generated/${model}.${suffix}`, import.meta.url));
      return new Response(new Uint8Array(bytes));
    });
    onTestFinished(() => {
      Object.assign(fighterView, view);
      fighterWell.surfaceDepth = surface;
      vi.unstubAllGlobals();
    });
    const fighter = await createRiggedFighter(character, 'P2', 0);
    onTestFinished(() => fighter.dispose());
    outer.add(fighter.node);
    return { fighter, outer, P1, P2 };
  }

  test('a fixed pose projects the same at the centre and corners at both zoom levels', async (context) => {
    const { fighter, outer, P1, P2 } = await rigFixture(context);
    const aspect = 16 / 9;
    const pitch = THREE.MathUtils.degToRad(26);
    const camera = new THREE.OrthographicCamera();
    const points = ['head', 'hips', 'fx_foot_l', 'fx_wing_tip'].map(name => fighter.node.getObjectByName(name)!);
    const frame = (x: number, y: number, distance: number) => {
      fighterView.pitch = pitch;
      camera.right = distance * aspect / 2;
      camera.left = -camera.right;
      camera.top = distance / 2;
      camera.bottom = -camera.top;
      camera.updateProjectionMatrix();
      camera.position.set(0, -distance * Math.sin(pitch), distance * Math.cos(pitch));
      camera.lookAt(0, 0, 0);
      camera.updateMatrixWorld();
      outer.position.set(x, y, 0);
      fighter.update(outer, { ...P2, pos: { x, y } }, { ...P1, pos: { x: x - 16, y: y + 4 } }, distance === 60 ? 0 : 1, null);
      const pivot = new THREE.Vector3(x, y + FIGHTER_CENTRE_HEIGHT, 0).project(camera);
      return points.map(node => node.getWorldPosition(new THREE.Vector3()).project(camera).sub(pivot));
    };
    for (const distance of [60, 190]) {
      const reference = frame(0, 0, distance);
      for (const [x, y] of distance === 60 ? [[35, 15], [-32, -16]] : [[30, -58], [-41, 56]]) {
        frame(x, y, distance).forEach((point, i) => {
          expect(point.x).toBeCloseTo(reference[i].x, 5);
          expect(point.y).toBeCloseTo(reference[i].y, 5);
        });
      }
    }
  });

  function projectRig(node: THREE.Object3D) {
    const pitch = THREE.MathUtils.degToRad(26);
    const distance = 72;
    fighterView.pitch = pitch;
    const camera = new THREE.OrthographicCamera(-64, 64, 36, -36, 0.1, 500);
    camera.position.set(0, -distance * Math.sin(pitch), distance * Math.cos(pitch));
    camera.lookAt(0, 0, 0);
    camera.updateMatrixWorld();
    const pivot = new THREE.Vector3(0, FIGHTER_CENTRE_HEIGHT, 0).project(camera);
    return (name: string) => node.getObjectByName(name)!.getWorldPosition(new THREE.Vector3())
      .project(camera).sub(pivot).multiply(new THREE.Vector3(640, 360, 0));
  }

  test.for(['vanguard', 'void_seer'] as const)('%s stays readable turning out of a parry exchange', async (character, context) => {
    const { fighter, outer, P1, P2 } = await rigFixture(context, character);
    const point = projectRig(fighter.node);
    // Seed 16, around 25s. The target switches sides as Vigil comes out
    // of the dunk and Seer folds forward to start Void Step.
    const spans = [];
    for (let tick = -6; tick <= 12; tick++) {
      const dunking = character === 'vanguard' && tick < 0;
      const action = dunking ? {
        presentationAction: 'dunk', presentationPhase: 'active', presentationElapsedSeconds: 0,
      } as const : character === 'void_seer' && tick >= 4 ? {
        presentationAction: 'special', presentationPhase: 'startup', presentationElapsedSeconds: (tick - 4) / 60,
        voidStep: { phase: 'tell', dir: { x: 1, y: 0 } },
      } as const : { presentationAction: 'idle', presentationPhase: 'none' } as const;
      const own = { ...P2, ...action, pos: { x: 0, y: 0 } };
      const y = dunking || character === 'void_seer' ? 10 : -12;
      const opponent = { ...P1, parry: dunking ? 0.1 : 0, pos: { x: tick < 0 ? -16 : 16, y } };
      fighter.update(outer, own, opponent, (tick + 6) / 60, null);
      if (tick >= 0) spans.push(point('head').distanceTo(point('hips')));
    }
    expect(Math.min(...spans)).toBeGreaterThan(0.7 * Math.max(...spans));
  });

  test('Vigil releases the held launch without flipping his lance across his body', async (context) => {
    const { fighter, outer, P1, P2 } = await rigFixture(context, 'vanguard');
    const point = projectRig(fighter.node);
    // Seed 16, 27.6s. The target passes to the right as Vigil strikes.
    // Contact freezes him partway through turning to follow it.
    const tips: THREE.Vector3[] = [];
    for (let tick = -7; tick <= 12; tick++) {
      const action = tick < 0 ? {
        presentationAction: 'launch', presentationPhase: 'startup', presentationElapsedSeconds: (tick + 7) / 60,
      } as const : tick === 0 ? {
        presentationAction: 'launch', presentationPhase: 'active', presentationElapsedSeconds: 0,
      } as const : { presentationAction: 'attack_recovery', presentationPhase: 'recovery', launchFlash: 0.2 } as const;
      const own = { ...P2, ...action, pos: { x: 0, y: 0 } };
      const opponent = { ...P1, pos: { x: tick < -5 ? -3 : 3, y: -7 }, helpless: tick > 0 ? 1 : 0 };
      fighter.update(outer, own, opponent, (tick + 7) / 60, null);
      if (tick > 0) tips.push(point('fx_lance_tip'));
    }
    // The tip stays below the pivot as the arm swings back through.
    expect(Math.max(...tips.map(tip => tip.y))).toBeLessThan(0);
    for (let i = 1; i < tips.length; i++) expect(tips[i].distanceTo(tips[i - 1])).toBeLessThan(36);
  });

  test('a wrap does not spin Vigil’s wing and body around during a launch', async (context) => {
    const { fighter, outer, P1, P2 } = await rigFixture(context, 'vanguard');
    const points = ['head', 'hips', 'fx_wing_tip', 'fx_lance_tip'].map(name => fighter.node.getObjectByName(name)!);
    const play = (wrap: boolean) => {
      const frames = [];
      for (let tick = 0; tick <= 65; tick++) {
        const time = tick / 60;
        const launched = tick < 45;
        const own = { ...P2, pos: { x: 0, y: 0 }, ...(launched ? {
          helpless: 1, presentationAction: 'helpless', presentationPhase: 'sustain', presentationElapsedSeconds: time,
        } as const : {}) };
        // Isolate the change of bearing at the seam from the authored tumble.
        const opponent = { ...P1, pos: { x: wrap && tick >= 25 ? 40 : -40, y: 0 } };
        fighter.update(outer, own, opponent, time, null);
        frames.push(points.map(node => node.getWorldPosition(new THREE.Vector3())));
      }
      return frames;
    };
    const straight = play(false);
    const wrapped = play(true);
    for (let i = 25; i < 45; i++) {
      wrapped[i].forEach((point, j) => expect(point.distanceTo(straight[i][j])).toBeLessThan(0.001));
    }
    // After launch stun the fighter must still turn to face the opponent.
    expect(wrapped[65][2].distanceTo(straight[65][2])).toBeGreaterThan(1);
  });

  test('a dunk moves Seer into the well without applying a second scale inside the rig', async (context) => {
    const { fighter, outer, P1, P2 } = await rigFixture(context);
    const head = fighter.node.getObjectByName('head')!;
    fighterView.pitch = 0;
    fighterWell.surfaceDepth = () => 60;
    const worldSize = () => head.getWorldScale(new THREE.Vector3()).x;
    const recovering = { ...P2, pos: { x: 0, y: 0 }, recovering: 1,
      presentationAction: 'recover', presentationPhase: 'recovery' } as const;
    const scales = [0, 0.25, 0.5, 0.75, 1].map((recoveryProgress, i) => {
      fighter.update(outer, { ...recovering, recoveryProgress }, P1, i / 60, null);
      if (recoveryProgress === 0.5) expect(fighter.node.position.z).toBeLessThan(-40);
      return worldSize();
    });
    expect(Math.max(...scales) / Math.min(...scales)).toBeLessThan(1.01);
    fighter.update(outer, { ...recovering, recoveryProgress: 0.08, wellFall: 0 }, P1, 0.1, 'P1');
    expect(fighter.node.position.z).toBeCloseTo(0);
    fighter.update(outer, { ...recovering, recoveryProgress: 0.4, wellFall: 0.6 }, P1, 0.2, 'P1');
    expect(fighter.node.position.z).toBeLessThan(-40);
    expect(worldSize()).toBeCloseTo(scales[0], 5);
  });

  test.for(['vanguard', 'void_seer'] as const)('%s keeps one scale against the rim across a wall crossing', async (character, context) => {
    const { fighter, outer, P1, P2 } = await rigFixture(context, character);
    const head = fighter.node.getObjectByName('head')!;
    const hips = fighter.node.getObjectByName('hips')!;
    let reference = 0;
    // Freeze the pose and change only the window, position and depth.
    for (const [y, height] of [[4, 94], [-75, 178], [71, 178], [36, 125], [0, 94]]) {
      const pitch = THREE.MathUtils.degToRad(16);
      const camera = new THREE.OrthographicCamera(-height, height, height / 2, -height / 2, 0.1, 500);
      camera.position.set(0, -160 * Math.sin(pitch), 160 * Math.cos(pitch));
      camera.lookAt(0, 0, 0);
      camera.updateMatrixWorld();
      fighterView.pitch = pitch;
      outer.position.set(0, y, 0);
      fighter.update(outer, { ...P2, pos: { x: 0, y } }, { ...P1, pos: { x: -10, y } }, 0, null);
      const span = head.getWorldPosition(new THREE.Vector3()).project(camera)
        .sub(hips.getWorldPosition(new THREE.Vector3()).project(camera));
      const rim = new THREE.Vector3(72, 0, 0).project(camera).x - new THREE.Vector3(-72, 0, 0).project(camera).x;
      const ratio = Math.hypot(span.x, span.y / 2) / rim;
      if (!reference) reference = ratio;
      expect(ratio).toBeCloseTo(reference, 6);
    }
  });
});

describe('wrap framing', () => {
  test.each(['3d', 'sprite'] as const)('the vortex applies its own shrink only to sprites (%s)', renderer => {
    const saved = getFighterRendererPreference();
    const vortex = createStageVortex(new THREE.Scene());
    const playerMeshes = { P1: new THREE.Object3D(), P2: new THREE.Object3D() };
    const frame = getRenderSnapshot(createInitialState({ loadout: { P1: 'vanguard', P2: 'void_seer' } }));
    try {
      setFighterRendererPreference(renderer);
      const scales = [72, 75, -74, -70].map((y, i) => {
        frame.gameTime = i / 60;
        frame.players.P1.pos = { x: 0, y };
        playerMeshes.P1.scale.setScalar(1);
        vortex.update({ playerMeshes } as SceneContext, frame.gameTime, frame);
        return playerMeshes.P1.scale.x;
      });
      if (renderer === '3d') expect(scales).toEqual([1, 1, 1, 1]);
      else {
        expect(scales[1]).toBeLessThan(1);
        expect(scales[2]).toBeLessThan(1);
        expect(scales[3]).toBeGreaterThan(scales[2]);
      }
    } finally {
      setFighterRendererPreference(saved);
      vortex.dispose();
    }
  });

  test.each([0, 18, 26, 34])('balances projected top and bottom at %s degrees', (pitchDegrees) => {
    const players = [{ x: 0, y: -71 }, { x: 0, y: 64 }];
    const y = balancedCameraY(-71, 64, THREE.MathUtils.degToRad(pitchDegrees), 52, 0.73);
    const distances = players.map(player => fitCombatCameraDistance({
      players: [player], center: { x: 0, y }, pitchDegrees, verticalFovDegrees: 52,
      aspect: 16 / 9, minDistance: 0, verticalInset: 0.73,
    }));
    expect(distances[0]).toBeCloseTo(distances[1], 6);
  });

  test.each([-1, 1])('returns to the pair during launch stun after a vertical wrap (%s)', (sign) => {
    const frame = getRenderSnapshot(createInitialState({ loadout: { P1: 'void_seer', P2: 'bell' } }));
    const context: CombatCameraContext = {
      camera: new THREE.PerspectiveCamera(52, 16 / 9, 0.1, 500),
      arenaCamera: new THREE.OrthographicCamera(),
      cameraTarget: new THREE.Vector3(), lookAtTarget: new THREE.Vector3(),
      cameraPlayerTracks: { P1: new THREE.Vector2(), P2: new THREE.Vector2() },
      launchCameraActive: false, cameraZoomState: null, cameraRenderedPitchDegrees: 20,
      cameraPitchDegrees: 20, cameraLaunchPitchBoostDegrees: 0, cameraLookAtYOffset: 0,
    };
    // Both travel back towards one another before the defender recovers.
    // No attack by the pursuer is necessary to bring the shot back in.
    const { P1, P2 } = frame.players;
    P1.helpless = 1;
    P1.presentationAction = 'helpless';
    P2.presentationAction = 'idle';
    const heights: number[] = [];
    for (let tick = 0; tick <= 76; tick += 1) {
      const elapsed = Math.max(0, tick - 40);
      P1.pos = { x: 0, y: sign * (tick < 40 ? 12 + 1.6 * tick : -71 + 1.15 * elapsed) };
      P2.pos = { x: 3, y: -sign * 0.68 * elapsed };
      updateCamera(context, frame, tick ? 1 / 60 : 0, tick === 0);
      const distance = context.cameraZoomState!.distance;
      heights.push(distance);
      const camera = context.arenaCamera;
      camera.updateMatrixWorld();
      for (const player of [P1, P2]) {
        for (const dx of [-5, 5]) for (const dy of [-5, 5]) for (const z of [-5, 9]) {
          const point = new THREE.Vector3(player.pos.x + dx, player.pos.y + dy, z).project(camera);
          expect(Math.abs(point.x)).toBeLessThan(0.94);
          expect(Math.abs(point.y)).toBeLessThan(0.84);
        }
      }
    }
    const peak = Math.max(...heights);
    expect(peak / Math.min(...heights)).toBeLessThan(1.55);
    expect(heights[40]).toBeCloseTo(heights[39], 5);
    for (let tick = 30; tick < heights.length; tick++) {
      const change = heights[tick] / heights[tick - 30];
      expect(Math.max(change, 1 / change)).toBeLessThan(1.5);
    }
    expect(context.cameraZoomState!.distance).toBeLessThan(peak * 0.8);
  });
});
