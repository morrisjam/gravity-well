# Gravity Well · Match voice direction

**Casting pass 2 · 13 December 2026 · Local match implementation**

Four people speak across the Well. The fifth fighter gives their words back. Keep the existing cockpit announcer separate. The [story and lines](LORE_AND_MATCH_DIALOGUE.md) are for match play only. The opening film stays silent.

[Listen to the cast](../art/review/match_voices/Cast.mp3) · [Opening exchanges](../art/review/match_voices/Openings.mp3) · [Victory lines](../art/review/match_voices/Wins.mp3) · [Take sheet](../art/review/match_voices/direction.csv)

## The performance

Each pilot is speaking to one other person through a private channel. They can hear a breath. Keep it close. Let the armour, music and cockpit AI supply the scale.

### Vigil

A young knight from Yorkshire. Give him a strong, ringing baritone. Let him plant the first word of a challenge and finish it in a single breath. He has trained himself to sound composed. His guard slips when he thinks he recognises someone.

- **Opening** — “I left you an opening.” Offer the gap deliberately, almost as a courtesy. Give the other fighter room to answer.
- **Win** — “You picked the wrong one.” One dry smile, then let it go.
- **Against the Hollow** — Ask “Tell me who you were” as if a name might change his orders. “Rest now” is the only funeral he can offer.

### The Abyssal

An older salvage captain from Glasgow with a weathered baritone and an easy laugh. Let the joke occur to him mid-sentence, then bring his pitch down hard as he collects on the threat. The threat comes from how certain he is that he has time.

- **Opening** — “I wonder how a bell sounds underwater.” He wants to hear the answer. Savour “underwater”.
- **Win** — “Muffled, as it turns out.” Pause just long enough to consider the evidence.
- **Against the Hollow** — Make “I keep” a claim of ownership. When the echo comes back, the thing he wanted now owns him.

### Carillon

A light, clear voice carrying over still water. She means the kindness. Keep the words fully voiced and the ends of the phrases soft. Leave the listener a moment after the last consonant.

- **Opening** — “Put your ear a little closer.” Make an invitation someone would actually accept.
- **Win** — “That one was for you.” She has just rung for a friend.
- **Against the Hollow** — “You were supposed to stay quiet.” The first crack in her composure. Bring it back under control for “Sleep now, and be still.”

### Void Seer

A low, dry American alto. She has already seen the result and is deciding how much of it to give away. Short vowels, exact consonants. Pick up Vigil's line quickly.

- **Opening** — “I counted three.” Correct the number as a simple fact. A taunt would give him too much credit.
- **Win** — “I only needed one.” Let the last word close the exchange.
- **Against the Hollow** — She discovers the limit of her sight mid-sentence. Allow the voice to soften on “inside you”.

### The Hollow

There is no pilot. The Hollow borrows the other speaker’s last words. Let a little air draw in, then give those words an uncomfortably close bass voice. Under it, keep the exact end of the pilot’s take, slowed and a fraction late. The bass should stay recognisable across all four encounters. Check “stay quiet” after Carillon and “inside you” after Seer on a small speaker.

On victory the Hollow steals the end of the opponent's unused victory take. When two Hollows meet, leave the channel empty. Let the Well fill the silence.

## Placing the voices in a match

1. Play the exchange once before round one. Follow the scripted order even when fighters swap sides. Start the second line after the first finishes, using the gap in the [pair list](../art/review/match_voices/pairs.json).
2. The reads span 2.92 to 5.70 seconds together. Give them a skippable face-off before the 2.85-second countdown. A skip should stop both voices and consume that input. Keep control timing and the announcer unchanged.
3. At match end let the cockpit AI finish announcing the result, then play the winner's line once. Use the other pilot’s defeated portrait as the reaction. Leave draws silent. On a rematch, skip the exchange by default.
4. Keep music low enough to hear the softer replies. Test the quietest read on a phone speaker. Keep captions independent of voice volume. The Hollow's caption keeps its leading ellipsis.
5. The game requests only the active pair’s takes on the voice bus. All 52 clips are copied unchanged from the review set into `apps/game-web/public/assets/audio/pilots/` using their short IDs. For example, `03a_vigil_open.mp3` becomes `03a.mp3`. Keep the text and timings in `apps/game-web/src/view/matchLines.ts` aligned with these takes. Simulation and replay state contain no dialogue.

## Returning to the cast

Select Gravity Well – Vigil · Oath and Gravity Well – The Abyssal · Salvage for new lines. The first versions of both are still private on ElevenLabs. Carillon and Void Seer keep their first recordings, with a light Irish lilt and a low American register respectively. The Hollow’s bass phrases were cut from a single Voice Design recording. Keep that source for future edits. See the [recording notes](../art/review/match_voices/PROVENANCE.md) for design prompts, take IDs, offsets and the mix. The regional accents describe the direction given to the performers.

## Arcade pickups · 13 December 2026

The [ending script](../apps/game-web/src/view/arcadeStories.ts) gives the caption, portrait and cue times. Bracketed captions describe sounds. Each spoken caption has one voice cue. The finale requests only that ending's recordings. Rehearse them on `/arcade-finale-preview.html` in the development build.

| Files under `assets/audio/pilots/` | Performance |
| --- | --- |
| `arc_v1` to `arc_v3` | Vigil recognises the old signal. Give the reply taps a clear space before accepting the watch. |
| `arc_c1` to `arc_c3` | Carillon means her refusal. Let the bell decay before the quiet intake of breath on “Oh.” |
| `arc_a1` to `arc_a3` | The Abyssal is still amused when the glove takes hold. Let the laugh come before the question. |
| `arc_s1` to `arc_s4` | Void Seer loses her place for the first time. The smile on “left” is the pleasure of choosing. |
| `arc_h1`, `arc_h2`, `04c`, `04d` | Vigil gives the Hollow its last words. Leave the final exchange exactly as it sounds in the match. |

ElevenLabs returned 17 timed takes from the four approved voices using `eleven_v4` in English. They cost 258 included credits. The edit uses 14 takes and one new echo. No new voice slot was used. Files are mono 44.1 kHz, 160 kbps MP3. The pilots use the match loudness targets. The opening Abyssal line runs at 1.11× tempo so it clears the next beat.

For the new echo, cut “keep you company” from the same Vigil take as `arc_h1`, starting at 1.32 s in the raw recording. Under the first word blend “keep” from the approved Undertow preview, 5.66–6.17 s, at 1.38× tempo. Play Vigil's fragment at 63% speed, with a second layer at 72% speed delayed 114 ms and stretched to 0.87× tempo. Match the short reverse swell and 560 ms tail from the earlier echoes. Check that “company” stays intelligible on a small speaker.
