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
let crossing = 0;
let result = '';
let resultUntil = 0;
let lastDraw = 0;

function setPause(value: boolean) {
  paused = value;
  lastDraw = 0;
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
  result = '';
  resultUntil = 0;
  crossing = 0;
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
  plant: 'Planting', arm: 'Line live', catch: 'Caught', pass: 'Passed clean',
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
    const brake = mode.value === 'brake';
    if (crossing) {
      // Let the player practise the conversion against a predictable target.
      // The second demonstration coasts through and parries the follow-up.
      p2 = createEmptyPlayerInput();
      p2.parry = brake && lab.tick === crossing;
    } else {
      p2 = approach(lab, brake);
      p2.special = lab.mirror && lab.tick === 0;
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
    const contact = kind === 'catch' || kind === 'pass';
    const target = owner === 'P1' ? 'P2' : 'P1';
    notice = (contact ? target : owner) + ' · ' + cues[kind];
    until = lab.tick + (kind === 'catch' ? 12 : kind === 'pass' ? 40 : 18);
    if (scripted && owner === 'P1' && contact) {
      crossing = lab.tick;
      result = kind === 'catch' ? 'Caught P2. Launch with F + T.' : 'P2 coasted through. Watch for the parry.';
    }
  }
  if (scripted) {
    const launched = lab.game.players.P2.helpless > 0;
    if (launched || lab.tick >= (crossing ? crossing + 42 : 105)) {
      if (launched && !crossing) result = 'Early launch. Wait for the catch before pressing F + T.';
      else if (!crossing) result = 'Missed the approach. Plant first with R.';
      else if (mode.value === 'boost') result = launched
        ? 'Catch into launch. Try the same timing against a brake with 2.'
        : 'Caught P2 without a launch. A live opponent can still parry.';
      else result = 'Clean pass. Releasing boost keeps the pilot in control.';
      scripted = false;
      resultUntil = lab.tick + 165;
      until = 0;
    }
  }
}

function seat(id: PlayerId) {
  const p = lab.game.players[id];
  const line = lab.lines[id];
  const root = document.getElementById(id)!;
  root.querySelector('i')!.style.transform = 'scaleX(' + p.fuel / p.maxFuel + ')';
  root.querySelector('span')!.textContent = Math.ceil(p.fuel) + ' fuel  ·  ' + p.launchBreaks + ' breaks';
  const status = root.querySelector('.readout div')!;
  const trap = root.querySelector('.trap')!;
  trap.textContent = line ? lab.tick < line.deploy ? 'Planting' : lab.tick < line.arm
    ? 'Arming · ' + (line.arm - lab.tick) + 'f' : 'LIVE · ' + (line.expire - lab.tick) + 'f'
    : '';
  if (p.helpless || p.recovering || p.stunned || p.parry) {
    status.textContent = p.helpless ? 'Launched' : p.recovering ? 'Recovering' : p.stunned ? 'Stunned' : 'Parry';
  } else if (lab.tick < lab.boostUnlock[id]) {
    status.textContent = 'Boost locked · ' + (lab.boostUnlock[id] - lab.tick) + 'f';
  } else if (p.cool.special > 0) {
    status.textContent = (id === 'P1' || lab.mirror ? 'Tripline' : 'Special') + ' · ' + p.cool.special.toFixed(1) + 's';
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
  const p1 = lab.game.players.P1.pos;
  const p2 = lab.game.players.P2.pos;
  if (result && (scripted || lab.tick < resultUntil)) hint.textContent = result;
  else if (mode.value === 'chase') hint.textContent = 'Hold F and tap Y together to intercept the empty pilot. Tripline is locked during launch.';
  else if (scripted) hint.textContent = mode.value === 'brake'
    ? 'Plant with R. Watch P2 release boost and coast through.'
    : 'Plant with R for 8 fuel. Wait for P2 · Caught, then launch with F + T.';
  else if (Math.hypot(p2.x - p1.x, p2.y - p1.y) < 12 && !unavailable(lab, 'P1')) {
    hint.textContent = 'Close range. Plant behind P2 to catch a retreat.';
  } else hint.textContent = 'Release boost or super through. A caught pilot can still attack and parry.';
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
  if ((!paused && started && !lab.game.winner) || now - lastDraw >= 160 || !lastDraw) {
    render();
    lastDraw = now;
  }
  requestAnimationFrame(frame);
}

reset();
requestAnimationFrame(frame);
