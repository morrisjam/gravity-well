import { expect, test } from 'vitest';
import { pilotGamepad, PresentationConfirm } from './presentationConfirm';

function pad(index: number, id: string, held = -1): Gamepad {
  return {
    index, id, mapping: 'standard', axes: [], connected: true, timestamp: 0,
    buttons: [0, 1].map(button => ({
      pressed: held === button, touched: held === button, value: held === button ? 1 : 0,
    })),
  } as unknown as Gamepad;
}

test('only the assigned pilot can skip, including when their pad is not the first connected', () => {
  const pads = [pad(0, 'Xbox', 0), null, pad(2, 'Nintendo Switch Pro')];
  const owners = { P1: 2, P2: 0 };
  const label = { textContent: '' };
  const input = new PresentationConfirm(() => pilotGamepad(pads, owners), label);
  expect(input.down).toBe(false);
  expect(label.textContent).toBe('A   Skip');
  pads[2] = pad(2, 'Nintendo Switch Pro', 0);
  expect(input.poll(false)).toBe(false);
  pads[2] = pad(2, 'Nintendo Switch Pro', 1);
  expect(input.poll(false)).toBe(true);
  expect(input.poll(false)).toBe(false);
  expect(pilotGamepad(pads, { P1: null, P2: 0 })).toBeNull();
  expect(pilotGamepad([null, pads[2]])).toBe(pads[2]);
});

test('blocked controller access leaves the keyboard prompt usable', () => {
  const label = { textContent: '' };
  const input = new PresentationConfirm(() => { throw new DOMException('Permission denied', 'SecurityError'); }, label);
  expect(input.poll(false)).toBe(false);
  expect(input.down).toBe(false);
  expect(label.textContent).toBe('Enter   Skip');
});

test('opening, unpausing and reconnecting with confirm held all require a fresh press', () => {
  let active: Gamepad | null = pad(1, 'Xbox', 0);
  const label = { textContent: '' };
  const input = new PresentationConfirm(() => active, label);
  expect(input.poll(false)).toBe(false);
  expect(input.down).toBe(true);
  active = pad(1, 'Xbox');
  input.poll(true);
  active = pad(1, 'Xbox', 0);
  expect(input.poll(false)).toBe(false);
  active = null;
  input.poll(false);
  expect(label.textContent).toBe('Enter   Skip');
  active = pad(1, 'DualSense', 0);
  expect(input.poll(false)).toBe(false);
  expect(label.textContent).toBe('Cross   Skip');
  active = pad(1, 'DualSense');
  input.poll(false);
  active = pad(1, 'DualSense', 0);
  expect(input.poll(false)).toBe(true);
});
