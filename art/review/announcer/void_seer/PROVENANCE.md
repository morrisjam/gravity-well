# "The Void Seer wins.": announcer line, provenance

Generated 2026-12-10 for the Void Seer, the fourth fighter. It is not wired into the game and not committed.
**Nobody has listened to it.**

## Matching the shipped announcer

- **The voice the game uses:** the game already has announcer lines (`apps/game-web/public/assets/audio/announcer/`),
  which were James's pick, "cockpit robot":
  - the designed voice **Gravity Well – Cockpit AI** `QglAlUJH10mp2YBnmED6`;
  - on `eleven_v4`, default settings;
  - each take blended 60% dry and 40% with its ElevenLabs Audio Effects `robot` pass.
- **The style:** the win lines are prompted `[calm] Vanguard wins.`, `[calm] The Hollow wins.` and `[calm] The Abyssal wins.`
  (`art/review/announcer/ai/PROVENANCE.md`).
- **This line:** made exactly the same way: the same voice, model, settings, tag and article, and the same blend,
  trim and encode as the Abyssal addendum.
- **The name:** "Void Seer" is the fighter's current `displayName` (`sim/characters.ts`; a test pins it). The pilot
  has no name yet. The fighter's display name is still James's call, so **if it changes, this line needs
  re-recording.** That costs about 52 credits for 2 takes.

## Files

- `void_seer_wins_take1.mp3` and `void_seer_wins_take2.mp3`: the finished lines. Mono, 44.1 kHz, 192 kbps, as the
  shipped lines.
- `reel.mp3` / `reel.mp4` (25 s, the mp4 shows the pilot's "triumphant" portrait). It plays the shipped "The Abyssal wins."
  and "The Hollow wins.", then take 1 and take 2 alone, then each after the shipped "Lost to the Well", the order the
  game uses at match end.
- `_source/`: the untouched downloads, both dry takes and both robot passes.

## Generation record

| | |
|---|---|
| Tool | The hosted ElevenLabs MCP, `creative_generate_speech`, on the existing cockpit flow `XFnqU1rJneyBV8yRpsXd` |
| Voice / model | Gravity Well – Cockpit AI `QglAlUJH10mp2YBnmED6` / `eleven_v4`, default settings |
| Prompt | `[calm] The Void Seer wins.` (26 characters), 2 takes |
| Speech node | `DbXxtbNF8RtAVn87KShC` |
| Take 1 | generation `VdfjQ563zdmM50Bnvlxw` (history `uvf19eKCI7peyaj8H7lJ`), 2.40 s raw |
| Take 2 | generation `jpLjiI9oYguNiAMrKbZY` (history `dHRdt1XLQM5NOqf1oQe1`), 2.16 s raw |
| Robot pass | `eleven_audio_effects`, `filter_preset_id: robot`, distance 0, one run each. Take 1 through static node `mIhbRZN3bfxrrSvAMP6n` → effects node `qezQ1hNxjrnmhuhJr0e7` (generation `ZQrBfWuhRD9VejgvoH12`). Take 2 from its speech node → effects node `jNjpTdT1sJbVzO0xQe4n` (generation `zbpRTeoCpbwcTFuc3ldb`). |
| Credits | **52** (26 per take). The robot passes cost 0, confirmed with `estimate_only` first. |

## Processing

This is the Abyssal addendum's recipe (script `/home/james/gwrev-render/void_seer_audio/tools/announcer.py`):

1. Align the robot pass to the dry take by cross-correlation: take 1 −14 samples, take 2 +68.
2. Gain-match the two by speech level, then mix 60% dry and 40% robot, matched back to the dry speech level.
3. Trim to 0.09 s before the −50 dBFS speech start and 0.12 s after its end, with a 30 ms fade.
4. Pad the end with 2,048 samples of silence.

| | Length | Peak | Speech RMS (active part) |
|---|---|---|---|
| take 1 | 2.14 s | −5.4 dBFS | −19.7 dB |
| take 2 | 1.98 s | −3.0 dBFS | −19.9 dB |
| shipped `abyssal_wins` | 1.81 s | −5.0 | −20.0 |
| shipped `hollow_wins` | 1.65 s | −4.0 | −19.2 |
| shipped `vanguard_wins` | 1.62 s | −6.5 | −18.6 |

Both takes sit at the shipped lines' speech level, so a trim close to the Abyssal's (1.603) should fit.

- **Pacing:** take 1 draws out "wins" (0.96 s of its word timing, against 0.80 s in take 2), which makes it the
  longest line of the set.
- **Not checked:** Scribe was not run. It costs about 18 times its estimate, and it hears this voice's "wins" as
  "winds" on the shipped lines too.

## In game (2026-12-10, James's pick: take 2)

- **File:** `apps/game-web/public/assets/audio/announcer/void_seer_wins.mp3`, a byte copy of
  `void_seer_wins_take2.mp3`.
- **Trim:** 1.622. That puts its active part (−20.2 dBFS) at −16, like the Abyssal line (−20.08 × 1.603).
- **Queue length:** `LINE_SECONDS` 1.98 (the file length less its 2,048-sample pad, as for the other lines).
- **Use:** `WIN_LINES.void_seer`, said after "Lost to the Well" when the Void Seer takes the match.

## Re-blend (2026-12-10)

The shipped take 2 had its robot pass mixed in **inverted**: lag 68 samples, signed correlation −0.369. That came from the old argmax-|cc| alignment.

`void_seer_wins_take2_realigned.mp3` is the same dry take and robot pass re-blended at lag −35 (correlation +0.324), using the corrected alignment described in `art/review/announcer/vigil/PROVENANCE.md`.

It now replaces `apps/game-web/public/assets/audio/announcer/void_seer_wins.mp3`.
- The gain trim stays 1.622: the active part measures −20.2 dB.
- `LINE_SECONDS` is 1.99.

The older Abyssal, Hollow and "Lost to the Well" lines were checked on 2026-12-10 (phasecheck.py): all three are in phase, so they were left unchanged.
