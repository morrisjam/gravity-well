import { detectGamepadFamily, formatGamepadButtonLabel } from '../input/controllerGlyphs';
import type { PlayerId } from '../sim/types';
import type { SceneContext } from './scene';
import type { AudioSystem } from './audio/system';
import { PILOT_NAMES } from './matchLines';
import { MatchSequence, FADE_OUT, sampleId } from './matchSequence';
import type { createMatchPoses } from './fighter3d/matchPoses';

function confirmDown(): boolean {
  return Array.from(navigator.getGamepads?.() ?? []).some(pad => pad?.buttons[0]?.pressed);
}

/** The HUD and two skeletons only live for this shot. Late loads cannot reopen a skipped shot. */
export class MatchPresentation {
  private readonly element = document.createElement('div');
  private readonly title = document.createElement('div');
  private readonly caption = document.createElement('div');
  private poses?: Awaited<ReturnType<typeof createMatchPoses>>;
  private loading = true;
  private waited = 0;
  private disposed = false;
  private skipping = false;
  private held = confirmDown();
  private skipKey = '';
  private wasPaused = false;

  constructor(readonly sequence: MatchSequence, private readonly audio: AudioSystem, ready: Promise<unknown>) {
    const { winner, cast } = sequence;
    const root = this.element;
    root.className = 'gw-cinema';
    root.dataset.shot = winner ? 'victory' : 'faceoff';
    const title = this.title;
    title.className = 'gw-cinema-title';
    const mirror = cast.P1 === cast.P2;
    title.textContent = winner ? (mirror ? winner : PILOT_NAMES[cast[winner]]) + ' wins' : 'Rite of Descent';
    root.append(title);
    for (const id of ['P1', 'P2'] as const) {
      const card = document.createElement('div');
      card.className = 'gw-cinema-pilot';
      card.dataset.seat = id;
      const portrait = document.createElement('img');
      const expression = winner ? id === winner ? 'triumphant' : 'defeated' : 'focused';
      portrait.src = '/assets/pilots/' + cast[id] + '/' + expression + '.jpg';
      portrait.alt = '';
      const label = document.createElement('span');
      label.textContent = (mirror ? id + '  ' : '') + PILOT_NAMES[cast[id]];
      card.append(portrait, label);
      root.append(card);
    }
    this.caption.className = 'gw-cinema-caption';
    this.caption.setAttribute('role', 'status');
    const skip = document.createElement('button');
    skip.type = 'button';
    skip.className = 'gw-cinema-skip';
    const pad = Array.from(navigator.getGamepads?.() ?? []).find(Boolean);
    const button = pad ? ' / ' + formatGamepadButtonLabel(0, detectGamepadFamily(pad.id)) : '';
    skip.textContent = 'Enter' + button + '   Skip';
    skip.addEventListener('click', () => { this.skipping = true; });
    root.append(this.caption, skip);
    document.body.append(root);
    window.addEventListener('keydown', this.key, true);
    window.addEventListener('keyup', this.release, true);
    window.addEventListener('blur', this.release);
    const load = import('./fighter3d/matchPoses').then(module => {
      if (!this.disposed) return module.createMatchPoses(sequence);
    }).then(poses => {
      if (this.disposed || root.classList.contains('portraits-only')) poses?.dispose();
      else this.poses = poses;
    }).catch(() => {
      // The portraits and captions can carry the scene even without the GLB.
      root.classList.add('portraits-only');
    });
    void Promise.allSettled([load, ready]).then(() => { this.loading = false; });
  }

  private readonly key = (event: KeyboardEvent) => {
    if (this.element.hidden || (event.key !== 'Enter' && event.code !== 'Space')) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (!event.repeat) {
      this.skipKey = event.code;
      this.skipping = true;
    }
  };

  private readonly release = (event: Event) => {
    if (event.type === 'blur' || (event as KeyboardEvent).code === this.skipKey) this.skipKey = '';
  };

  /** Return true once, when the caller should hand control to the next phase. */
  tick(dt: number, paused: boolean, announcerIdle: boolean): boolean {
    const down = confirmDown();
    if (!paused && !this.wasPaused && down && !this.held) this.skipping = true;
    this.wasPaused = paused;
    this.held = down;
    this.element.hidden = paused;
    if (paused || this.skipping) {
      this.audio.syncSpeech(null, 0);
      // Consume the entire press. A held confirm must never invoke Play Again
      // or spend an arcade continue when the results screen opens.
      return !paused && !down && !this.skipKey;
    }
    // Never stall on a missing media request.
    if (this.loading && this.waited < 1.25) {
      this.waited += Math.min(0.08, dt);
      if (this.waited >= 1.25 && !this.poses) this.element.classList.add('portraits-only');
    } else this.sequence.advanceFrame(dt, announcerIdle);
    return this.sequence.done && !down;
  }

  /** Keep the lit throat in the look room on the far side of the frame. */
  get backdropFocus() {
    const shot = this.poses && this.sequence.speakerShot;
    return shot ? { x: (shot.seat === 'P1' ? 1 : -1) * (0.48 - shot.progress * 0.045), y: -0.14 } : { x: 0, y: 0.1 };
  }

  draw(scene: SceneContext, subtitles: boolean): void {
    const { elapsed, remaining, speech, winner } = this.sequence;
    this.poses?.draw(scene.renderer, scene.camera);
    const speaker: PlayerId | null = speech?.speaker ?? winner;
    const root = this.element;
    this.title.hidden = !!this.poses && !!this.sequence.speakerShot;
    root.dataset.speaker = speaker ?? '';
    root.style.setProperty('--curtain', String(1 - Math.max(0, Math.min(1, elapsed / 0.25, remaining / FADE_OUT))));
    const text = subtitles && speech ? speech.take.text : '';
    if (text !== this.caption.textContent) this.caption.textContent = text;
    this.audio.syncSpeech(speech && !root.hidden && !this.skipping ? sampleId(speech.take) : null, speech?.offset ?? 0);
  }

  dispose(): void {
    this.disposed = true;
    this.audio.syncSpeech(null, 0);
    this.poses?.dispose();
    window.removeEventListener('keydown', this.key, true);
    window.removeEventListener('keyup', this.release, true);
    window.removeEventListener('blur', this.release);
    this.element.remove();
  }
}
