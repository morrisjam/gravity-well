import { detectGamepadFamily, formatGamepadButtonLabel } from '../input/controllerGlyphs';
import { endings } from './arcadeEnding';
import { stories, type Beat, type Winner } from './arcadeStories';
import { makeTableau } from './arcadeTableaux';
import { PILOT_NAMES } from './matchLines';
import './arcadeFinale.css';

interface Levels {
  masterVolume: number;
  voiceVolume: number;
  sfxVolume: number;
}

function pads() {
  try {
    return Array.from(navigator.getGamepads?.() ?? []);
  } catch {
    return [];
  }
}

function skipDown() {
  return pads().some(pad => [0, 1, 9, 16].some(index => {
    const button = pad?.buttons[index];
    return button && (button.pressed || button.value > .35);
  }));
}

// Keep short, scene-local samples stoppable, including a pending play() on slow storage.
function score(id: Winner, levels: Levels, mix: { master: number; sfx: number; voice: number }) {
  const sounds: { at: number; audio: HTMLAudioElement }[] = [];
  for (const [at, path, gain] of stories[id].cues) {
    const bus = path.startsWith('pilots/') ? mix.voice * levels.voiceVolume : mix.sfx * levels.sfxVolume;
    const volume = Math.min(1, levels.masterVolume * mix.master * bus * gain);
    if (!volume) continue;
    const audio = new Audio('./assets/audio/' + path + '.mp3');
    audio.volume = volume;
    audio.preload = 'auto';
    sounds.push({ at, audio });
  }
  let next = 0;
  return {
    tick(t: number) {
      while (next < sounds.length && t >= sounds[next].at) {
        const { audio } = sounds[next++];
        if (audio.readyState >= 3) void audio.play().catch(() => {});
      }
    },
    stop() {
      for (const { audio } of sounds) audio.pause();
    },
  };
}

export async function playArcadeFinale(
  winner: string,
  current: () => boolean,
  levels: Levels,
  mix = { master: 1, sfx: 1, voice: 1 },
): Promise<void> {
  if (!Object.prototype.hasOwnProperty.call(stories, winner) || !current()) return;
  const id = winner as Winner;
  const story = stories[id];
  const ending = endings[id];
  const reduced = document.documentElement.dataset.reducedMotion === 'true'
    || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const root = document.createElement('dialog');
  root.className = 'arc-finale';
  root.style.setProperty('--ink', ending.ink);
  root.dataset.winner = id;
  root.setAttribute('aria-label', PILOT_NAMES[id] + ' · ' + ending.title);
  root.innerHTML = `
    <header><span></span><button type="button"></button></header>
    <div class="arc-frame"><div class="arc-stage"></div><div class="arc-paint"></div></div>
    <footer role="status" aria-atomic="true"><strong></strong><div></div></footer>`;
  root.querySelector('span')!.textContent = ending.title;
  const button = root.querySelector('button')!;
  const pad = pads().find(Boolean);
  const key = pad ? formatGamepadButtonLabel(0, detectGamepadFamily(pad.id)) : 'Enter';
  button.textContent = key + '  /  Skip';
  const frame = root.querySelector<HTMLElement>('.arc-frame')!;
  frame.style.backgroundImage = `url("./assets/stages/backgrounds/${story.sky}-v1.svg")`;
  const draw = makeTableau(root.querySelector<HTMLElement>('.arc-stage')!, id);
  const paint = root.querySelector<HTMLElement>('.arc-paint')!;
  const label = root.querySelector('strong')!;
  const caption = root.querySelector('footer div')!;
  const faces = story.beats.map(({ speaker = id, face }) => {
    const img = new Image();
    img.alt = '';
    img.src = `./assets/pilots/${speaker}/${face}.jpg`;
    img.onerror = () => { img.hidden = true; };
    return img;
  });
  const sound = score(id, levels, mix);
  let beat: Beat | undefined;
  let elapsed = 0;
  let last = performance.now();
  let held = skipDown();
  let done = false;
  const keys = new Set<string>();
  const skip = () => {
    done = true;
    sound.stop();
  };
  const keydown = (event: KeyboardEvent) => {
    if (!['Enter', ' ', 'Escape', 'Backspace'].includes(event.key)) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    keys.add(event.code || event.key);
    if (!event.repeat) skip();
  };
  const keyup = (event: KeyboardEvent) => { keys.delete(event.code || event.key); };
  const blur = () => keys.clear();
  const visibility = () => {
    last = performance.now();
    if (document.hidden) sound.stop();
  };

  function render() {
    const index = story.beats.filter(item => item.at <= elapsed).length - 1;
    const next = story.beats[index];
    if (beat !== next) {
      beat = next;
      paint.replaceChildren(faces[index]);
      label.textContent = next.line.startsWith('[') ? '' : PILOT_NAMES[next.speaker ?? id];
      caption.textContent = next.line;
      // Static mid-beat illustrations preserve the reveals without moving or flashing.
      if (reduced) draw((next.at + (story.beats[index + 1]?.at ?? story.seconds)) / 2);
    }
    if (!reduced) {
      draw(elapsed);
      paint.style.transform = `scale(${1 + .07 * elapsed / story.seconds})`;
      frame.style.opacity = String(Math.max(0, Math.min(1, elapsed * 2, (story.seconds - elapsed) * 2)));
    }
    sound.tick(elapsed);
  }

  try {
    document.body.append(root);
    root.showModal();
    button.onclick = skip;
    root.oncancel = event => { event.preventDefault(); skip(); };
    window.addEventListener('keydown', keydown, true);
    window.addEventListener('keyup', keyup, true);
    window.addEventListener('blur', blur);
    document.addEventListener('visibilitychange', visibility);
    while (current() && root.open) {
      const down = skipDown();
      if (down && !held) skip();
      held = down;
      // A press must be released before the menu starts sampling Run Again.
      if (done && !down && !keys.size) break;
      if (!done && !document.hidden) render();
      const now = await new Promise<number>(resolve => requestAnimationFrame(resolve));
      if (!document.hidden) elapsed += Math.max(0, Math.min(.1, (now - last) / 1000));
      last = now;
      if (elapsed >= story.seconds) done = true;
    }
  } finally {
    window.removeEventListener('keydown', keydown, true);
    window.removeEventListener('keyup', keyup, true);
    window.removeEventListener('blur', blur);
    document.removeEventListener('visibilitychange', visibility);
    sound.stop();
    root.close();
    root.remove();
  }
}
