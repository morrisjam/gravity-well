import { createEmptyPlayerInput } from '../input/frame';
import { formatGamepadBinding, formatKeyboardBinding, formatMouseBinding } from '../input/bindingEditor';
import { detectGamepadFamily } from '../input/controllerGlyphs';
import type { GameplayAction, InputBindingStore } from '../input/bindings';
import { applyBalanceScenario } from '../sim/balanceScenarios';
import { step } from '../sim/sim';
import type { GameState, PlayerFrameInput } from '../sim/types';

type Cue = 'breakLaunch' | 'launch' | 'boost' | 'dunk';
const names = { breakLaunch: 'Break', launch: 'Launch', boost: 'Hold boost', dunk: 'Dunk' };
// Cue points for Vigil's launch on the close-pressure starting marks.
const CHASE_FRAME = 16;
const DUNK_FRAME = 72;
const lessons = ['Break free', 'Burn their fuel', 'Chase the launch', 'Finish the fight'];

// The freeze at each cue is outside the simulation. Every action, including the
// final unguided attempt, must actually connect under the ordinary match rules.
export class FlightDrill {
  stage = 0;
  cue: Cue | null = null;
  message = '';
  private active = false;
  private ready = false;
  private frame = 0;
  private clock = 0;
  private hold = 0;
  private passed = false;
  private boosted = false;
  private dunked = false;

  prepare(state: GameState): void {
    const escape = this.stage === 0;
    applyBalanceScenario(state, escape ? 'launch_break_decision' : 'close_pressure');
    state.rules.allowDunkWin = true;
    const { P1, P2 } = state.players;
    if (escape) {
      P1.helpless = P2.helpless;
      P1.lastLaunchedBy = 'P2';
      P1.vel = { x: -92, y: -12 };
      P1.endLag = P1.cool.launch = P1.chain = P1.chainTimer = 0;
      P2.helpless = 0;
      P2.lastLaunchedBy = null;
      P2.vel = { x: -38, y: -4 };
    } else {
      P1.pos.x = -21;
      P2.pos.x = -14;
      P1.vel = { x: 0, y: 0 };
      P2.vel = { x: 0, y: 0 };
      if (this.stage >= 2) P2.fuel = P2.launchBreaks = 0;
    }
    this.cue = escape ? 'breakLaunch' : this.stage === 1 ? 'dunk' : this.stage === 2 ? 'launch' : null;
    this.message = [
      'You’re Vigil on the left. Spend one break to escape the launch.',
      'Watch the fuel ring on the right. Dunk the Hollow once.',
      'Their tank is empty. Launch them away from you.',
      'Their tank is empty again. Put the three moves together in slow motion.',
    ][this.stage];
    this.frame = this.clock = this.hold = 0;
    this.boosted = this.dunked = this.active = this.passed = this.ready = false;
  }

  private result(passed: boolean, message: string): void {
    this.passed = passed;
    this.message = message;
    this.cue = null;
    this.hold = passed ? 2.1 : 1.5;
  }

  tick(state: GameState, input: PlayerFrameInput, dt: number): boolean {
    if (this.hold > 0) {
      this.hold -= dt;
      if (this.hold <= 0) {
        if (this.passed && ++this.stage === lessons.length) return true;
        this.prepare(state);
      }
      return false;
    }
    if (!this.ready) {
      this.ready = !(input.breakLaunch || input.launch || input.dunk || input.boost);
      return false;
    }
    if (this.cue && !input[this.cue]) return false;
    if (this.stage === 2 && this.frame >= CHASE_FRAME && this.frame < DUNK_FRAME && !input.boost) {
      this.cue = 'boost';
      return false;
    }
    if (!this.active && !this.cue && !input.launch) {
      if (input.boost || input.dunk) this.message = 'Launch first, then boost after them and dunk up close.';
      return false;
    }
    // Read a one-frame button tap even at the slowest playback rate.
    const tap = !this.active || !!this.cue || (input.dunk && !this.dunked && (this.stage !== 2 || this.frame >= DUNK_FRAME));
    this.active = true;
    this.cue = null;
    this.clock += this.stage >= 2 ? 0.4 : 1;
    if (this.clock < 1 && !tap) return false;
    this.clock = Math.max(0, this.clock - 1);
    const { P1, P2 } = state.players;
    const p1 = this.stage === 3 ? input : createEmptyPlayerInput();
    if (this.stage === 0) p1.breakLaunch = input.breakLaunch;
    if (this.stage === 1) p1.dunk = input.dunk;
    if (this.stage === 2) {
      p1.launch = this.frame === 0 && input.launch;
      p1.boost = this.frame >= CHASE_FRAME && input.boost;
      p1.dunk = this.frame >= DUNK_FRAME && input.dunk;
    }
    step(state, { p1, p2: createEmptyPlayerInput() }, dt);
    this.frame++;
    this.boosted ||= P1.boostActive;
    this.dunked ||= P1.dunkStartup > 0 || P1.dunkActive > 0;
    if (this.stage === 0 && P1.launchBreaks < 2) {
      this.result(true, 'Free. The small lights beside your portrait count your remaining breaks.');
    } else if (P2.recovering > 0) {
      this.result(true, 'They survived. A dunk costs them fuel. Dunk again when the ring is empty to win.');
    } else if (state.winner === 'P1') {
      this.result(true, this.stage === 2 ? 'That’s a knockout. Now try it without prompts.' : 'First win secured. Launch, chase, dunk on empty.');
    } else if (this.stage === 2 && this.frame === CHASE_FRAME) {
      this.cue = 'boost';
      this.message = 'Keep holding boost to chase. Leave the stick centred to track them.';
    } else if (this.stage === 2 && this.frame === DUNK_FRAME && this.boosted) {
      this.cue = 'dunk';
      this.message = 'You’re in reach. Dunk now while their ring is empty.';
    } else if (this.dunked && !P1.dunkStartup && !P1.dunkActive) {
      this.result(false, 'Out of reach. Hold boost until the fighters meet, then dunk.');
    } else if (this.frame >= 125) {
      this.result(false, this.boosted ? 'Too late. Dunk as you catch them.' : 'Hold boost after the launch to close the gap.');
    }
    return false;
  }
}

export class FirstFlight extends FlightDrill {
  readonly panel = document.createElement('section');
  private title = document.createElement('strong');
  private prompt = document.createElement('p');
  private key = document.createElement('kbd');

  constructor(private bindings: InputBindingStore, private pad: () => Gamepad | null) {
    super();
    this.panel.className = 'first-flight';
    this.panel.setAttribute('aria-live', 'polite');
    this.panel.append(this.title, this.prompt, this.key);
    document.body.append(this.panel);
  }

  private controls(action: GameplayAction): string {
    const profile = this.bindings.getProfile();
    const pad = this.pad();
    const button = profile.gamepad.P1[action];
    const key = profile.keyboard.P1[action];
    const mouse = profile.mouse.P1[action];
    const label = pad && button !== null ? formatGamepadBinding(button, detectGamepadFamily(pad)) : '';
    return [
      label && 'Pad ' + label,
      key !== null && (label ? 'Key ' : '') + formatKeyboardBinding(key),
      key === null && mouse !== null && formatMouseBinding(mouse),
    ].filter(Boolean).join(' / ') || 'Bind in Controls';
  }

  show(paused: boolean): void {
    this.panel.hidden = paused;
    const title = `0${this.stage + 1} / 04   ·   ${lessons[this.stage]}`;
    const hint = this.cue ? `${names[this.cue]}   ${this.controls(this.cue)}` : '';
    if (this.title.textContent !== title) this.title.textContent = title;
    if (this.prompt.textContent !== this.message) this.prompt.textContent = this.message;
    if (this.key.textContent !== hint) this.key.textContent = hint;
  }
}
