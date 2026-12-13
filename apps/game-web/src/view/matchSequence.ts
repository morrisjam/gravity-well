import type { PlayerId } from '../sim/types';
import { MATCH_LINES, type MatchLines, type PilotTake } from './matchLines';

export interface Cast {
  P1: string;
  P2: string;
  first: PlayerId;
  lines: MatchLines;
}

export function castMatch(P1: string, P2: string): Cast | null {
  const lines = MATCH_LINES.find(pair =>
    (pair.first === P1 && pair.second === P2) || (pair.first === P2 && pair.second === P1));
  return lines ? { P1, P2, first: lines.first === P1 ? 'P1' : 'P2', lines } : null;
}

export function sampleId(take: PilotTake): string {
  return 'pilot_' + take.id;
}

export function matchSamples(cast: Cast, rematch: boolean): string[] {
  const { opening, wins } = cast.lines;
  return [...new Set([...(rematch ? [] : opening ?? []), ...wins ?? []].map(sampleId))];
}

export interface Speech {
  speaker: PlayerId;
  take: PilotTake;
  offset: number;
}

export interface SpeakerShot {
  seat: PlayerId;
  progress: number;
}

export const OPEN_AT = 0.44;
export const FADE_OUT = 0.32;

export function replyAt(cast: Cast): number {
  return OPEN_AT + (cast.lines.opening?.[0].seconds ?? 0) + cast.lines.gap;
}

/** One presentation clock for the poses, speech and captions. No simulation time advances. */
export class MatchSequence {
  elapsed = 0;
  private victoryAt: number | null = null;
  private readonly victoryLine: PilotTake | null;
  private end: number;

  constructor(readonly cast: Cast, readonly winner: PlayerId | null = null) {
    const { lines, first } = cast;
    this.victoryLine = winner && lines.wins ? lines.wins[winner === first ? 0 : 1] : null;
    // Two Hollows still recognise each other in silence.
    this.end = winner ? Infinity : lines.opening ? replyAt(cast) + lines.opening[1].seconds + 0.46 : 2.8;
  }

  advance(seconds: number, announcerIdle: boolean): void {
    this.elapsed += seconds;
    // The AI can add "Perfect" after naming the winner. Wait for the actual queue.
    if (this.winner && this.victoryAt === null && announcerIdle) {
      this.victoryAt = this.elapsed + 0.12;
      this.end = Math.max(2.8, this.victoryAt + (this.victoryLine?.seconds ?? 0) + 0.65);
    }
  }

  /** Keep the first syllable even if compiling the opening shot costs a frame. */
  advanceFrame(dt: number, announcerIdle: boolean): void {
    const step = this.speech ? dt : Math.min(dt, 0.08);
    const next = this.winner ? this.victoryAt
      : this.elapsed < OPEN_AT ? OPEN_AT : replyAt(this.cast);
    this.advance(next != null && this.elapsed < next ? Math.min(step, next - this.elapsed) : step, announcerIdle);
  }

  get victoryBeat(): number {
    return this.victoryAt === null ? -1 : this.elapsed - this.victoryAt;
  }

  /** Cut on the pause between takes. The lens stays on the last speaker
   * through the fade, including the silence after their last syllable. */
  get speakerShot(): SpeakerShot | null {
    const { first, lines } = this.cast;
    if (this.winner) {
      if (!this.victoryLine || this.victoryAt === null || this.victoryBeat < -0.1) return null;
      return { seat: this.winner, progress: (this.victoryBeat + 0.1) / (this.end - this.victoryAt + 0.1) };
    }
    if (!lines.opening) return null;
    const cut = replyAt(this.cast) - lines.gap / 2;
    if (this.elapsed < cut) return { seat: first, progress: this.elapsed / cut };
    return { seat: first === 'P1' ? 'P2' : 'P1', progress: (this.elapsed - cut) / (this.end - cut) };
  }

  get done(): boolean { return this.elapsed >= this.end; }
  get remaining(): number { return this.end - this.elapsed; }

  get speech(): Speech | null {
    const { first, lines } = this.cast;
    const speaking = (speaker: PlayerId, take: PilotTake, start: number): Speech | null => {
      const offset = this.elapsed - start;
      return offset >= 0 && offset < take.seconds ? { speaker, take, offset } : null;
    };
    if (this.winner) {
      return this.victoryLine && this.victoryAt !== null
        ? speaking(this.winner, this.victoryLine, this.victoryAt) : null;
    }
    if (!lines.opening) return null;
    return speaking(first, lines.opening[0], OPEN_AT)
      ?? speaking(first === 'P1' ? 'P2' : 'P1', lines.opening[1], replyAt(this.cast));
  }
}
