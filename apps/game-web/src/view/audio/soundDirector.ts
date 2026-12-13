import type { CharacterId } from '../../sim/characters';
import type { PlayerId, RenderSnapshot } from '../../sim/types';
import { detectOutcomes, type FighterOutcome, type OutcomeFrame } from '../fighter3d/outcomes';
import type { RoundIntroCall } from '../roundCeremony';
import type { AnnouncerLine, MusicTrackId } from './soundLibrary';
import { SOUND_LOOPS } from './soundLibrary';
import { getSoundProfile, SOUND_PROFILE_LAYER_GAIN, type SoundProfile } from './soundProfile';
import type { AudioEvent, AudioLoopRequest } from './types';

// Sound that follows what is on screen: the vortex bed and its lightning, each fighter's
// thruster hum, attack wind-ups, the hits as they land (from the same outcome detection as
// the HUD's callouts, so a launch or dunk sounds when it connects, not when it starts), the
// round's countdown and finish, the Abyssal Reel catching, and the announcer
// (soundLibrary.ts). main.ts feeds it the
// shown snapshot each frame; boosts, specials and projectiles come from the effects events.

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
  /** The music track to play (soundLibrary.ts roundMusicTrack), or null for none. */
  music?: MusicTrackId | null;
  /** Where a newly started track begins, in seconds (soundLibrary.ts roundMusicStart). */
  musicStartAt?: number;
}

/** Announcer lines' lengths in seconds, to queue one after another. */
const LINE_SECONDS: Readonly<Record<AnnouncerLine, number>> = {
  round_1: 1.1, round_2: 1.1, final_round: 1.25, engage: 1,
  launch: 1.02, dunk: 0.97, parry: 0.76, break: 0.81, clash: 0.91,
  perfect: 1.02, vanguard_wins: 1.37, hollow_wins: 1.65, abyssal_wins: 1.76, void_seer_wins: 1.99, bell_wins: 1.52, lost_to_the_well: 1.49,
};
const LINE_GAP_SECONDS = 0.12;
/** Hit calls no closer than this, so a flurry doesn't chatter. */
const HIT_CALL_SPACING_SECONDS = 1.6;
const HIT_CALLS: Partial<Record<FighterOutcome, AnnouncerLine>> = {
  launch_hit: 'launch', dunk_hit: 'dunk', parried: 'parry', launch_break: 'break', clash: 'clash',
};
/** The hit sound for each outcome, from the side that caused it (clash from either). */
const HIT_SOUNDS: Partial<Record<FighterOutcome, AudioEvent['type']>> = {
  launch_hit: 'combat.launch', dunk_hit: 'combat.dunk', parried: 'combat.parry', launch_break: 'combat.break', clash: 'combat.clash',
};
/** The announcer's "<fighter> wins"; a fighter without one gets none. */
const WIN_LINES: Partial<Record<CharacterId, AnnouncerLine>> = {
  vanguard: 'vanguard_wins', duelist: 'hollow_wins', abyssal: 'abyssal_wins', void_seer: 'void_seer_wins', bell: 'bell_wins',
};
/**
 * Each fighter's character layers, under the shared sound in the flavoured profiles
 * (soundProfile.ts): on its wind-ups, its landed hits and its boosts. The Abyssal has none
 * of its own yet and plays the shared sound alone.
 */
export const CHARACTER_LAYERS: Partial<Record<CharacterId, { swing: AudioEvent['type']; hit: AudioEvent['type']; boost: AudioEvent['type'] }>> = {
  vanguard: { swing: 'layer.vanguard_servo', hit: 'layer.vanguard_metal', boost: 'layer.vanguard_servo' },
  duelist: { swing: 'layer.hollow_bone', hit: 'layer.hollow_ember', boost: 'layer.hollow_ember' },
};
/** The countdown tick climbs a step for each count. */
const COUNT_PITCH: Readonly<Record<string, number>> = { 3: 1, 2: 1.12, 1: 1.26 };
const LIGHTNING_GAP_SECONDS: readonly [number, number] = [5, 11];
/** Music fades in, out and across tracks over this long. */
const MUSIC_FADE_SECONDS = 1.5;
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
  /** Times each fighter has been dunked this match, for "Perfect". */
  private readonly dunked: Record<PlayerId, number> = { P1: 0, P2: 0 };

  constructor(
    private readonly output: SoundDirectorOutput,
    private readonly random: () => number = Math.random,
    private readonly profile: () => SoundProfile = getSoundProfile,
  ) {}

  /** A character layer for `kind`, at the current profile's level, if it has one. */
  private layer(characterId: CharacterId, kind: 'swing' | 'hit' | 'boost', pan: number): void {
    const gain = SOUND_PROFILE_LAYER_GAIN[this.profile()];
    const type = CHARACTER_LAYERS[characterId]?.[kind];
    if (gain > 0 && type) this.output.emit({ type, gain, pan });
  }

  update(frame: SoundDirectorFrame): void {
    const { now, snapshot, paused } = frame;
    const dt = Math.max(0, now - this.previousTime);
    this.previousTime = now;
    // The vortex bed runs under everything, a little lower in the menus.
    this.output.setLoop('ambience', { sampleId: SOUND_LOOPS.ambience, bus: 'sfx', level: snapshot ? 1 : 0.8 });
    // A new track crossfades in from its top; the same track carries on.
    this.output.setLoop('music', frame.music
      ? { sampleId: frame.music, bus: 'music', level: 1, fromStart: true, startAtSeconds: frame.musicStartAt ?? 0, fadeSeconds: MUSIC_FADE_SECONDS }
      : null);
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
      if (previous) {
        this.updateSwing(id, snapshot, previous);
        this.updateReelCatch(id, snapshot, previous);
        this.updateVoidStep(id, snapshot, previous);
        this.updateToll(id, snapshot, previous);
      }
    }
    if (previous) {
      this.updateHits(snapshot, previous, now);
      this.updateFinish(snapshot);
    }
    this.previous = snapshot;
    this.flushQueue(now);
  }

  cancelAnnouncements(): void {
    this.queue.length = 0;
    this.announcerBusyUntil = 0;
  }

  announcerIdle(now: number): boolean {
    return this.queue.length === 0 && now >= this.announcerBusyUntil;
  }

  /** A new match: the dunk count for "Perfect" starts again. */
  startMatch(): void {
    this.queue.length = 0;
    this.finishStarted = this.flashCalled = false;
    this.previous = null;
    this.dunked.P1 = 0;
    this.dunked.P2 = 0;
  }

  /** The match's winner, after "Lost to the Well", and "Perfect" if they were never dunked. */
  announceMatchWinner(winnerId: PlayerId, winnerCharacterId: CharacterId): void {
    const line = WIN_LINES[winnerCharacterId];
    if (line) this.say(line);
    if (this.dunked[winnerId] === 0) this.say('perfect');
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
      const pan = Math.max(-1, Math.min(1, snapshot.players[id].pos.x / 30));
      this.output.emit({ type: 'combat.launch_swing', playerId: id, pan });
      this.layer(snapshot.players[id].characterId, 'swing', pan);
    }
  }

  /**
   * The Abyssal Reel catching, sounded once at the fighter caught, in every profile: the
   * catch has no effects event of its own to sound it.
   */
  private updateReelCatch(id: PlayerId, snapshot: RenderSnapshot, previous: RenderSnapshot): void {
    if (snapshot.players[id].reel?.caught !== true || previous.players[id].reel?.caught === true) return;
    const target = snapshot.players[id === 'P1' ? 'P2' : 'P1'];
    this.output.emit({ type: 'combat.reel_catch', playerId: id, pan: Math.max(-1, Math.min(1, target.pos.x / 30)) });
  }

  /** The Bell's Toll, in every profile: the clapper strikes as the launch turns active. */
  private updateToll(id: PlayerId, snapshot: RenderSnapshot, previous: RenderSnapshot): void {
    const player = snapshot.players[id];
    const before = previous.players[id];
    if (player.characterId !== 'bell' || player.presentationAction !== 'launch' || player.presentationPhase !== 'active') return;
    if (before.presentationAction === 'launch' && before.presentationPhase === 'active') return;
    this.output.emit({ type: 'combat.toll', playerId: id, pan: Math.max(-1, Math.min(1, player.pos.x / 30)) });
  }

  /**
   * The Void Seer's Void Step, in every profile, on the sim's frames: the suck starts with the
   * tell (10 frames, so it snaps shut as the Seer vanishes), and the arrival plays as the void
   * ends, 8 frames later, where it reappears behind the target.
   */
  private updateVoidStep(id: PlayerId, snapshot: RenderSnapshot, previous: RenderSnapshot): void {
    const phase = snapshot.players[id].voidStep?.phase;
    const was = previous.players[id].voidStep?.phase;
    const pan = Math.max(-1, Math.min(1, snapshot.players[id].pos.x / 30));
    if (phase === 'tell' && was !== 'tell') {
      this.output.emit({ type: 'combat.void_step', playerId: id, pan, sampleVariantId: 'vanish' });
    } else if (was === 'void' && phase !== 'void') {
      this.output.emit({ type: 'combat.void_step', playerId: id, pan, sampleVariantId: 'arrive' });
    }
  }

  /**
   * Hits as they land, each sounded once at the struck fighter, and called by the announcer
   * (spaced out so a flurry doesn't chatter). Dunks are counted toward "Perfect".
   */
  private updateHits(snapshot: RenderSnapshot, previous: RenderSnapshot, now: number): void {
    // The round's finish sounds its own slam (updateFinish); its shown state isn't a hit.
    if (snapshot.winner) return;
    // The original profile leaves the hits to the effects events (main.ts), as first shipped.
    const sounded = this.profile() !== 'original';
    const frame = (s: RenderSnapshot, own: PlayerId): OutcomeFrame => ({
      own: s.players[own],
      opponent: s.players[own === 'P1' ? 'P2' : 'P1'],
      winner: s.winner,
    });
    const heard = new Set<FighterOutcome>();
    let call: AnnouncerLine | null = null;
    for (const id of PLAYER_IDS) {
      const target = snapshot.players[id === 'P1' ? 'P2' : 'P1'];
      for (const outcome of detectOutcomes(id, frame(previous, id), frame(snapshot, id))) {
        if (outcome === 'dunked') this.dunked[id] += 1;
        const sound = HIT_SOUNDS[outcome];
        if (!sound || heard.has(outcome)) continue;
        heard.add(outcome);
        const at = outcome === 'clash' || outcome === 'launch_break' ? snapshot.players[id].pos : target.pos;
        const pan = Math.max(-1, Math.min(1, at.x / 30));
        if (sounded) {
          this.output.emit({ type: sound, playerId: id, pan });
          if (outcome !== 'launch_break' && outcome !== 'parried') this.layer(snapshot.players[id].characterId, 'hit', pan);
        }
        call ??= HIT_CALLS[outcome] ?? null;
      }
    }
    if (call && !snapshot.winner && now - this.lastHitCallAt >= HIT_CALL_SPACING_SECONDS && now >= this.announcerBusyUntil) {
      this.lastHitCallAt = now;
      this.say(call);
    }
  }

  /** The loser's fall into the well, then the flash as it is lost (roundCeremony.ts). */
  private updateFinish(snapshot: RenderSnapshot): void {
    const falling = PLAYER_IDS.some((id) => snapshot.players[id].wellFall !== undefined);
    if (falling && !this.finishStarted) {
      this.finishStarted = true;
      this.queue.length = 0;
      // The winning dunk ends the round outright (no recovery starts), so the outcome
      // detection doesn't see it land: sound the slam here. (The original profile sounded
      // it from the effects event as the dunk started.)
      if (this.profile() !== 'original') this.output.emit({ type: 'combat.dunk' });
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
