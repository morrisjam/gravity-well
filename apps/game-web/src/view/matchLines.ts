// Selected takes from art/review/match_voices. Each pair is in script order.
// A mirror gives the first line to P1. The last take serves either winner.
export interface PilotTake {
  id: string;
  text: string;
  seconds: number;
}

export interface MatchLines {
  first: string;
  second: string;
  gap: number;
  opening: readonly [PilotTake, PilotTake] | null;
  wins: readonly [PilotTake, PilotTake] | null;
}

export const PILOT_NAMES: Readonly<Record<string, string>> = {
  vanguard: 'Vigil', abyssal: 'The Abyssal', bell: 'Carillon', void_seer: 'Void Seer', duelist: 'The Hollow',
};

function take(id: string, seconds: number, text: string): PilotTake {
  return { id, seconds, text };
}

export const MATCH_LINES: readonly MatchLines[] = [
  {
    first: 'vanguard', second: 'abyssal', gap: 0.16,
    opening: [take('01a', 1.563, "Nothing gets past me."), take('01b', 2.156, "Everything comes to me in the end.")],
    wins: [take('01c', 1.632, "Your lake can have you."), take('01d', 1.972, "You weighed less than I thought.")],
  },
  {
    first: 'vanguard', second: 'bell', gap: 0.16,
    opening: [take('02a', 2.086, "Hold the bell a while longer."), take('02b', 2.0, "I would rather not ring for you.")],
    wins: [take('02c', 1.746, "Let it stay quiet today."), take('02d', 1.539, "That one was for you.")],
  },
  {
    first: 'vanguard', second: 'void_seer', gap: 0.095,
    opening: [take('03a', 1.269, "I left you an opening."), take('03b', 1.553, "I counted three.")],
    wins: [take('03c', 1.636, "You picked the wrong one."), take('03d', 1.734, "I only needed one.")],
  },
  {
    first: 'vanguard', second: 'duelist', gap: 0.18,
    opening: [take('04a', 1.493, "Tell me who you were."), take('04b', 2.047, "…who you were.")],
    wins: [take('04c', 2.536, "Whoever you were, rest now."), take('04d', 2.264, "…rest now.")],
  },
  {
    first: 'abyssal', second: 'bell', gap: 0.16,
    opening: [take('05a', 2.952, "I wonder how a bell sounds underwater."), take('05b', 2.043, "Put your ear a little closer.")],
    wins: [take('05c', 2.465, "Muffled, as it turns out."), take('05d', 1.84, "Now you know how it sounds.")],
  },
  {
    first: 'abyssal', second: 'void_seer', gap: 0.095,
    opening: [take('06a', 2.182, "You can't step out of my grip."), take('06b', 2.966, "Eight arms, and all too slow.")],
    wins: [take('06c', 2.463, "You saw everything but the hook."), take('06d', 1.373, "Count your arms again.")],
  },
  {
    first: 'abyssal', second: 'duelist', gap: 0.18,
    opening: [take('07a', 2.809, "Whatever the Well drops, I keep."), take('07b', 2.033, "…I keep.")],
    wins: [take('07c', 2.395, "Back down you go, and stay."), take('07d', 1.965, "…and stay.")],
  },
  {
    first: 'bell', second: 'void_seer', gap: 0.16,
    opening: [take('08a', 3.267, "You see so much and hear so little."), take('08b', 2.276, "Your eye is slow to open.")],
    wins: [take('08c', 1.617, "Did you hear it that time?"), take('08d', 1.76, "You can close the eye now.")],
  },
  {
    first: 'bell', second: 'duelist', gap: 0.18,
    opening: [take('09a', 2.049, "You were supposed to stay quiet."), take('09b', 2.278, "…stay quiet.")],
    wins: [take('09c', 2.324, "Sleep now, and be still."), take('09d', 1.98, "…be still.")],
  },
  {
    first: 'void_seer', second: 'duelist', gap: 0.18,
    opening: [take('10a', 1.845, "I can't see inside you."), take('10b', 2.179, "…inside you.")],
    wins: [take('10c', 1.342, "I can see you now."), take('10d', 2.509, "…see you now.")],
  },
  {
    first: 'vanguard', second: 'vanguard', gap: 0.095,
    opening: [take('11a', 1.677, "That's my oath you're wearing."), take('11b', 1.62, "Then you know I'll keep it.")],
    wins: [take('11c', 1.874, "One of us had to stand down."), take('11c', 1.874, "One of us had to stand down.")],
  },
  {
    first: 'abyssal', second: 'abyssal', gap: 0.16,
    opening: [take('12a', 2.57, "There's only room for one appetite."), take('12b', 2.24, "Then I'll have yours as well.")],
    wins: [take('12c', 2.073, "I do hate to share."), take('12c', 2.073, "I do hate to share.")],
  },
  {
    first: 'bell', second: 'bell', gap: 0.16,
    opening: [take('13a', 2.33, "We're out of tune, you and I."), take('13b', 2.114, "One of us is ringing flat.")],
    wins: [take('13c', 2.384, "There, one clear note."), take('13c', 2.384, "There, one clear note.")],
  },
  {
    first: 'void_seer', second: 'void_seer', gap: 0.095,
    opening: [take('14a', 1.987, "I've seen every move you have."), take('14b', 2.674, "So have I, and one more.")],
    wins: [take('14c', 1.733, "I looked a moment longer."), take('14c', 1.733, "I looked a moment longer.")],
  },
  {
    first: 'duelist', second: 'duelist', gap: 0.0,
    opening: null,
    wins: null,
  },
];
