# The Void Step: sound candidates, provenance

Generated 2026-12-10 (00:14 UTC) for the Void Seer's Void Step. There are four candidates. Nothing is wired into the
game and nothing is committed. **Nobody has listened to these.** The takes were chosen and shaped by measurement.

## Listen

- `reel.mp3` / `reel.mp4` (18.8 s, the mp4 is the concept art plus the audio, for a phone). It plays the current
  in-game sound first, then each candidate three times, 1 s apart:
  0:00.8 current · 0:04.4 **1 Air** · 0:08.0 **2 Glass** · 0:11.6 **3 Rush** · 0:15.2 **4 Rift**.
- `void_step_<n>_<name>.mp3`: each candidate as one sound, timed to the move (below).
- `_parts/void_step_<n>_<name>_vanish.mp3` and `_arrive.mp3`: the same candidate as two parts, if the game should
  trigger them separately. `_parts/void_step_current_reference.mp3` is today's sound, rebuilt the way
  `soundDirector.ts` plays it: `projectile_fire_1` at 1.35× as the void starts and at 0.78× as it ends.
- `_source/`: the 16 untouched ElevenLabs downloads (`<prompt>_t<take>.mp3`), with their original tags.

## Timing

At 60 fps the move is tell 10 frames (0.167 s), void 8 frames (0.133 s), then the arrival. Each one-shot starts on
the **tell's first frame**:

- 0.000–0.167 s: the suck rises through the tell and snaps shut (8 ms fade) as the Seer vanishes.
- 0.167–0.300 s: the void. Near silence, apart from the tail of the snap.
- 0.300 s: the arrival crack, then its tail (0.55–0.60 s).

**Wiring note (not done):** `updateVoidStep` fires its first sound when the phase becomes `void`. To use a one-shot,
fire it once when the phase becomes `tell`, at rate 1. To use the parts, play `_vanish` at `tell` and `_arrive`
at the end of `void`. Both are one-line changes. Each would replace the `combat.void_step` sample, so the
Original profile would change for the Void Seer. Per James's "subtle and reversible" rule, check with him first.

## Candidates

All four are mono (the engine pans every cue), written as identical-channel stereo MP3 at 44.1 kHz and 192 kbps,
like the first-pass set. Each one-shot peaks at −1 dBFS; its vanish part sits 2 dB below the arrival (3 dB for Rift).

| # | Name | Vanish (take, seconds used) | Arrival (take, seconds used) | Character, by measurement |
|---|---|---|---|---|
| 1 | **Air** | `vanish_t2` 0.302–0.469 | `arrive_t4` 0.000–0.550 | A mid/high rising suck. The brightest arrival: highs stay strong for the first 200 ms. |
| 2 | **Glass** | `vanish_t3` 0.422–0.589 | `arrive_t1` 0.009–0.609 | The brightest, airiest suck (very wide, folded to mono). The arrival is a crack, then a low swell. |
| 3 | **Rush** | `air_t2` 0.367–0.534 | `arrive_t2` 0.000–0.550 | A broadband whoosh (all three bands rise). A boomier arrival. |
| 4 | **Rift** | `vanish_t4` 0.427–0.594 | `tear_t1` 0.000–0.550 | The heaviest: a sub-led suck, and a deep implosion thump with its crack on top. |

**Shaping:**
- **Vanish:** the 0.167 s before the take's loudest 5 ms window. Every vanish take was still rising when the model
  ended it. A 25 ms squared fade-in, then an 8 ms cut.
- **Arrival:** from 3 ms before the first sample within 30 dB of peak, 0.55–0.6 s long, with a raised-cosine fade
  over the last 40%.

## What the model did

| Prompt | Asked | Got |
|---|---|---|
| vanish | an inward suck that snaps shut | All four are reversed-whoosh rises that run to the end of the clip. t3 and t4 are very wide (L/R correlation −0.25 and −0.15). |
| arrive | a sharp crack with a glassy shimmer | All four hit at once with a bright mid/high crack lasting about 0.3 s, over a low swell (88–96% of power below 200 Hz). **None has a long high shimmer tail.** If "faint violet shimmer" matters, an in-game layer may be needed. |
| air (one-shot) | suck, a gap, then a crack | No gap and no crack: 0.8 s rising whooshes, 3.5–6.6 dB off centre, L/R correlation −0.12. Used only as vanish material (Rush). |
| tear (one-shot) | an implosion, then a high zap | Sub-heavy throughout (96–98% below 200 Hz), with the crack at the onset and no separate zap. Used only as an arrival (Rift). |

The one-shot prompts didn't produce the two-part shape, so every candidate is assembled from parts to the move's
timing.

## Generation record

- **Tool:** the hosted ElevenLabs MCP (`creative_add_flow_node`, `creative_run_flow_nodes`,
  `creative_get_flow_run_status`). Flow "Gravity Well - Void Seer audio" `eAfyYbjMq2TJDPHYKDbS`.
- **Model:** `eleven_text_to_sound_v3`, loop off, 4 takes per node (the default).
- **Output:** MP3, 44.1 kHz, 128 kbps.

| Prompt (exact) | Node | Duration / influence | Takes (generation ID) |
|---|---|---|---|
| vanish: `Sci-fi teleport vanish, a fast reversed whoosh sucking inward and snapping shut like air tearing closed, punchy anime action, dry` | `EXpGdeMrsYjgGDiYGYSi` | 0.6 s / 0.5 | t1 `kGjWpHGo41aYamXvcHs8`, t2 `QwvPb0EgR9jVnrd52Mp0` (Air), t3 `1uYE26OFL7rRI3c1qWgO` (Glass), t4 `t8rUVblSxMjdw3cR3yNf` (Rift) |
| arrive: `Sci-fi teleport reappearance, a sharp energy crack popping into existence with a short bright glassy shimmer tail, punchy anime action, dry` | `KQE4JJ8xAh7ISZNjVTGo` | 0.8 s / 0.5 | t1 `jO4wp87QvmAUaWhCD5pw` (Glass), t2 `3Z0ccY2dDZit8jJaHxwU` (Rush), t3 `ulf7H0x18jnnPtpZsIGB`, t4 `nR8zGukgS9yo3FQ2yCX6` (Air) |
| air: `Sci-fi instant teleport: a very quick reversed whoosh sucks inward, a split second of near silence, then a sharp energy crack as it reappears, with a faint glassy shimmer tail, punchy anime action, dry` | `leoFztrIJgKKVF9G42sj` | 1.0 s / 0.6 | t1 `PtKqbEhwLuwKacXT6P7s`, t2 `ruIhiDUCx4bxV1FZlENZ` (Rush), t3 `QwAefMz7t89kflmFkXGd`, t4 `OG8Iv86RYKxd1LVSHUYH` |
| tear: `Dark energy blink teleport: space rips open and implodes with a deep inward suck and a sub thump, then a crisp high zap snaps back into existence with a cold crystalline ring, punchy anime action, dry` | `QHfU3Y9jdjWT1aQFYsBQ` | 1.0 s / 0.6 | t1 `2klO0RQBFoqI8WaVUbRc` (Rift), t2 `aOvS7Kc64D6gkYQofM0y`, t3 `aKIOxg80zNBnRSjl8GzB`, t4 `zXfgi4KFQkJTxF9mHhFU` |

The `_source/` numbering follows the order of the run's sessions, not the finish order. The mapping is the table above.

**Credits: 44** (the per-take prices are 2 for 0.6 s, 3 for 0.8 s and 3 for 1.0 s, ×4 each). The account total for the
whole Void Seer job is in `art/review/music/void_seer/PROVENANCE.md`.

**Tools:** the measurement and assembly scripts are in `/home/james/gwrev-render/void_seer_audio/tools/`
(`measure_sfx.py`, `bands.py`, `void_step.py`, `mp4.py`). They ran in Blender 5.2's `aud` with numpy, through `hb_blender`.

## In game (2026-12-10, James's pick: 1 Air)

- **Files:** `apps/game-web/public/assets/audio/sfx/void_step_vanish.mp3` and `void_step_arrive.mp3`, byte copies of
  `_parts/void_step_1_air_vanish.mp3` and `_arrive.mp3`.
- **Sample:** `void_step`, with variants `vanish` (trim 0.770, so the active part is about −21 dBFS, a wind-up) and
  `arrive` (trim 0.531, about −19 dBFS, just under the hits). The borrowed energy bolt played at about −22.
- **Trigger:** in every sound profile, Original included (James OK'd this for her new move), `soundDirector.ts`
  `updateVoidStep` plays `vanish` on the tell's first frame and `arrive` as the void ends, 8 frames later. Both are
  tied to the sim's frames.
