import { confirmButtonIndex, detectGamepadFamily, formatGamepadButtonLabel } from '../../input/controllerGlyphs';
import type { ControllerAssignments } from '../../input/controllerOwnership';

/** Match scenes belong to the local pilot. Mirror GamepadInput's fallback only
 * while the controller runtime is loading, never when P1 has disconnected. */
export function pilotGamepad(
  pads: readonly (Gamepad | null)[],
  assignments?: ControllerAssignments,
): Gamepad | null {
  if (!assignments) return pads.find(pad => pad !== null) ?? null;
  return assignments.P1 === null ? null : pads[assignments.P1] ?? null;
}

/** Sample a fresh confirm, ignoring a held button on entry, resume or pad swap. */
export class PresentationConfirm {
  private index: number | undefined = -1;
  private id: string | undefined;
  private button = 0;
  private paused = false;
  down = false;

  constructor(private read: () => Gamepad | null, private label: Pick<Node, 'textContent'>) {
    this.poll(false);
  }

  poll(paused: boolean): boolean {
    let pad: Gamepad | null;
    try {
      pad = this.read();
    } catch {
      // A browser can expose getGamepads but deny access to the current document.
      pad = null;
    }
    const same = pad?.index === this.index && pad?.id === this.id;
    if (!same) {
      this.index = pad?.index;
      this.id = pad?.id;
      const family = detectGamepadFamily(pad?.id ?? '');
      this.button = confirmButtonIndex(family);
      this.label.textContent = (pad ? formatGamepadButtonLabel(this.button, family) : 'Enter') + '   Skip';
    }
    const input = pad?.buttons[this.button];
    const down = !!input && (input.pressed || input.value > 0.5);
    const pressed = same && !paused && !this.paused && down && !this.down;
    this.paused = paused;
    this.down = down;
    return pressed;
  }
}
