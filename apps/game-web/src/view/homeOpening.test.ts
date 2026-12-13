import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { HomeOpening } from './homeOpening';

function fakeVideo() {
  const classes = new Set<string>();
  return {
    classList: { add: (name: string) => classes.add(name), contains: (name: string) => classes.has(name) },
    setAttribute: vi.fn(), removeAttribute: vi.fn(), remove: vi.fn(), load: vi.fn(), pause: vi.fn(),
    play: vi.fn(async () => {}),
    onplaying: null as (() => void) | null,
    onended: null as (() => void) | null,
    volume: 1, muted: false,
  };
}

describe('title opening', () => {
  let opening: HomeOpening;
  let video: ReturnType<typeof fakeVideo>;
  let now: number;
  let volume: number;

  beforeEach(() => {
    now = 0;
    volume = 0.7;
    video = fakeVideo();
    vi.spyOn(performance, 'now').mockImplementation(() => now);
    vi.stubGlobal('window', new EventTarget());
    vi.stubGlobal('document', Object.assign(new EventTarget(), {
      body: { append: vi.fn() }, hasFocus: () => true, hidden: false, createElement: () => video,
    }));
    vi.stubGlobal('KeyboardEvent', class extends Event {});
    opening = new HomeOpening(() => volume);
    opening.enable();
  });

  afterEach(() => {
    opening.disable();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  test('loads on idle, reads the latest volume and waits for fresh activity after the end', () => {
    now = 29_999;
    opening.poll([]);
    expect(document.body.append).not.toHaveBeenCalled();
    window.dispatchEvent(new Event('pointermove'));
    now += 1;
    opening.poll([]);
    expect(video.play).not.toHaveBeenCalled();
    volume = 0;
    now += 30_000;
    opening.poll([]);
    expect(video.muted).toBe(true);
    video.onplaying();
    expect(opening.playing).toBe(true);
    video.onended();
    expect(video.remove).toHaveBeenCalled();
    now += 60_000;
    opening.poll([]);
    expect(video.play).toHaveBeenCalledTimes(1);
  });

  test('consumes the skip tap and its click, then accepts the next tap', () => {
    now = 30_000;
    opening.poll([]);
    video.onplaying();
    const tap = () => window.dispatchEvent(new Event('pointerdown', { cancelable: true }));
    expect(tap()).toBe(false);
    expect(window.dispatchEvent(Object.assign(new Event('click', { cancelable: true }), { detail: 1 }))).toBe(false);
    expect(opening.playing).toBe(false);
    expect(tap()).toBe(true);
  });

  test('ignores drift and resting triggers, consumes a second pad until release', () => {
    const pad: Gamepad = {
      connected: true, id: 'Generic controller', index: 1, timestamp: 0, vibrationActuator: null,
      axes: [0.1, 0, -1], mapping: '', buttons: [{ pressed: false, touched: false, value: 0 }],
    };
    now = 30_000;
    opening.poll([null, pad]);
    video.onplaying();
    const pressed = { ...pad, buttons: [{ pressed: true, touched: true, value: 1 }] };
    expect(opening.poll([null, pressed])).toBe(true);
    expect(opening.poll([null, pressed])).toBe(true);
    expect(opening.playing).toBe(false);
    expect(opening.poll([null, pad])).toBe(false);
    expect(opening.poll([null, pressed])).toBe(false);
  });

  test('retries autoplay muted and releases the media when the tab is hidden', async () => {
    video.play.mockRejectedValueOnce(new DOMException('Gesture required', 'NotAllowedError'));
    now = 30_000;
    opening.poll([]);
    await Promise.resolve();
    expect(video.play).toHaveBeenCalledTimes(2);
    expect(video.muted).toBe(true);
    video.onplaying();
    Object.assign(document, { hidden: true });
    document.dispatchEvent(new Event('visibilitychange'));
    expect(video.pause).toHaveBeenCalled();
    expect(video.removeAttribute).toHaveBeenCalledWith('src');
    now += 60_000;
    opening.poll([]);
    expect(video.play).toHaveBeenCalledTimes(2);
  });

  test('abandons a stalled load and does not arm while away from the title', () => {
    now = 30_000;
    opening.poll([]);
    now += 12_000;
    opening.poll([]);
    expect(video.remove).toHaveBeenCalled();
    opening.disable();
    now += 60_000;
    opening.poll([]);
    expect(video.play).toHaveBeenCalledTimes(1);
  });
});
