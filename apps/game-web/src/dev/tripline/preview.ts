import { createInputBindingStore } from '../../input/bindings';
import { createCombinedInput } from '../../input/combined';
import { createEmptyPlayerInput } from '../../input/frame';
import { createGamepadInput } from '../../input/gamepad';
import { createKeyboardInput } from '../../input/keyboard';
import { createAiController, tickAiController } from '../../sim/ai';
import { PLAYER_IDS } from '../../sim/constants';
import { getRenderSnapshot } from '../../sim/sim';
import type { FrameInput, PlayerId } from '../../sim/types';
import { setFighterPalettePreference } from '../../view/fighter3d/preferences';
import { PILOT_NAMES } from '../../view/matchLines';
import { renderFrame } from '../../view/render';
import { createScene, resizeScene } from '../../view/scene';
import { approach, createLab, DT, NAME, stepLab, unavailable, type Signal } from './lab';
import { click, createLineView, enableClicks } from './visual';

const mode = document.querySelector<HTMLSelectElement>('#mode')!;
const opponent = document.querySelector<HTMLSelectElement>('#opponent')!;
const empty = document.querySelector<HTMLInputElement>('#empty')!;
const pause = document.querySelector<HTMLButtonElement>('#pause')!;
const output = document.querySelector('output')!;
const hint = document.querySelector<HTMLElement>('#hint')!;
const second = document.querySelector<HTMLElement>('#second')!;
const padGuide = second.textContent;
const bindings = createInputBindingStore(null);
const controls = createCombinedInput([createKeyboardInput(bindings), createGamepadInput(bindings)]);
const names = { ...PILOT_NAMES, mirror: NAME } as Record<string, string>;
for (const id of ['duelist', 'bell', 'mirror', 'abyssal', 'void_seer', 'vanguard']) {
  opponent.add(new Option(names[id], id));
}
document.title = NAME + ' · Tripline rehearsal';
setFighterPalettePreference(1);
const scene = createScene(document.querySelector('canvas')!);
window.addEventListener('resize', () => resizeScene(scene));
const views = { P1: createLineView(scene.scene, 'P1'), P2: createLineView(scene.scene, 'P2') };

let lab: ReturnType<typeof createLab>;
let ai: ReturnType<typeof createAiController>;
let scripted = false;
let paused = false;
let started = false;
let notice = '';
let until = 0;
let accumulator = 0;
let tapped = false;

function setPause(value: boolean) {
  paused = value;
  tapped = false;
  pause.textContent = paused ? 'Resume · Space' : 'Pause · Space';
  pause.blur();
}

function reset() {
  const chase = mode.value === 'chase';
  empty.disabled = chase;
  lab = createLab(opponent.value, empty.checked, chase);
  ai = createAiController({ seed: 601, profileId: 'cadet' });
  scripted = mode.value === 'boost' || mode.value === 'brake';
  started = false;
  until = accumulator = 0;
  setPause(false);
  second.textContent = mode.value === 'local'
    ? 'P2   ·   IJKL Move   /   O Boost   /   P Super   /   [ Special   /   ] Launch   /   \\ Dunk   /   \' Parry   /   ; Break'
    : padGuide;
  document.querySelector('#P1 strong')!.textContent = 'P1  /  ' + NAME;
  document.querySelector('#P2 strong')!.textContent = names[opponent.value] + '  /  P2';
  if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
}

mode.onchange = opponent.onchange = empty.onchange = reset;
document.querySelector<HTMLButtonElement>('#reset')!.onclick = reset;
pause.onclick = () => setPause(!paused);
window.addEventListener('pointerdown', enableClicks);
window.addEventListener('keydown', event => {
  if (event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
  enableClicks();
  if (event.target instanceof HTMLSelectElement) return;
  if (event.code === 'KeyR' && !paused) tapped = true;
  if (event.code === 'Space') {
    event.preventDefault();
    setPause(!paused);
  } else if (event.code === 'Enter') {
    event.preventDefault();
    reset();
  } else if (/^Digit[1-5]$/.test(event.code)) {
    mode.selectedIndex = Number(event.code.slice(-1)) - 1;
    reset();
  }
});
window.addEventListener('blur', () => { if (started) setPause(true); });

const cues: Record<Signal['kind'], string> = {
  plant: 'Planting', arm: 'Live', catch: 'Caught · 12f boost lock', pass: 'Passed clean',
  cancel: 'Line cancelled', expire: 'Expired', rim: 'Too close to rim',
};

function advance(keys: FrameInput) {
  if (lab.game.winner) return;
  if (!started) {
    started = Object.values(keys.p1).some(Boolean)
      || (mode.value === 'local' && Object.values(keys.p2).some(Boolean));
    if (!started) return;
  }
  let p2 = keys.p2;
  if (scripted) {
    p2 = approach(lab, mode.value === 'brake');
    p2.special = lab.mirror && lab.tick === 0;
    if (lab.game.players.P2.pos.x < -35 || lab.tick >= 105 || lab.game.players.P2.helpless) {
      p2.parry = mode.value === 'brake';
      scripted = false;
    }
  } else if (mode.value !== 'local' && mode.value !== 'chase') {
    const result = tickAiController(lab.game, 'P2', ai);
    ai = result.next;
    p2 = result.input;
    if (lab.mirror) p2.special = !unavailable(lab, 'P2') && lab.tick % 30 === 0;
  } else if (mode.value === 'chase') {
    p2 = createEmptyPlayerInput();
  }
  const before = { ...lab.lines };
  const events = stepLab(lab, { p1: keys.p1, p2 });
  for (const { owner, kind } of events) {
    views[owner].signal(before[owner], kind, lab.tick);
    click(kind);
    notice = owner + ' · ' + cues[kind];
    until = lab.tick + (kind === 'plant' || kind === 'arm' ? 18 : 75);
  }
}

function seat(id: PlayerId) {
  const p = lab.game.players[id];
  const line = lab.lines[id];
  const root = document.getElementById(id)!;
  root.querySelector('i')!.style.transform = 'scaleX(' + p.fuel / p.maxFuel + ')';
  root.querySelector('span')!.textContent = Math.ceil(p.fuel) + ' fuel  ·  ' + p.launchBreaks + ' breaks';
  const status = root.querySelector('.readout div')!;
  if (line) {
    status.textContent = lab.tick < line.deploy ? 'Planting' : lab.tick < line.arm
      ? 'Arming · ' + (line.arm - lab.tick) + 'f' : 'LIVE · ' + (line.expire - lab.tick) + 'f';
  } else if (p.helpless || p.recovering || p.stunned || p.parry) {
    status.textContent = p.helpless ? 'Launched' : p.recovering ? 'Recovering' : p.stunned ? 'Stunned' : 'Parry';
  } else if (lab.tick < lab.boostUnlock[id]) {
    status.textContent = 'Boost locked · ' + (lab.boostUnlock[id] - lab.tick) + 'f';
  } else if (p.cool.special > 0) {
    status.textContent = 'Special · ' + p.cool.special.toFixed(1) + 's';
  } else if (id === 'P1' || lab.mirror) {
    status.textContent = unavailable(lab, id) || 'Tripline ready';
  } else status.textContent = p.superBoost ? 'Super' : p.boostActive ? 'Boost' : 'Free';
}

function render() {
  const winner = lab.game.winner;
  for (const id of PLAYER_IDS) {
    views[id].render(lab);
    seat(id);
  }
  output.textContent = winner ? winner + ' wins · Enter to reset' : paused ? 'Paused' : !started
    ? 'Move or attack to begin' : lab.tick < until ? notice : scripted ? 'Approach' :
      mode.value === 'local' ? 'Local versus' : mode.value === 'chase' ? 'Finish drill' : 'Cadet AI';
  hint.textContent = mode.value === 'chase' ? 'Hold F and tap Y together to intercept the empty pilot. Tripline is locked during launch.'
    : scripted ? 'Tap R now to plant for 8 fuel. As the pilot reaches the white bar, press F + T to launch.'
    : 'White catches ordinary boost. Release boost to pass, or super through. Dunk an empty pilot to win.';
  renderFrame(scene, getRenderSnapshot(lab.game));
}

let last = performance.now();
function frame(now: number) {
  const elapsed = Math.max(0, Math.min(0.1, (now - last) / 1000));
  last = now;
  if (!paused) {
    accumulator += elapsed;
    while (accumulator >= DT) {
      const keys = controls.getFrameInput();
      if (tapped) keys.p1.special = true;
      tapped = false;
      advance(keys);
      accumulator -= DT;
    }
  }
  render();
  requestAnimationFrame(frame);
}

reset();
requestAnimationFrame(frame);
