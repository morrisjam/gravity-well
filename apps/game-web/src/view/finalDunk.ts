import { detectGamepadFamily, formatGamepadButtonLabel } from '../input/controllerGlyphs';
import type { RenderSnapshot } from '../sim/types';
import { roundFinishSnapshot } from './roundCeremony';

// Store only a match point's last 1.35 seconds at the 60 Hz simulation rate.
// Half speed plus the first beat of follow-through makes a three-second shot.
const CAPACITY = 81;
const FOLLOW = 0.3;

export class DunkHistory {
  private frames: RenderSnapshot[] = [];
  private cursor = 0;

  record(frame: RenderSnapshot): void {
    this.frames[this.cursor] = frame;
    this.cursor = (this.cursor + 1) % CAPACITY;
  }

  clear(): void {
    this.frames.length = 0;
    this.cursor = 0;
  }

  get duration(): number { return this.frames.length / 30 + FOLLOW; }

  sample(seconds: number): RenderSnapshot | null {
    const size = this.frames.length;
    if (!size || seconds >= this.duration) return null;
    const start = size < CAPACITY ? 0 : this.cursor;
    const index = Math.min(size - 1, Math.floor(seconds * 30));
    const frame = this.frames[(start + index) % size];
    const follow = seconds - size / 30;
    return follow > 0 && frame.winner ? roundFinishSnapshot(frame, follow / 2, frame.winner) : frame;
  }
}

export class FinalDunk {
  private button = document.createElement('button');
  private elapsed = 0;
  private held = this.pressed();
  private skipped = false;
  private paused = false;

  constructor(private history: DunkHistory) {
    const pad = Array.from(navigator.getGamepads?.() ?? []).find(Boolean);
    this.button.className = 'dunk-replay';
    this.button.type = 'button';
    const title = document.createElement('strong');
    title.textContent = 'Final dunk  ·  Replay';
    const label = pad ? ' / ' + formatGamepadButtonLabel(0, detectGamepadFamily(pad.id)) : '';
    this.button.append(title, 'Enter' + label + '   Skip');
    this.button.onclick = () => { this.skipped = true; };
    document.body.append(this.button);
    window.addEventListener('keydown', this.skip, true);
  }

  private pressed(): boolean {
    return Array.from(navigator.getGamepads?.() ?? []).some(pad => pad?.buttons[0]?.pressed);
  }

  private skip = (e: KeyboardEvent): void => {
    if (this.paused || !['Enter', 'Space', 'NumpadEnter'].includes(e.code)) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    if (!e.repeat) this.skipped = true;
  };

  tick(dt: number, paused: boolean): RenderSnapshot | null {
    const down = this.pressed();
    if (!paused && !this.paused && down && !this.held) this.skipped = true;
    this.paused = this.button.hidden = paused;
    this.held = down;
    if (!paused) this.elapsed += dt;
    this.button.style.setProperty('--elapsed', Math.min(1, this.elapsed / this.history.duration).toString());
    return this.skipped && !paused ? null : this.history.sample(this.elapsed);
  }

  dispose(): void {
    window.removeEventListener('keydown', this.skip, true);
    this.button.remove();
  }
}
