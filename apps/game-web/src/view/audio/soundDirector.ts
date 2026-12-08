import type { CharacterId } from '../../sim/characters';
import type { PlayerId, RenderSnapshot } from '../../sim/types';
import { detectOutcomes, type FighterOutcome, type OutcomeFrame } from '../fighter3d/outcomes';
import type { RoundIntroCall } from '../roundCeremony';
import type { AnnouncerLine } from './soundLibrary';
import { SOUND_LOOPS } from './soundLibrary';
import type { AudioEvent, AudioLoopRequest } from './types';

// Sound that follows what is on screen rather than single combat events: the vortex bed and
// its lightning, each fighter's thruster hum, attack wind-ups, the round's countdown and
// finish, and the announcer (soundLibrary.ts). main.ts feeds it the shown snapshot each
// frame; the combat hits themselves come from the effects events (render.ts).

export interface SoundDirectorOutput {
  emit(event: AudioEvent): void;
  setLoop(key: string, request: AudioLoopRequest | null): void;
}

export interface SoundDirectorFrame {
  /** Wall-clock seconds. */
  now: number;
  /** The match as shown, or null with no match on screen (title and menus). */
  snapshot: RenderSnapshot | null;
  /** The round-start call on screen (roundCeremony.ts), if any. */
  roundCall: RoundIntroCall | null;
  /** The game is paused: hold the beds, play nothing new. */
  paused: boolean;
}

/** Announcer lines' lengths in seconds, to queue one after another. */
const LINE_SECONDS: Readonly<Record<AnnouncerLine, number>> = {
  round_1: 1.1, round_2: 1.1, final_round: 1.25, engage: 1,
  launch: 1.02, dunk: 0.97, parry: 0.76, break: 0.81, clash: 0.91,
  perfect: 1.02, vanguard_wins: 1.62, hollow_wins: 1.65, lost_to_the_well: 1.49,
};
const LINE_GAP_SECONDS = 0.12;
/** Hit calls no closer than this, so a flurry doesn't chatter. */
const HIT_CALL_SPACING_SECONDS = 1.6;
const HIT_CALLS: Partial<Record<FighterOutcome, AnnouncerLine>> = {
  launch_hit: 'launch', dunk_hit: 'dunk', parried: 'parry', launch_break: 'break', clash: 'clash',
};
const WIN_LINES: Partial<Record<CharacterId, AnnouncerLine>> = { vanguard: 'vanguard_wins', duelist: 'hollow_wins' };
/** The countdown tick climbs a step for each count. */
const COUNT_PITCH: Readonly<Record<string, number>> = { 3: 1, 2: 1.12, 1: 1.26 };
const LIGHTNING_GAP_SECONDS: readonly [number, number] = [5, 11];
/** Thruster hum: speed (arena units a second) for full level, the idle level, and boost lift. */
const THRUSTER_FULL_SPEED = 70;
const THRUSTER_IDLE = 0.18;
const THRUSTER_BOOST = 0.3;
/** Position jumps bigger than this in a frame are wraps or resets, not movement. */
const MAX_FRAME_MOVE = 40;
const PLAYER_IDS: readonly PlayerId[] = ['P1', 'P2'];

interface QueuedLine {
  line: AnnouncerLine;
  at: number;
}

export class SoundDirector {
  private previous: RenderSnapshot | null = null;
  private previousTime = 0;
  private roundCallKey = '';
  private nextLightningAt = 0;
  private lastHitCallAt = -Infinity;
  private announcerBusyUntil = 0;
  private readonly queue: QueuedLine[] = [];
  private finishStarted = false;
  private flashCalled = false;

  constructor(private readonly output: SoundDirectorOutput, private readonly random: () => number = Math.random) {}

  update(frame: SoundDirectorFrame): void {
    const { now, snapshot, paused } = frame;
    const dt = Math.max(0, now - this.previousTime);
    this.previousTime = now;
    // The vortex bed runs under everything, a little lower in the menus.
    this.output.setLoop('ambience', { sampleId: SOUND_LOOPS.ambience, bus: 'sfx', level: snapshot ? 1 : 0.8 });
    if (paused) {
      this.releaseThrusters();
      return;
    }
    if (now >= this.nextLightningAt) {
      if (this.nextLightningAt > 0) {
        this.output.emit({ type: 'stage.lightning', pan: (this.random() * 2 - 1) * 0.6, gain: 0.6 + this.random() * 0.4 });
      }
      this.nextLightningAt = now + LIGHTNING_GAP_SECONDS[0] + this.random() * (LIGHTNING_GAP_SECONDS[1] - LIGHTNING_GAP_SECONDS[0]);
    }
    this.updateRoundCall(frame.roundCall);
    if (!snapshot) {
      this.releaseThrusters();
      this.previous = null;
      this.flushQueue(now);
      return;
    }
    const previous = this.previous;
    // A new round (the clock running back) starts the finish over.
    if (previous && snapshot.gameTime < previous.gameTime - 0.5) {
      this.finishStarted = false;
      this.flashCalled = false;
    }
    for (const id of PLAYER_IDS) {
      this.updateThruster(id, snapshot, previous, dt);
      if (previous) this.updateSwing(id, snapshot, previous);
    }
    if (previous) {
      this.updateHitCalls(snapshot, previous, now);
      this.updateFinish(snapshot);
    }
    this.previous = snapshot;
    this.flushQueue(now);
  }

  /**
   * The match's winner, after "Lost to the Well". ("Perfect" waits on a clean measure of a
   * flawless match: fuel isn't one, as super boosts spend it.)
   */
  announceMatchWinner(winnerCharacterId: CharacterId): void {
    const line = WIN_LINES[winnerCharacterId];
    if (line) this.say(line);
  }

  /** Queue a line after whatever is being said. */
  say(line: AnnouncerLine, earliest = 0): void {
    const lastQueued = this.queue.at(-1);
    const after = lastQueued ? lastQueued.at + LINE_SECONDS[lastQueued.line] + LINE_GAP_SECONDS : this.announcerBusyUntil;
    this.queue.push({ line, at: Math.max(earliest, after, this.previousTime) });
  }

  private flushQueue(now: number): void {
    while (this.queue.length > 0 && this.queue[0].at <= now) {
      const { line } = this.queue.shift()!;
      this.output.emit({ type: 'voice.announcer', sampleVariantId: line });
      this.announcerBusyUntil = now + LINE_SECONDS[line] + LINE_GAP_SECONDS;
    }
  }

  private updateRoundCall(call: RoundIntroCall | null): void {
    const key = call ? `${call.kind}:${call.text}` : '';
    if (key === this.roundCallKey) return;
    this.roundCallKey = key;
    if (!call) return;
    if (call.kind === 'round') {
      const line: AnnouncerLine | null = call.text === 'Round 1' ? 'round_1'
        : call.text === 'Round 2' ? 'round_2'
          : call.text === 'Final round' ? 'final_round' : null;
      this.queue.length = 0;
      if (line) this.say(line);
    } else if (call.kind === 'count') {
      this.output.emit({ type: 'round.countdown', playbackRate: COUNT_PITCH[call.text] ?? 1 });
    } else {
      this.output.emit({ type: 'round.engage' });
      this.say('engage');
    }
  }

  private updateThruster(id: PlayerId, snapshot: RenderSnapshot, previous: RenderSnapshot | null, dt: number): void {
    const player = snapshot.players[id];
    if ((player.wellFall ?? 0) > 0 || player.recovering > 0 || player.helpless > 0) {
      this.output.setLoop(`thruster:${id}`, null);
      return;
    }
    const before = previous?.players[id].pos;
    const moved = before ? Math.hypot(player.pos.x - before.x, player.pos.y - before.y) : 0;
    const speed = dt > 0 && moved < MAX_FRAME_MOVE ? moved / dt : 0;
    const boost = player.superBoost > 0 ? 1.5 : player.boostActive ? 1 : 0;
    const level = Math.min(1, THRUSTER_IDLE + Math.min(1, speed / THRUSTER_FULL_SPEED) * 0.6 + boost * THRUSTER_BOOST);
    this.output.setLoop(`thruster:${id}`, {
      sampleId: SOUND_LOOPS.thruster,
      bus: 'sfx',
      level,
      pan: Math.max(-1, Math.min(1, player.pos.x / 45)),
      playbackRate: 0.9 + 0.3 * level,
    });
  }

  private releaseThrusters(): void {
    for (const id of PLAYER_IDS) this.output.setLoop(`thruster:${id}`, null);
  }

  /** A launch or dunk starting: the lance or claw winds up. */
  private updateSwing(id: PlayerId, snapshot: RenderSnapshot, previous: RenderSnapshot): void {
    const action = snapshot.players[id].presentationAction;
    if ((action === 'launch' || action === 'dunk') && previous.players[id].presentationAction !== action) {
      this.output.emit({ type: 'combat.launch_swing', playerId: id, pan: Math.max(-1, Math.min(1, snapshot.players[id].pos.x / 30)) });
    }
  }

  private updateHitCalls(snapshot: RenderSnapshot, previous: RenderSnapshot, now: number): void {
    if (snapshot.winner || now - this.lastHitCallAt < HIT_CALL_SPACING_SECONDS || now < this.announcerBusyUntil) return;
    const frame = (s: RenderSnapshot, own: PlayerId): OutcomeFrame => ({
      own: s.players[own],
      opponent: s.players[own === 'P1' ? 'P2' : 'P1'],
      winner: s.winner,
    });
    for (const id of PLAYER_IDS) {
      for (const outcome of detectOutcomes(id, frame(previous, id), frame(snapshot, id))) {
        const line = HIT_CALLS[outcome];
        if (line) {
          this.lastHitCallAt = now;
          this.say(line);
          return;
        }
      }
    }
  }

  /** The loser's fall into the well, then the flash as it is lost (roundCeremony.ts). */
  private updateFinish(snapshot: RenderSnapshot): void {
    const falling = PLAYER_IDS.some((id) => snapshot.players[id].wellFall !== undefined);
    if (falling && !this.finishStarted) {
      this.finishStarted = true;
      this.queue.length = 0;
      this.output.emit({ type: 'well.fall', sampleVariantId: '1' });
      this.output.emit({ type: 'well.fall', sampleVariantId: '2' });
    }
    if (snapshot.wellPulseSeconds !== undefined && !this.flashCalled) {
      this.flashCalled = true;
      this.output.emit({ type: 'well.flash' });
      this.output.emit({ type: 'round.win' });
      this.say('lost_to_the_well');
    }
    if (!falling) {
      this.finishStarted = false;
      this.flashCalled = false;
    }
  }
}
