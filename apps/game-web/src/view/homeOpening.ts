const IDLE_MS = 30_000;
const STALL_MS = 12_000;

/** Attract mode belongs to the title screen. No media request is made until it goes idle. */
export class HomeOpening {
  private listeners: AbortController | null = null;
  private video: HTMLVideoElement | null = null;
  private idleSince = 0;
  private lastProgress = 0;
  private skipKey = '';
  private skipClick = false;
  private waitForRelease = false;

  public constructor(private readonly getVolume: () => number) {}

  public get playing(): boolean {
    return this.video?.classList.contains('playing') ?? false;
  }

  public enable(): void {
    this.disable();
    this.listeners = new AbortController();
    const { signal } = this.listeners;
    for (const type of ['keydown', 'pointerdown', 'click', 'wheel'] as const) {
      window.addEventListener(type, this.onInput, { capture: true, passive: false, signal });
    }
    window.addEventListener('pointermove', this.onMove, { passive: true, signal });
    window.addEventListener('blur', this.onFocusChange, { signal });
    window.addEventListener('focus', this.onFocusChange, { signal });
    document.addEventListener('visibilitychange', this.onFocusChange, { signal });
  }

  public disable(): void {
    this.listeners?.abort();
    this.listeners = null;
    this.skipKey = '';
    this.skipClick = false;
    this.waitForRelease = false;
    this.reset();
  }

  private readonly onFocusChange = (): void => {
    if (this.idleSince !== Infinity) this.reset();
  };

  private readonly onMove = (): void => {
    // Once the film is on screen, a stray mouse movement shouldn't interrupt it.
    if (!this.playing) this.reset();
  };

  private readonly onInput = (event: Event): void => {
    const key = event instanceof KeyboardEvent ? event : null;
    const repeat = key?.repeat && key.key === this.skipKey;
    if (key && !key.repeat) this.skipKey = this.playing ? key.key : '';
    // Touch browsers can deliver a click to Enter after pointerdown removes the film.
    const followUp = this.skipClick && event.type === 'click' && (event as MouseEvent).detail > 0;
    if (event.type !== 'wheel') this.skipClick = event.type === 'pointerdown' && this.playing;
    if (this.playing || repeat || followUp) {
      event.preventDefault();
      event.stopImmediatePropagation();
    }
    this.reset();
  };

  /** Use the menu's existing frame loop, including pads that don't own the menu. */
  public poll(pads: readonly (Gamepad | null)[]): boolean {
    if (!this.listeners) return false;
    const active = pads.some((pad) => pad && (
      pad.buttons.some((button) => button.pressed || button.value > 0.5)
      // Nonstandard pads can report resting triggers as -1 on spare axes.
      || pad.axes.some((axis, i) => i < (pad.mapping === 'standard' ? 4 : 2) && Math.abs(axis) >= 0.55)
    ));
    if (active) {
      if (this.playing) this.waitForRelease = true;
      this.reset();
      return this.waitForRelease;
    }
    this.waitForRelease = false;
    const now = performance.now();
    if (this.video) {
      if (now - this.lastProgress >= STALL_MS) this.finish(this.video);
    } else if (now - this.idleSince >= IDLE_MS && !document.hidden && document.hasFocus()) {
      void this.start();
    }
    return false;
  }

  private async start(): Promise<void> {
    const video = document.createElement('video');
    this.video = video;
    this.lastProgress = performance.now();
    video.className = 'home-opening';
    video.setAttribute('aria-label', 'Gravity Well opening. Press any key or button to skip.');
    video.playsInline = true;
    video.disablePictureInPicture = true;
    const volume = this.getVolume();
    video.volume = volume;
    video.muted = volume === 0;
    video.onplaying = () => {
      video.classList.add('playing');
      this.lastProgress = performance.now();
    };
    video.ontimeupdate = () => { this.lastProgress = performance.now(); };
    video.onended = video.onerror = () => this.finish(video);
    video.src = 'assets/cinematics/opening.mp4';
    document.body.append(video);
    try {
      await video.play();
    } catch (error) {
      if (video !== this.video) return;
      // On a fresh visit the browser may require a gesture before allowing sound.
      if (!video.muted && error instanceof DOMException && error.name === 'NotAllowedError') {
        video.muted = true;
        await video.play().catch(() => this.finish(video));
      } else {
        this.finish(video);
      }
    }
  }

  private finish(video: HTMLVideoElement): void {
    if (this.video !== video) return;
    this.reset();
    // Play once per idle period. Wait for fresh input before trying again.
    this.idleSince = Infinity;
  }

  private readonly reset = (): void => {
    this.idleSince = performance.now();
    const video = this.video;
    if (!video) return;
    this.video = null;
    video.onplaying = video.ontimeupdate = video.onended = video.onerror = null;
    video.pause();
    video.removeAttribute('src');
    video.load();
    video.remove();
  };
}
