import * as THREE from 'three';
import type { PlayerId } from '../../sim/types';
import { ARM, WINDUP, type Lab, type Line, type Signal } from './lab';

const colors = { P1: '#52ddff', P2: '#ff78ae' };

// Greybox measuring arms behind the shoulders, open at rest and pinched
// together at deployment. Hide on large poses that leave the hover stance.
function createArms(scene: THREE.Scene, owner: PlayerId) {
  const pair = new THREE.Group();
  const ivory = new THREE.MeshStandardMaterial({ color: '#fff2cd', emissive: '#38323b' });
  const accent = new THREE.MeshBasicMaterial({ color: colors[owner] });
  const strut = new THREE.BoxGeometry(0.54, 5.3, 0.7);
  const tip = new THREE.BoxGeometry(1.45, 0.52, 0.76);
  const arms = [-1, 1].map(sign => {
    const pivot = new THREE.Group();
    const beam = new THREE.Mesh(strut, ivory);
    const tooth = new THREE.Mesh(tip, accent);
    beam.position.y = 2.65;
    tooth.position.set(-0.48 * sign, 5.28, 0);
    pivot.add(beam, tooth);
    pivot.position.x = sign * 2.1;
    pair.add(pivot);
    return { pivot, sign };
  });
  scene.add(pair);
  return (lab: Lab, line: Line | null) => {
    const p = lab.game.players[owner];
    pair.visible = (owner === 'P1' || lab.mirror) && !lab.game.winner && !(p.helpless || p.recovering
      || p.stunned || p.superBoost || p.boostActive || p.launchStartup || p.launchActive || p.dunkStartup || p.dunkActive);
    pair.position.set(p.pos.x, p.pos.y + 5.1, -1.2);
    const close = line ? Math.max(0, 1 - Math.abs(lab.tick - line.deploy) / WINDUP) : 0;
    for (const { pivot, sign } of arms) pivot.rotation.z = sign * (0.79 * close - 0.6);
  };
}

// Paint in arena units. One reusable transparent plane per seat, beneath
// the rig's guard diamond (order 30), above the well and trails.
export function createLineView(scene: THREE.Scene, owner: PlayerId) {
  const arms = createArms(scene, owner);
  const canvas = document.createElement('canvas');
  canvas.width = 768;
  canvas.height = 192;
  const ctx = canvas.getContext('2d')!;
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  // The white core communicates a rule even at full zoom. Keep stage fog on the rigs.
  const material = new THREE.MeshBasicMaterial({
    map, transparent: true, toneMapped: false, fog: false, depthTest: false, depthWrite: false,
  });
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(24, 6), material);
  plane.renderOrder = 15;
  scene.add(plane);
  const color = colors[owner];
  const ink = '#090a21';
  let snap: { line: Line; tick: number; caught: boolean } | null = null;

  function stroke(points: number[], width: number, style: string) {
    ctx.strokeStyle = style;
    ctx.lineWidth = width;
    ctx.beginPath();
    ctx.moveTo(points[0], points[1]);
    for (let i = 2; i < points.length; i += 2) ctx.lineTo(points[i], points[i + 1]);
    ctx.stroke();
  }

  function draw(line: Line, tick: number, burst: number) {
    const dx = line.b.x - line.a.x;
    const dy = line.b.y - line.a.y;
    const half = Math.hypot(dx, dy) / 2;
    plane.position.set(line.a.x + dx / 2, line.a.y + dy / 2, 0);
    plane.rotation.z = Math.atan2(dy, dx);
    ctx.setTransform(32, 0, 0, 32, 384, 96);
    ctx.clearRect(-12, -3, 24, 6);
    const live = tick >= line.arm;
    const gap = 2 * Math.min(1, Math.max(0, (line.arm - tick) / ARM));
    const closing = Math.max(0, (line.deploy - tick) / WINDUP);
    const bar = [-half, 0, half, 0];
    if (!burst) {
      const flash = live ? Math.max(0, 1 - (tick - line.arm) / 9) : 0;
      stroke(bar, live ? 1.35 + flash : .88, ink);
      ctx.setLineDash(live ? [] : [0.7, 0.5]);
      stroke(bar, live ? 1 + flash : 0.32, color);
      ctx.setLineDash([]);
      if (live) stroke(bar, 0.54 + flash * .7, 'white');
    }
    for (const sign of [-1, 1]) {
      ctx.save();
      ctx.scale(sign, 1);
      if (burst && snap?.caught) {
        stroke([half + burst * 2, 0, half * burst, burst * 2.4], .86, 'white');
        stroke([half + burst * 2, 0, half * burst, -burst * 2.4], .74, color);
      }
      ctx.translate(half + gap + burst * 2, 0);
      const height = 1.28 + closing * .65 + (burst && snap?.caught ? burst : 0);
      const bracket = [-0.8, -height, 0.4, -height, 0.4, height, -0.8, height];
      stroke(bracket, 1.1, ink);
      stroke(bracket, 0.46, color);
      for (const y of owner === 'P1' ? [0] : [-0.43, 0.43]) {
        stroke([0.22, y, 1.4, y], 0.77, ink);
        stroke([0.22, y, 1.4, y], 0.37, 'white');
      }
      ctx.restore();
    }
    map.needsUpdate = true;
  }

  return {
    signal(line: Line | null, kind: Signal['kind'], tick: number) {
      if (line && (kind === 'catch' || kind === 'pass')) snap = { line, tick, caught: kind === 'catch' };
    },
    render(lab: Lab) {
      const line = lab.lines[owner];
      arms(lab, line);
      if (line || lab.tick === 0 || (snap && lab.tick - snap.tick >= 12)) snap = null;
      plane.visible = !!(line || snap);
      if (line || snap) {
        const burst = snap ? (lab.tick - snap.tick + 1) / 12 : 0;
        material.opacity = 1 - (snap?.caught ? burst ** 2 : burst);
        draw(line ?? snap!.line, lab.tick, burst);
      }
    },
  };
}

let audio: AudioContext | undefined;
export function enableClicks() {
  if (!window.AudioContext) return;
  audio ??= new AudioContext();
  if (audio.state === 'suspended') void audio.resume();
}

export function click(kind: Signal['kind']) {
  if (!audio || (kind !== 'arm' && kind !== 'catch')) return;
  for (const offset of kind === 'arm' ? [0, 0.068] : [0]) {
    const t = audio.currentTime + offset;
    const tone = audio.createOscillator();
    const gain = audio.createGain();
    tone.type = 'triangle';
    tone.frequency.setValueAtTime(kind === 'catch' ? 440 : offset ? 1650 : 1200, t);
    tone.frequency.exponentialRampToValueAtTime(110, t + 0.055);
    gain.gain.setValueAtTime(0.22, t);
    gain.gain.exponentialRampToValueAtTime(0.001, t + 0.07);
    tone.connect(gain).connect(audio.destination);
    tone.start(t);
    tone.stop(t + 0.08);
  }
}
