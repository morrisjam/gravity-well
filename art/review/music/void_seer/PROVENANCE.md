# The Void Seer's battle theme: two takes, provenance

Generated 2026-12-10 for the Void Seer, the fourth fighter. Today the game plays the battle theme as her track.
Nothing is wired into the game and nothing is committed. **Nobody has listened to these takes.** Every judgement
below is a measurement. Measurement cannot tell whether the hook is audible or memorable, or whether the choir
can actually be heard.

## Listen

- `reel.mp3` / `reel.mp4` (1:42). For take A, then take B, in turn:
  1. the Hunt's first 8 bars, where the hook should be on the bells;
  2. 4 bars before to 8 bars after the Engage downbeat;
  3. the loop seam (6 s before the loop end, then 6 s from the loop start).
- `void_seer_a.mp3`, `void_seer_b.mp3`: the **untouched** API output, byte-identical to the response body.
  `void_seer_a.mp4` and `void_seer_b.mp4` are the same audio with the concept art, for a phone.
- `_seams/<take>_loop_bars<s>-<e>_seam.mp3`: 8 s before the loop end, then 8 s from the loop start, joined with the hard
  jump Web Audio makes. The `_alternative_` files are the second choice.
- `loops.json`: the grid, the section times, the Engage downbeat and the loop points, in seconds and samples.

## The brief, and the design

James on every earlier track: it lacked "tonal character or a meaningful hook". So both takes share:

- **One named hook, "the Seer's Glance".** Five notes: D, E-flat, A, G, then a drop to a long low D (four quick
  even notes and one held), "played exactly the same every time it appears". It is written as a wordless line
  `(ah... ah... ah... ah... ooh...)` in the sections that state it.
- **Key:** D minor with a cold flat second (D phrygian colour).
- **Tempo:** 140 BPM, the game's EDM. A bar is 1.714 s.
- **Character:** cold, precise and eerie; dread and stillness, then sudden strikes. A wordless female choir, glassy
  plucked or bell-like arps, and a tight, off-kilter hunting groove. No guitar.
- **Plan:** 64 bars, 109.71 s, so every section boundary falls on a bar line.

| Bars | Section | Length | Role |
|---|---|---|---|
| 0–8 | Stillness | 13.71 s | A drone; the bells state the hook alone; a strike in the last bar, then a riser |
| 8–24 | The Hunt | 27.43 s | The off-kilter groove; the bell arps play the hook every two bars; silent half-beats, then stabs |
| 24–40 | **The Strike** | 27.43 s | The drop: "a huge impact on the very first beat". The hook as the lead |
| 40–48 | The Veil | 13.71 s | A breakdown. The bass pulse keeps going; the hook slowly; a strike and riser into… |
| 48–64 | **The Strike Returns** | 27.43 s | The drop again, at full energy to the last beat. No ending, no fade |

- **Take A, choir-led:** the choir carries the hook, over a broken-beat groove that "skips and lurches".
- **Take B, arp- and lead-led and harder:** a glassy plucked arp and a cold detuned lead carry the hook, the choir
  is a swell behind them, with four-on-the-floor plus a stuttering syncopated kick.

The exact bodies sent are in `_requests/void_seer_a.json` and `void_seer_b.json`. The chunk shape has no global
styles, so the five shared styles open every chunk, as in round 2. Every chunk excludes lyrics, sung words, spoken
words, fade-out, tempo change, guitar, major key, muddy boomy low end and generic stock music. The last chunk also
excludes an ending, outro, silence, slowing down and ritardando.

No artist, band, composer, game, film or franchise is named in any request.

## Generation record

| | |
|---|---|
| Endpoint | `POST https://api.elevenlabs.io/v1/music?output_format=mp3_48000_320`, curl. The key came only from the header file. It is in no file, argv or log. |
| Model | `music_v2_5`, `composition_plan.chunks`, `context_adherence: high`, `sign_with_c2pa: true`. No seed; `store_for_inpainting` was left at false. |
| Free check first | Both plans went through `POST /v1/music/plan` with `source_composition_plan` (free). HTTP 200, with the same section names and durations. The planner rewrote every chunk's styles into short phrases and **dropped "140 BPM" and the hook line**, so its rewrite was not used. The plans were sent as written. |
| Calls | Two compose calls, one at a time, **both HTTP 200 on the first try**. No retries. |

| Take | song-id (response header) | x-trace-id | Started (UTC) | Requested → decoded | Credits |
|---|---|---|---|---|---|
| A | `JFlCnMEKH9rQzSCDTIOO` | `973facc82fb9b77db0a4f9eddc19fb3f` | 00:16:11 | 109.715 → 109.800 s | 1,371 |
| B | `YI6TNODCNhumvJzbtm34` | `fa446e8293607d3c1e7e9c46589e774e` | 00:16:34 | 109.715 → 109.800 s | 1,371 |

The API returns no history id, only `song-id`. Each take is 12.5 credits a second, as in round 2.

## Credits for the whole Void Seer job

All three folders, read with the free `GET /v1/user/subscription` (`character_count`):

| | Credits used (of 90,000) |
|---|---|
| Before (00:13 UTC) | 60,745 |
| After the SFX and speech | 60,841 (+96: SFX 44, speech 52; the robot passes and the plan checks were free) |
| After take A (registered) | 62,212 (+1,371) |
| **After everything (00:28 UTC)** | **63,583: 2,838 in all** (cap 4,500). Take B's 1,371 accounts for the rest exactly. |

## Measurements

These were measured with Blender 5.2's `aud` and numpy, on the untouched files. The scripts are in
`/home/james/gwrev-render/void_seer_audio/tools/` (`measure_music.py`, `loops.py`, `music_out.py`).

- **Tempo: exactly 140.** At 140 BPM the beat phase is the same in every groove section: 0.030 s in A and
  0.036 s in B, which is the extra MP3 frame plus a few ms. So the bar lines sit on the plan.
- **Key:** the strongest chroma in both takes is D and E-flat, then A and B-flat or C-sharp, in every section. That
  is the asked-for D with a flat second, and three of the hook's notes. In round 2 keys were ignored; here they
  weren't. That still doesn't prove the hook is played.
- **No fade.** The last four bars hold steady (A −12.8 to −15.3 dB, B −9.8 to −10.3 dB per half bar), and the last
  half-second is at full level (A −12.8, B −10.5). Both end on bar 64, at 109.74 and 109.75 s, inside the file.
- **Peaks:** A −0.13 dBFS, B −0.52 dBFS. No clipping.

| Section | A RMS | A centroid | B RMS | B centroid |
|---|---|---|---|---|
| Stillness | −27.8 dB | 2,086 Hz | −17.4 dB | 787 Hz |
| The Hunt | −15.8 | 2,984 | −12.3 | 874 |
| The Strike | −14.8 | 3,600 | −10.2 | 4,223 |
| The Veil | −14.3 | 3,480 | **−17.4** | 3,010 |
| The Strike Returns | −14.4 | 3,567 | −10.1 | 4,279 |

- **B has the shape that was asked for:** the Hunt builds, the drop is about 2 dB up, the Veil really drops out, and
  the return slams back.
- **A is flat from the Hunt on:** its breakdown is as loud as its drops.

**The Engage moment.** Onset strength is in multiples of the median, at each beat from 4 beats before the
downbeat to 4 after:

- **B, bar 48 (82.322 s):** `0.6 1.1 0.8 0.8 | 15.1 5.3 9.7 15.7 5.3`. Near silence, then a big hit on the downbeat, and
  the level jumps from −17 to −10 dB per bar. This is the clearest big moment in either take.
- **B, bar 24 (41.18 s):** `4.8 15.0 14.2 4.2 | 5.9 16.5 …`. The groove hits hard, but there is no distinct hit on
  the downbeat, and the late Hunt is already at drop level.
- **A, bar 24 (41.173 s):** `8.2 4.8 4.0 7.8 | 6.8 6.2 …`. **There is no distinct impact.** Bar 48 is the same.

**Suggested values (by measurement only):**

| Take | Engage at (`MUSIC_ENGAGE_AT`) | Loop (start → end) | Alternative loop |
|---|---|---|---|
| A | 41.173 s (bar 24, the planned drop) | bars 20→60: 34.320 → 102.887 s (40 bars, click 0.46, −14.7 / −15.0 dB either side) | bars 24→64: 41.163 → 109.744 s (click 1.18) |
| B | **82.322 s (bar 48, the measured hit)**; or 41.180 s (bar 24) | bars 24→64: 41.174 → 109.750 s (40 bars, click 0.18, −10.0 / −10.0 dB) | bars 8→64: 13.741 → 109.750 s (56 bars, 96.0 s, click 0.10; drops from the drop level to the Hunt, −10 → −17 dB) |

The click score is the second-difference peak at the join over the file's 99th percentile, so under 1 is
no click. The loop start was allowed to slide up to 10 ms to the quietest join. With B's pick, a round started at
the bar 48 hit plays the Strike Returns, then loops to the Strike, the Veil and the Returns again.

**Note for wiring:** `roundMusicTrack` sends any fighter without a theme to the battle theme. The Void Seer would
need a `void_seer` entry in `MUSIC_TRACKS`, a `track(...)` with a loudness trim (re-measure as the README says), and a
`MUSIC_ENGAGE_AT` value.

## What measurement can't tell

- Whether the five-note hook is actually played, and played the same each time. The chroma fits; the melody is
  unverified.
- Whether the choir is there and audible (round 1 found the model ignored chant lines).
- Whether take A's "off-kilter" broken-beat feel reads as hunting or as messy.

## In game (2026-12-10, James's pick: take B)

- **File:** `apps/game-web/public/assets/audio/music/void_seer_theme.mp3`, re-encoded from `void_seer_b.mp3` in the
  same format as the other tracks: 48 kHz stereo MP3, 160 kbps, Blender `aud`. The take ends 50 ms after the loop
  end, so the whole take is kept (109.8 s). Cross-correlation against the source finds **0 ms timeline offset** at
  the loop start, the bar-48 hit and the loop end.
- **Trim:** 0.465, which brings the round-2 gated RMS (−11.35 dB) to −18, as for the other match themes.
- **Loop:** 41.174 → 109.750 s (bars 24–64).
- **Engage:** `MUSIC_ENGAGE_AT` 82.322 s, so the bar-48 hit lands on "Engage".
- **Track:** `MUSIC_TRACKS.void_seer`. The Void Seer's rounds play it; the deciding round still plays the battle theme.
