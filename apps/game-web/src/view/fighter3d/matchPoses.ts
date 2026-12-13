import * as THREE from 'three';
import type { PlayerId } from '../../sim/types';
import { OPEN_AT, replyAt, type MatchSequence, type SpeakerShot } from '../matchSequence';
import { FighterRig, FIGHTER_CENTRE_HEIGHT, loadFighterAsset, type Gesture } from './fighterRig';
import { resolveSeatPalette } from './preferences';
import { resolveFighterPalette } from './palettes';
import type { ClipFrame } from './clipMapping';
import { MatchLighting } from './matchLighting';

const smooth = THREE.MathUtils.smoothstep;
const X_AXIS = new THREE.Vector3(1, 0, 0);

interface Motion {
  pose: ClipFrame;
  from?: ClipFrame;
  weight?: number;
  gesture: Gesture;
  roll?: number;
}

/** Clip frames are the Blender keys. The pilot's gesture leads their first syllable. */
export function matchMotion(id: string, victory: boolean, time: number, cue: number, spoken: number): Motion {
  const beat = time - cue;
  const rise = smooth(beat, -0.32, 0.63);
  const settle = smooth(beat, 0.68, 1.48);
  const breath = Math.sin(time * 2.7);
  const accent = smooth(spoken, 0, 0.4) - smooth(spoken, 0.44, 1.18);
  const salute = rise - (victory ? 0.035 : 0.18) * settle;
  const frame = (clip: string, frame: number): ClipFrame => ({ clip, frame });
  const idle = (clip: string) => frame(clip, 1 + (time * 20) % 47);
  switch (id) {
    case 'vanguard': {
      // The single wing fans out as he gives ground. On victory the off hand
      // comes to the breastplate, followed by a measured bow of the helm.
      const bow = smooth(spoken, 0, 0.65) - 0.72 * smooth(spoken, 0.72, 1.58);
      if (victory) return {
        from: frame('VG_wing_cycle', 18), pose: idle('VG_rest'), weight: smooth(time, 0, 1.1),
        gesture: [
          ['upper_arm.L', 38 * salute, 46 * salute, -23 * salute], ['forearm.L', 88 * salute],
          ['head', 17 * bow], ['chest', 6 * bow], ['wing_1', -34 * salute], ['wing_2', -12 * settle],
          ['upper_arm.R', -10 * salute], ['hand.R', 10 * salute],
        ],
      };
      return {
        from: idle('VG_rest'), pose: frame('VG_wing_cycle', 1 + 17 * rise + 5 * settle),
        weight: rise - 0.32 * settle,
        gesture: [['head', 8 * (1 - rise) - 3 * rise], ['forearm.R', 9 * salute], ['chest', 4 * settle]],
      };
    }
    case 'void_seer': {
      // Cloud hands, then on victory the one-legged crane, the tail counterbalancing.
      const key = victory ? 91 + 35 * smooth(time, 0.06, 1.66) + 16 * smooth(time, 1.66, 4.4)
        : 36 + 22 * rise + 22 * smooth(beat, 0.6, 1.95);
      return {
        pose: frame('VS_taichi', key),
        gesture: [['head', victory ? -4 + 8 * accent : 7 * (1 - rise), 0, -7 * salute],
          ['tail_3', 0, 0, 8 * breath], ['tail_6', 0, 0, 12 * Math.sin(time * 2.7 - 0.8)]],
      };
    }
    case 'abyssal': {
      // Each pair of arms trails the mantle. Gather the catch, then curl it in.
      const curl = 44 - 24 * rise;
      const arms: Gesture = Array.from({ length: 6 }, (_, i) =>
        ['tentacle_' + (i + 1) + '_3', 12 * Math.sin(time * 2.8 - i * 0.7), 0, 5 * breath] as const);
      return {
        from: idle('AB_idle'),
        pose: victory ? frame('AB_reel', 1 + 5 * rise + 3 * settle) : frame('AB_tentacle_cycle', curl),
        weight: victory ? 0.95 * salute : 0.46 + 0.3 * salute,
        gesture: [['body', -12 * salute + 4 * breath + 7 * accent], ['eyes', 7 * settle],
          ['fin.L', 0, 0, 14 * salute], ['fin.R', 0, 0, -14 * salute], ...arms],
        roll: 0.08 * (rise - settle),
      };
    }
    case 'bell': {
      // A single toll. The eye opens to speak, or closes slowly for the fallen.
      const key = victory ? 36 - 34 * smooth(spoken, 0.14, 1.62) : 5 + 31 * rise;
      const ring = Math.sin(beat * 5) * Math.exp(-Math.max(0, beat) * 1.25) * rise;
      return {
        pose: frame('BL_intro', key),
        gesture: [['chain_L_1', 0, 0, 17 * ring], ['chain_R_1', 0, 0, 20 * ring],
          ['chain_C_1', 14 * ring], ['eye', 0, -10 * salute]],
        roll: 0.17 * ring,
      };
    }
    default: {
      // The Hollow uncurls abruptly on the echo. Its jaw moves after the wings.
      const unfurl = smooth(beat, -0.15, victory ? 0.74 : 0.36);
      return {
        pose: frame('DU_wing_cycle', 18 + 24 * unfurl + 12 * settle),
        gesture: [['neck', 11 - 19 * unfurl], ['head', -6 * unfurl, 0, 15 * settle],
          ['jaw', 21 * (unfurl - 0.68 * settle) + 15 * accent], ['forearm.L', -13 * unfurl], ['forearm.R', -15 * unfurl]],
        roll: -0.08 * (unfurl - settle),
      };
    }
  }
}

// Vertical field at the eye plane, angle around the armour and height of
// the eye in the composition. Carillon and the Abyssal have no human head.
const FRAMING: Record<string, { height: number; yaw: number; winYaw: number; eye: number }> = {
  vanguard:  { height: 4.25, yaw: 16, winYaw: 8, eye: 0.405 },
  void_seer: { height: 3.85, yaw: 14, winYaw: -8, eye: 0.4 },
  duelist:   { height: 3.95, yaw: 18, winYaw: 6, eye: 0.37 },
  abyssal:   { height: 4.8, yaw: -2, winYaw: -12, eye: 0.46 },
  bell:      { height: 4.65, yaw: 20, winYaw: -8, eye: 0.45 },
};

/** Stay on one side of the line between the fighters. A short dolly and
 * a shallow arc give the near shoulder parallax against the far wing. */
function frameSpeaker(camera: THREE.PerspectiveCamera, shot: SpeakerShot, id: string,
  eyes: THREE.Vector3, aspect: number, victory: boolean): void {
  const { height, yaw, winYaw, eye } = FRAMING[id];
  const side = shot.seat === 'P1' ? 1 : -1;
  const travel = smooth(shot.progress, 0, 1);
  const angle = THREE.MathUtils.degToRad(side * ((victory ? winYaw : yaw) - 4 + 8 * travel));
  const elevation = id === 'abyssal' ? (victory ? -9 : -17) : -4;
  const pitch = THREE.MathUtils.degToRad(elevation + travel * 3);
  const span = height * Math.max(1, 1.04 / aspect) * (1.07 - 0.12 * travel);
  const distance = span / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
  camera.aspect = aspect;
  camera.updateProjectionMatrix();
  camera.position.set(Math.sin(angle) * Math.cos(pitch), Math.sin(pitch), Math.cos(angle) * Math.cos(pitch))
    .multiplyScalar(distance).add(eyes);
  camera.lookAt(eyes);
  camera.translateX(side * Math.min(1.9, aspect) * span * (victory ? 0.075 : 0.115));
  camera.translateY((eye - 0.5) * span);
}

/** Separate skeletons over the cached match meshes keep the gameplay blends,
 * movement history, hit effects and camera entirely out of the cutaway. */
export async function createMatchPoses(sequence: MatchSequence) {
  const { cast, winner } = sequence;
  const ids: PlayerId[] = winner ? [winner] : ['P1', 'P2'];
  const assets = await Promise.all(ids.map(id => loadFighterAsset(cast[id])));
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-10, 10, 6, -6, 0.1, 200);
  camera.position.z = 50;
  const portrait = new THREE.PerspectiveCamera(31, 1, 0.1, 100);
  const lighting = new MatchLighting();
  const eyes = new THREE.Vector3();
  const rightEye = new THREE.Vector3();
  const reply = cast.lines.opening ? replyAt(cast) : 1.3;
  const actors = ids.map((seat, index) => {
    const id = cast[seat];
    const palette = resolveFighterPalette(id, resolveSeatPalette(seat, id, cast[seat === 'P1' ? 'P2' : 'P1']));
    const rig = new FighterRig(assets[index], palette, { detail: 'close', shading: lighting });
    // At speaking distance the combat-sized halos hide the lenses.
    rig.fx.viewScale = 0.58;
    scene.add(rig.root, rig.fx.group);
    const cue = winner ? 0.54 : seat === cast.first ? OPEN_AT : reply;
    const left = rig.root.getObjectByName('fx_eye_l');
    const right = rig.root.getObjectByName('fx_eye_r');
    return { seat, id, rig, cue, left, right, glow: new THREE.Color(palette.energy) };
  });
  let last = 0;
  return {
    draw(renderer: THREE.WebGLRenderer, backdrop: THREE.PerspectiveCamera) {
      const { aspect } = backdrop;
      const t = sequence.elapsed;
      const dt = Math.min(0.1, Math.max(0, t - last));
      last = t;
      const enter = smooth(t, 0, 0.82);
      const turn = smooth(t, 0.08, 1.78);
      const shot = sequence.speakerShot;
      const height = Math.max(winner ? 13.5 : 15.3, (winner ? 15 : 25) / aspect) * (1.07 - 0.07 * turn);
      camera.top = height / 2;
      camera.bottom = -height / 2;
      camera.right = aspect * height / 2;
      camera.left = -camera.right;
      camera.updateProjectionMatrix();
      const lens = shot ? portrait : camera;
      if (!shot) lighting.update(backdrop, camera);
      for (const { seat, id, rig, cue, left, right, glow } of actors) {
        const visible = !shot || shot.seat === seat;
        rig.root.visible = visible;
        rig.fx.setVisible(visible);
        if (!visible) continue;
        const side = seat === 'P1' ? 1 : -1;
        const beat = t - cue;
        const lift = smooth(beat, -0.3, 0.5) - smooth(beat, 0.55, 1.7);
        const motion = matchMotion(id, !!winner, t, cue, sequence.victoryBeat);
        const x = winner ? 0 : -side * (Math.min(7.2, camera.right * 0.49) + 1.8 * (1 - enter) - 0.46 * lift);
        const bob = 0.15 * Math.sin(t * 2.4 + side) + lift * 0.24;
        rig.root.position.set(x, height * 0.069 - FIGHTER_CENTRE_HEIGHT + bob, 0);
        const yaw = id === 'abyssal' ? 0.84 : id === 'vanguard' ? 0.53 : 0.31;
        rig.setFacing(side, 'mirror', winner ? 1.12 + (yaw - 1.12) * turn : 0.5 + 0.36 * enter - 0.13 * lift);
        rig.setTilt(X_AXIS, -0.39);
        // Raise the mantle clear of the Abyssal's eyes. The Seer turns her
        // face toward the lens while her counting hand stays in profile.
        const bank = id === 'abyssal' ? (winner ? 0.22 * turn : 0.48) : 0;
        rig.setRoll(side * ((motion.roll ?? 0) + bank));
        const glance = id === 'void_seer' ? -0.21 - 0.09 * lift : 0.11 + 0.055 * lift;
        rig.setHeadTurn(shot ? side * (winner ? -0.06 : glance)
          : winner ? -0.24 * turn : 0.28 + 0.18 * lift);
        rig.setDrift(0.76, t + (side > 0 ? 0 : 0.86));
        rig.pose(motion.pose, motion.from, motion.weight, undefined, motion.gesture);
        if (shot) {
          if (left && right) left.getWorldPosition(eyes).lerp(right.getWorldPosition(rightEye), 0.5);
          else rig.centre(eyes);
          // Leave a little of the hover in the shot instead of pinning the
          // eyes to one pixel as the body rises and settles.
          eyes.y -= bob * 0.45;
          frameSpeaker(portrait, shot, id, eyes, aspect, !!winner);
          lighting.update(backdrop, portrait);
        }
        // The sail, closing eyelids and raised arms shouldn't trigger flight
        // ribbons, a second wake flash or a Reel attack.
        const quiet = id === 'vanguard' ? 'VG_rest' : id === 'bell' ? 'BL_idle'
          : winner && id === 'abyssal' ? 'AB_idle' : null;
        const fxPose = quiet ? { clip: quiet, frame: 1 } : motion.pose;
        rig.updateEffects(dt, fxPose, lens.position, glow);
      }
      const autoClear = renderer.autoClear;
      renderer.autoClear = false;
      try {
        renderer.clearDepth();
        renderer.render(scene, lens);
      } finally {
        renderer.autoClear = autoClear;
      }
    },
    dispose() { for (const { rig } of actors) rig.dispose(); },
  };
}
