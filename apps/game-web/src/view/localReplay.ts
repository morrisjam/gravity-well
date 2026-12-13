import type { LocalRoundReplayRecorder } from '../sim/localRoundReplayRecorder';
import { REPLAY_PAYLOAD_VERSION, type ReplayPayload } from '../sim/replay';
import type { ReplayReviewData } from '../sim/replayReview';
import type { PlayerId } from '../sim/types';
import { PILOT_NAMES } from './matchLines';
import { prepareReplayReviewFromPayload } from './prepareReplayReview';
import type { GameMode, ReplayArchiveViewState } from './startMenu';

export async function reviewSample(
  show: (data: ReplayReviewData, label: string) => void,
): Promise<ReplayArchiveViewState> {
  const label = 'Vigil vs The Hollow';
  const response = await fetch('./replays/vigil-hollow-2026.12.replay.json', { signal: AbortSignal.timeout(10_000) });
  if (!response.ok) throw new Error('Sample match unavailable');
  const prepared = await prepareReplayReviewFromPayload(await response.json(), label, true);
  if (!prepared) throw new Error('Sample match could not be verified');
  show(prepared.data, label);
  return { headline: label, detail: 'Sample match' };
}

export async function openLocalReplayFile(
  file: File,
  beginReplayReviewFromPayload: (payload: unknown, label: string, requireChecksums: boolean) => Promise<boolean>,
): Promise<ReplayArchiveViewState> {
  const maximumBytes = 16 * 1024 * 1024;
  if (file.size > maximumBytes) {
    throw new Error(`Replay file is ${(file.size / 1024 / 1024).toFixed(1)} MB; the local review limit is 16 MB.`);
  }
  let payloadRaw: unknown;
  try {
    payloadRaw = JSON.parse(await file.text()) as unknown;
  } catch {
    throw new Error(`${file.name} is not valid JSON.`);
  }
  const opened = await beginReplayReviewFromPayload(payloadRaw, `local:${file.name}`, true);
  if (!opened) {
    throw new Error(`${file.name} is invalid or does not reproduce its recorded frame checksums.`);
  }
  return {
    headline: `Opened ${file.name}`,
    detail: 'The replay was validated locally and opened at its flagged gameplay-flow sequence.',
    tone: 'success',
    hint: 'Use frame step, speed controls, contact windows, and Gameplay Flow Review to inspect the loop.',
  };
}

// Keep this outside the settings/history localStorage quota. A single atomic put
// updates one player only. An aborted transaction leaves their old round intact.
const storeName = 'rounds';
const maxFrames = 3 * 60 * 60;
const modeNames = {
  endless: 'Endless',
  best_of_3: 'Best of 3',
  arcade: 'Arcade Ladder',
};

interface SavedRound {
  savedAt: number;
  mode: keyof typeof modeNames;
  winner: PlayerId;
  payload: ReplayPayload;
}

async function accessRound(owner: string, save?: SavedRound): Promise<SavedRound | undefined> {
  const db = await new Promise<IDBDatabase>((resolve, reject) => {
    const request = indexedDB.open('gravity-well.local-replay', 1);
    request.onupgradeneeded = () => request.result.createObjectStore(storeName);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
  try {
    return await new Promise<SavedRound | undefined>((resolve, reject) => {
      const transaction = db.transaction(storeName, save ? 'readwrite' : 'readonly');
      const store = transaction.objectStore(storeName);
      const read = save ? undefined : store.get(owner);
      if (save) store.put(save, owner);
      transaction.oncomplete = () => resolve(read?.result);
      transaction.onabort = () => reject(transaction.error);
    });
  } finally {
    db.close();
  }
}

const saveHint = 'AI Sparring and Arcade Ladder autosave one round on this device. Limit 3 minutes.';

export class LocalRoundArchive {
  private pending = Promise.resolve();
  private readonly warnings = new Map<string, string>();

  constructor(private readonly access = accessRound) {}

  save(owner: string, recorder: LocalRoundReplayRecorder, mode: GameMode, winner: PlayerId): Promise<void> {
    if (mode !== 'endless' && mode !== 'best_of_3' && mode !== 'arcade') return Promise.resolve();
    const savedAt = Date.now();
    this.pending = this.pending.then(async () => {
      if (recorder.frameCount > maxFrames) {
        this.warnings.set(owner, 'The latest round exceeded the three-minute save limit.');
        return;
      }
      const payload = recorder.buildPayload();
      if (!payload) return;
      await this.access(owner, { savedAt, mode, winner, payload });
      this.warnings.delete(owner);
    }).catch(() => {
      this.warnings.set(owner, 'Could not save the latest round. Check device storage and site permissions.');
    });
    return this.pending;
  }

  async review(
    owner: string,
    open: boolean,
    show: (data: ReplayReviewData, label: string) => void,
  ): Promise<ReplayArchiveViewState> {
    await this.pending;
    let saved: SavedRound | undefined;
    try {
      saved = await this.access(owner);
    } catch {
      return {
        headline: 'Device storage unavailable',
        detail: 'Allow site storage and try again, or open a replay JSON file.',
        tone: 'warning',
      };
    }
    const warning = this.warnings.get(owner);
    if (saved === undefined) {
      return {
        headline: 'No local round saved',
        detail: warning ?? 'Finish a round to review it here.',
        hint: saveHint,
        tone: warning ? 'warning' : 'neutral',
      };
    }

    let status: ReplayArchiveViewState;
    let review: ReplayReviewData | undefined;
    let label: string;
    try {
      const { payload, winner, mode, savedAt } = saved;
      const { P1, P2 } = payload.header.loadout;
      const round = payload.rounds?.[0];
      const frames = payload.inputTimeline.length;
      const modeName = modeNames[mode];
      if (typeof modeName !== 'string' || typeof PILOT_NAMES[P1] !== 'string'
        || typeof PILOT_NAMES[P2] !== 'string' || !Number.isFinite(savedAt)
        || payload.header.payloadVersion !== REPLAY_PAYLOAD_VERSION
        || (winner !== 'P1' && winner !== 'P2') || payload.header.onlineMatch
        || !Array.isArray(payload.inputTimeline) || !frames || frames > maxFrames
        || payload.expectedChecksums?.length !== frames || payload.rounds?.length !== 1
        || !Number.isInteger(round?.round) || round.round < 1 || round.startFrame !== 0 || round.endFrame !== frames - 1) {
        throw new Error('Invalid local round');
      }
      const matchup = `${PILOT_NAMES[P1]} vs ${PILOT_NAMES[P2]}`;
      const result = `${PILOT_NAMES[payload.header.loadout[winner]]} (${winner}) wins · Round ${round.round} · ${modeName}`;
      label = `${matchup} | ${result}`;
      if (open) {
        const prepared = await prepareReplayReviewFromPayload(payload, label, true);
        if (prepared?.data.frames[frames - 1]?.snapshot.winner !== winner) {
          throw new Error('Unverified result');
        }
        review = prepared.data;
      }
      status = {
        headline: matchup,
        detail: `${result}\nSaved on this device · ${new Date(savedAt).toLocaleString()}`,
        hint: warning ?? saveHint,
        tone: warning ? 'warning' : 'neutral',
      };
    } catch {
      return {
        headline: 'Saved round incompatible',
        detail: 'This build cannot verify the recording or its result. The save is unchanged.',
        hint: saveHint,
        tone: 'danger',
      };
    }
    if (review) show(review, label);
    return status;
  }
}

export const localRounds = new LocalRoundArchive();
