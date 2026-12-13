import {
  findFirstChecksumMismatch,
  runReplay,
  validateReplayPayload,
  type ReplayReviewFocus,
} from '../sim/replay';
import type { ReplayReviewData } from '../sim/replayReview';

export interface PreparedReplayReview {
  data: ReplayReviewData;
  sourceLabel: string;
  initialFrame: number;
}

export async function prepareReplayReviewFromPayload(
  payloadRaw: unknown,
  sourceLabel: string,
  requireChecksums = false,
  reviewFocusOverride?: ReplayReviewFocus,
): Promise<PreparedReplayReview | null> {
  const validation = validateReplayPayload(payloadRaw);
  if (validation.ok === false) {
    console.error('[replay-review] invalid replay payload', sourceLabel, validation.error);
    return null;
  }

  if (requireChecksums && !validation.payload.expectedChecksums) {
    console.error('[replay-review] local replay is missing deterministic checksums', sourceLabel);
    return null;
  }

  if (validation.payload.expectedChecksums) {
    const mismatch = findFirstChecksumMismatch(
      runReplay(validation.payload).checksums,
      validation.payload.expectedChecksums,
    );
    if (mismatch) {
      console.error('[replay-review] deterministic checksum mismatch', sourceLabel, mismatch);
      return null;
    }
  }

  const focus = reviewFocusOverride ?? validation.payload.header.reviewFocus;
  const focusedSourceLabel = focus ? `${sourceLabel} | ${focus.label}` : sourceLabel;
  const reviewPayload = reviewFocusOverride
    ? {
        ...validation.payload,
        header: {
          ...validation.payload.header,
          reviewFocus: reviewFocusOverride,
        },
      }
    : validation.payload;
  const { buildReplayReviewData } = await import('../sim/replayReview');
  return {
    data: buildReplayReviewData(reviewPayload),
    sourceLabel: focusedSourceLabel,
    initialFrame: focus?.focusFrame ?? 0,
  };
}
