# Music, first round: provenance

Generated 2026-12-08 for Gravity Well review, from James's refined brief: a lighter, ethereal title and menu
track, a Vanguard theme (EDM with a Japanese mecha-anime electronic feel) and a Hollow theme (still EDM, with
more edge and above all dread). There are two candidates per track. Nothing here is wired into the game.
Nobody has listened to these files: every judgement below is a measurement (see "How the takes were measured").

## Summary

| | |
|---|---|
| Tool | Hosted ElevenLabs MCP server on James's own account (Starter): `creative_add_flow_node`, `creative_run_flow_nodes` (one `estimate_only` call, then real runs), `creative_get_flow_run_status`, `account_get_usage`. |
| ElevenLabs flow | "Gravity Well Music v2 – refined brief" `QWrfFjOMfSPZQXwUa5eR`, 7 music nodes (1 test + 6 candidates). Each generation also appears as a project in the ElevenLabs Music app (IDs below). |
| Model | `eleven_music_v2_5` for everything. v2 and v1 take the same parameters, so the newest was used throughout to keep candidates comparable. |
| Parameters that exist | `duration_seconds` (3–600), `lyrics_type` (auto / custom / instrumental), `instrumental`, `lyrics`. There is **no loop option, no stems option, no tempo or key field and no composition-plan input** in this tool. Structure and tempo can only be asked for in the prompt and in section tags in the lyrics. |
| Takes | One per candidate (`generations_count: 1`), because the two candidates per track use different prompts and each 90–150 s take costs 1,350–2,250 credits. |
| Output | MP3, 48 kHz, 192 kbps CBR, stereo. This is the only format the tool returns, so it is the highest quality offered here. Each file has an ID3v2.4 tag carrying an embedded C2PA content-credentials manifest (GEOB frame) and a gapless Info tag (576 samples of encoder delay and 576 of padding). Every take decodes to exactly the requested length: 90.000, 120.000 or 150.000 s. |
| Delivered files | **Untouched downloads**, byte-identical to ElevenLabs' files: no trim, gain or re-encode. That keeps the C2PA manifest intact. Loop points are supplied as metadata in `loops.json` instead of being cut into the audio. |
| Extras | `_seams/`: a 16 s audition clip per candidate, the 8 s before the loop end followed by the 8 s from the loop start, which is exactly what a looping player plays. These are re-encoded with Blender's FFmpeg at 192 kbps and are review aids only. `_earlier_brief/`: three full tracks the cancelled first attempt had already paid for (see "The cancelled attempt"). |

| Track | File | Length | Tempo (asked → measured) | Integrated loudness | Energy below 80 Hz | 2–6 kHz level | Loop found |
|---|---|---|---|---|---|---|---|
| title | `title/title_1.mp3` | 90 s | 80 → 80.2 | −21.4 LUFS | 0.0 % (−43.6 dB) | −27.8 dB | 11.858–71.858 s (60.000 s, 20 bars), strong |
| title | `title/title_2.mp3` | 90 s | 92 → 91.5 | −13.3 LUFS | 4.6 % (−13.1 dB) | −27.2 dB | 18.608–81.561 s (96 beats), strong |
| vanguard | `vanguard/vanguard_1.mp3` | 150 s | 148 → 148.0 | −12.0 LUFS | 47.7 % (−3.3 dB) | −12.9 dB | 46.256–137.068 s (56 bars), strong |
| vanguard | `vanguard/vanguard_2.mp3` | 150 s | 142 → 142.2 | −12.2 LUFS | 50.5 % (−3.0 dB) | −13.1 dB | 16.974–139.511 s, strong at the seam (see Looping) |
| hollow | `hollow/hollow_1.mp3` | 120 s | 140 → 140.3 | −14.7 LUFS | 53.8 % (−2.7 dB) | −13.0 dB | 42.333–90.331 s (28 bars), weak |
| hollow | `hollow/hollow_2.mp3` | 120 s | 140 → 140.3 | −12.0 LUFS | 39.5 % (−4.1 dB) | −10.1 dB | 56.733–104.736 s (28 bars), weak |

"Energy below 80 Hz" is the share of total spectral power, the measure the cancelled test was judged by
(60 % there). The dB columns are each band's power relative to the whole file. Shares come from a 2,048-point FFT
and dB levels from an 8,192-point one, so the two can differ by about 0.2 dB.

**How the candidates differ, one line each:**

- **title_1:** vocal-led and very sparse. A soft female wordless chant and humming over high pads, glassy arpeggios and bells, at 80 BPM. Almost all of it sits at 250 Hz–2 kHz, with practically no bass. It is the quietest file by 8 dB.
- **title_2:** arpeggio-led with more motion, at 92 BPM. Crystalline arpeggios and soft hand percussion, with humming and a distant female choir. It keeps a little warm bass (about 19 % of energy below 250 Hz) and opens with about 6 s of near-silence.
- **vanguard_1:** guitar featured. The fuzzed garage-blues riff was asked to share the lead with the synths at 148 BPM, through two builds and drops, and it is the steadiest in level (LRA 3.0 LU). One breakdown dips at about 80–90 s.
- **vanguard_2:** synth-led trance at 142 BPM. Supersaw leads and arpeggios carry it, with guitar asked for only as light accents at the drops. It has a long, deep breakdown at about 95–120 s (down to −23 LUFS), hence the higher LRA of 8.1 LU.
- **hollow_1:** driving four-on-the-floor industrial EDM at 140 BPM. It moves through clear sections: brooding intro, quieter build, drop at about 45–70 s, breakdown with a low male chant at about 70–80 s, and a heavier final drop at about 95–110 s.
- **hollow_2:** half-time "slow dread" at 140 BPM, with the chant and a high female wail asked for throughout. It is one long crescendo, from −16 LUFS at the start to −9.4 LUFS near the end. It is the brightest (centroid 758 Hz) and the widest in stereo (L/R correlation 0.42) of the six.

## Credits

| | Credits |
|---|---|
| Account at the start of this session | 10,481 of 90,000 used, rising to **11,881** a few minutes later with no new generation: the cancelled attempt's last charges were still landing |
| Account after this session | **23,269** of 90,000 used (stable across two checks) |
| This session, reported by the tool per generation | **11,250**: one 30 s test (450) + 2 × 90 s (1,350 each) + 2 × 150 s (2,250 each) + 2 × 120 s (1,800 each) |
| This session, by account | 11,388 (138 more than reported; cause unknown, possibly unrelated activity or billing lag) |
| The cancelled attempt (flow `Cb07O5Y3CKANbv8GLpVA`), reported | **5,565**: 30 s test 450 + Scribe transcription 165 + three full tracks 1,350 + 1,350 + 2,250 |
| **Round total, reported** | **16,815** (budget 20,000). By account, from 6,266 at the end of the SFX round to 23,269: 17,003 |

- **Observed price: 15 credits per second of music, 900 credits per minute,** flat for every length from 30 to 150 s. That is US$0.18 a minute at the price the tool reports, and it matches ElevenLabs' pricing page ("about 900 per minute").
- **The estimate reads 1.67× high,** not 3× as with sound effects. `estimate_only` for all seven nodes (750 s) quoted 18,750 credits, which is 25 credits per second.
- **The brief assumed the cancelled attempt had left only a 30 s test.** In fact three full-length tracks from that attempt also finished, after the cancel, for 4,950 credits. They are counted in the round total above, and their files are in `_earlier_brief/`.
- **Monthly music minutes:** ElevenLabs' music terms give Starter a 17-minute monthly generation cap (Exhibit A), while the /music page grid shows 33. This month's music now totals 18.5 minutes (6.0 from the cancelled attempt and 12.5 from this round), and no generation was refused. Which figure applies is unknown, so further music this month may be refused.

## How the takes were measured

There was no listening pass. Every take was decoded with Blender 5.2's bundled `aud` module (FFmpeg) and measured with numpy:

- **Loudness:** BS.1770 integrated loudness, loudness range, maximum short-term loudness, sample and 4× true peak, and clipped samples.
- **Tempo:** autocorrelation of a spectral-flux onset envelope, refined to about 0.05 BPM. On the 80 BPM title it locks to the eighth-note rate (160.3), as noted.
- **Spectral balance:** power share and level in the bands <80 Hz, 80–250 Hz, 250 Hz–2 kHz, 2–6 kHz and >6 kHz, plus the spectral centroid.
- **Stereo:** L/R correlation, side/mid ratio and L/R balance. All six are within 0.2 dB L/R.
- **Shape:** loudness in 5 s steps, the first and last 2 s, and where the full-level body ends.
- **Faults:** dropouts (any 50 ms window more than 25 dB below its surrounding 4 s), DC offset and stuck samples. **None found in any take.**
- **Loop search:** see Looping.

## Looping

**The tool has no loop mode.** The model also **ignored "no ending, no fade-out"** (asked for in the title prompts) and "stays at full energy to the end" (asked for in the Vanguard prompts). Every take winds down at the end:

- Five takes fade over their last 3–8 s, with the last 2 s at −54 to −75 LUFS.
- `vanguard_2` ends abruptly: −19.6 LUFS over the last 2 s, then a fast fade in the last 0.5 s.
- The cancelled attempt's three tracks did the same.

So each loop has to sit **inside** the take. The intended use is Web Audio `loopStart`/`loopEnd`: play from 0, so the intro plays once, then jump from the loop end back to the loop start forever.

**How the loop points were found (`loops.json`):**

1. **Find matching passages.** Each ~85 ms frame gets a 4 s spectral-texture "context": 40 log bands, 2 s either side. Every pair of contexts at least a minimum distance apart is compared, and the loop must cover at least 55 % of the take (40 % for Hollow). Both contexts must lie inside the full-level body, there is a penalty for a level step, and there is a small bonus for longer loops.
2. **Refine the best eight pairs.** The loop length is fitted to the onset envelope (rhythm) within ±0.25 s, then to the waveform (phase) within ±3 ms. The winner is the pair with the best combined texture, rhythm and waveform match.
3. **Place the seam.** The seam is slid within ±1 s to where the two copies agree best, and scored like the SFX loops: second-difference energy at the join against the 99th percentile elsewhere. **Every seam scores under 0.35, so none clicks.**

| Candidate | Loop (s) | Length | Rhythm match at seam (one-bar reference range) | Waveform match | Level step at seam | Verdict |
|---|---|---|---|---|---|---|
| title_1 | 11.858 → 71.858 | 60.000 s = 80 beats | 0.70 (0.47–0.77) | 0.91 | −24.6 → −23.6 dB | Strong |
| title_2 | 18.608 → 81.561 | 62.953 s = 96.0 beats | 0.56 (0.40–0.60) | 0.74 | −14.4 → −14.9 dB | Strong |
| vanguard_1 | 46.256 → 137.068 | 90.812 s = 224.0 beats (56 bars) | 0.69 (0.66–0.92) | 0.69 | −13.1 → −13.6 dB | Strong |
| vanguard_2 | 16.974 → 139.511 | 122.537 s = 290.45 beats | 0.73 (0.20–0.45) | 0.75 | −13.6 → −13.9 dB | Strong at the seam, but not a whole number of bars (see below) |
| hollow_1 | 42.333 → 90.331 | 47.998 s = 112 beats (28 bars) | 0.27 (0.14–0.62) | 0.03 | −19.2 → −22.2 dB | Weak: texture matches (0.74) but the rhythm only partly |
| hollow_2 | 56.733 → 104.736 | 48.003 s = 112 beats (28 bars) | 0.34 (0.24–0.47) | 0.19 | −12.6 → −14.0 dB | Weak: the track is one long crescendo |

"Rhythm match" is the correlation of the onset envelopes over ±4 s around the seam. The reference range is the same measure between a passage and the bar after it, at six points inside the track: what the song scores against itself.

- **vanguard_2:** the seam matches locally, but the loop holds 290.45 beats, not a whole number of bars. The model's beat grid probably shifts during the long breakdown. If the join sounds late or early by half a beat, use a shorter loop inside one section.
- **Hollow:** both tracks are through-composed, with sections of very different intensity (hollow_1) or a steady build (hollow_2), so no long loop matches well. The 48 s loops are the measured best. Longer alternatives are in `loops.json`, with seam clips `_seams/hollow_<n>_alt_seam.mp3`:
  - **hollow_1 alternative, 34.071 → 102.639 s:** its rhythm match is better (0.62), but it drops 8 dB from the final drop into the quiet build.
  - **hollow_2 alternative, 27.598 → 96.385 s:** its texture match is poor (0.18).
- **Browser caveat, from the SFX round:** loop points are in the gapless-decoded timeline. Chromium honours the gapless tag. Playwright's WebKit on Linux ignored it in the SFX round, which would shift every point by roughly 20–25 ms. Safari and Firefox are untested.
- **For a guaranteed seamless loop in every browser:** decode once, then loop the `AudioBuffer` with `loopStart`/`loopEnd`. The engine has no music loop playback yet.

## Stems

**Not available through these tools, so not tried.** The music node has no stems parameter, and the flow has no stem-separation node type (the node-type list was checked).

What ElevenLabs offers, read by a web-fetch helper on 2026-12-08:

- **API:** the API reference documents `POST /v1/music/stem-separation`. It takes an uploaded audio file and returns a "ZIP archive containing separated audio stems" (https://elevenlabs.io/docs/api-reference/music/separate-stems).
- **Not found:** stem names, the price, and which plans may use it.
- **Web app (unconfirmed):** the /music plan grid appears to show "2 and 4 stems" for Starter and Creator, and "Up to 6 stems" for Pro.

Because the endpoint takes any uploaded file, it could split any of these takes. James could try it on `vanguard_1` in the web app, in its Music project `nkbaK8FQzcVOcey0K1Mm`. I did not call the API directly: this session has no API key, and the brief limits me to the MCP tools.

**Without stems, the game can still raise intensity at a launch or final round.** The tracks already have quieter and louder sections: `vanguard_1`'s drops against its 80–90 s breakdown, and `hollow_1`'s 95–110 s final drop. Each section could be its own loop region.

## Licence position: ElevenLabs Music on the paid Starter plan, in a commercial game

A web-fetch helper read these on 2026-12-08: the Music Terms at https://elevenlabs.io/music-terms ("Last updated: 09 October 2026"), https://elevenlabs.io/pricing, https://elevenlabs.io/music, https://elevenlabs.io/terms-of-use and the ElevenLabs docs. Quotes are as it reported them. This is a summary, not legal advice.

**What I can confirm (from those pages):**

- **Starter allows commercial use, but not in "Studio Games".**
  - **Starter's music grant:** "All online and offline commercial use permitted, except film, TV, radio, and Studio Games."
  - **Studio Game:** a game "commercialized by sale, advertising, or any other form of monetization, but does not include an Indie Game" (Music Terms 4.8(j)).
  - **Indie Game:** game revenue "less than $500,000" across all versions and DLC, *and* the publisher's total game revenue "less than $1,000,000" in its last financial year (4.8(c)).
  - **Losing Indie status:** if a game stops qualifying, there are 60 days to move to "a plan that permits use of Output in a Studio Game" (4.7).
  - **Which plans allow Studio Games:** every self-serve plan through Business excludes them. Only "Enterprise Music" reads without the exclusion.
- **So Gravity Well on Starter is fine only while it qualifies as an Indie Game.** A sold or monetised release above those revenue limits would need a higher plan, apparently Enterprise.
- **Starter is "For Individual Use Only".** The terms don't define this. Eligibility for entities (a company publishing the game) starts at the Scale plan. Enrolling on an ineligible plan "may result in suspension or termination of your account or loss of Output" (1.4). **If a company will publish the game, check this first.**
- **Ownership:** "as between you and ElevenLabs, you retain any and all rights in and to your Input and Output" (Music Terms 2.2).
- **Attribution:** none needed on Starter ("No Attribution Required", Exhibit A).
- **Not exclusive:** output "may not be unique across users" (Terms of Use §10). ElevenLabs also keeps a "perpetual and irrevocable" non-exclusive licence over content, including Output, "to develop new services and products" (Terms of Use 4(d)).
- **After cancelling:** "Output remains subject to the plan in effect when that Output was created" (Music Terms 1.5). These files stay under the Starter terms even if James later upgrades. Re-generating on a higher plan may be needed to get that plan's rights.
- **Soundtrack release:** streaming is "Prohibited" on Starter and "Permitted" from Creator up (Exhibit A). Music libraries are prohibited on self-serve plans (4.2).
- **AI disclosure:** James is responsible for each platform's "policies on the disclosure of AI-generated content" (4.4). This matters for storefront listings.
- **Provenance:** ElevenLabs "does not warrant that any Output carries a watermark or provenance signal" (Music Terms 3.4). These files *do* carry a C2PA manifest, and it is intact because they are untouched. The SFX round quoted the use policy (§10): "You must not remove, alter, or conceal ElevenLabs watermarks, metadata or other provenance signals." Any later trim or loop edit drops the manifest, so decide how the build carries credentials (for example an asset manifest listing the generation IDs below).

**What I could not confirm:**

- **Whether a game already shipped keeps its licence** after the subscription ends, or after it stops qualifying as Indie beyond the 60-day window. No express clause was found.
- **Whether a standalone soundtrack sale** (not streaming) is allowed. Not addressed for music.
- **Game trailers and YouTube Content ID.** Not addressed. The "Media Rights" clause covers syncing Output to audiovisual content.
- **The UK/EEA version of the terms** (https://elevenlabs.io/terms-of-use-eu), which may apply to James. Not read.
- **The help centre** (help.elevenlabs.io) returned HTTP 403.
- **The pages disagree with each other.** The docs say music is "cleared for nearly all commercial uses … from advertisements to gaming". The pricing page lists "Music commercial use" for Starter. The /music FAQ and the Music Terms carry the Studio Games exclusion. **Ask ElevenLabs to confirm in writing before release.**

## What the model got wrong, and the prompts I'd change

- **The title's low end is fixed; its "air" is still missing.**
  - **What worked:** the cancelled title prompts asked for "deep evolving synth pads", a "sub-bass pulse" and a "low male humming drone", and measured 56–75 % of their energy below 80 Hz. This round asked only for mid and high register instruments, ending "No heavy drums, no sub-bass, no deep drones, no electric guitar." Energy below 80 Hz fell to 0.0 % and 4.6 %. **The negative phrasing worked.**
  - **What didn't:** "shimmering", "crystalline", "glassy bells" and "sparkling" did *not* bring brightness. Both titles sit at about −27 dB in the 2–6 kHz band, against −10 to −13 dB in the match tracks. They are mid-heavy (80–98 % of their power at 250 Hz–2 kHz), so they may sound boxy rather than airy.
  - **Next try:** name high instruments and the top end explicitly: "glockenspiel and celesta sparkle, breathy airy high vocals, crisp shimmering hi-hat-like ticks, bright open top end". Keep the negatives.
- **title_1 is very sparse and quiet,** at −21.4 LUFS and a −5.7 dBTP peak. That's not a fault, because the game normalises music anyway, but it may feel thin. title_2's "soft warm bass note underneath" gave a better-balanced result.
- **"Bright, not muddy" did not lighten the Vanguard low end.** Both Vanguard takes have 48–51 % of their energy below 80 Hz, more than the cancelled `earlier_battle` (32 %), whose prompt said nothing about brightness. That's normal for EDM, but if they sound boomy, ask for "a tight, punchy kick and a clean mid-range bass" instead.
- **Guitar prominence can't be measured.** The two Vanguard takes are almost identical in spectral balance, so whether vanguard_1 really features the guitar more needs a listen.
- **Endings:** "no ending, no fade-out" and "stays at full energy to the end" were ignored every time (see Looping). Next time either:
  - ask for 10–20 s more than the loop needs and cut the loop inside it, as done here, or
  - for Hollow, ask for "steady intensity in repeating 16-bar sections, no crescendo", so a long loop exists.
- **Hollow loops are weak** for the same through-composed reason. `hollow_2`'s "tension creeps and tightens" produced exactly that, a crescendo of about 6 LU across the track, which fights looping.
- **Wordless vocals are unverified.** The section tags and "(instrumental)" lines in the custom lyrics follow the cancelled test. On that test a Scribe transcription (165 credits) returned no recognisable words, which can't tell "wordless vocals" from "no vocals". No transcription was run this round: Scribe costs about 5.5 credits per second and could not answer the question either.
- **Peaks:** `vanguard_2` has one clipped sample (+0.08 dBTP). All others peak at −0.09 dBTP or lower. Playing music a dB or more below full scale in the mixer covers it.
- **Nothing failed.** There were no rate-limit or queue errors: at most three generations ran at once, and each finished in about one to one and a half minutes.

## The cancelled attempt (`_earlier_brief/`)

Flow "Gravity Well Music v1" `Cb07O5Y3CKANbv8GLpVA`, 2026-12-08, written to the **earlier** brief: fuzz guitar in the title, a male drone, a generic "battle" theme. The three full tracks there finished after the cancel and were charged, so they are included for listening, untouched. They are not candidates for the refined brief.

| File | Was | Generation | Credits | Measured |
|---|---|---|---|---|
| `earlier_title_a.mp3` | title_1: female chant led, 70 BPM, fuzz-guitar motif | `obpFJMArGKhaO03wvRPr` | 1,350 | −14.4 LUFS. **74.6 % below 80 Hz.** Fades out |
| `earlier_title_b.mp3` | title_2: male throat-hum and crystalline arpeggios, 80 BPM, fuzz guitar | `QeqlgTQfzRJAVysUT3b2` | 1,350 | −13.7 LUFS. **55.6 % below 80 Hz.** Fades out |
| `earlier_battle.mp3` | battle_1: EDM 145, fuzz riffs, wordless chant breakdown | `5Idn7yoOhuq5fB0wJMcH` | 2,250 | 144.3 BPM, −11.3 LUFS, 31.8 % below 80 Hz, bright at 2–6 kHz (−10.3 dB, second only to hollow_2). 1 clipped sample (+0.08 dBTP). Close to the Vanguard brief, so it is a possible third Vanguard option |

- **Also on that flow:**
  - the 30 s test `PVmPEkpofLyt1EUpYWSv` (450 credits; 60 % below 80 Hz, the measurement that prompted the lighter title)
  - its Scribe transcription `4fegiNpvd8WHWUV6TQc1` (165 credits, empty transcript)
  - three nodes that never ran (battle_2, hollow_1, hollow_2, no cost)

## Per-candidate record

Every generation used model `eleven_music_v2_5` and one take, on 2026-12-08, on flow `QWrfFjOMfSPZQXwUa5eR`. Lyrics are shown with line breaks as sent.

### Test: title, light, 30 s (not delivered)

- Node `9TlZPGdefPqZG0HQH11Q`, generation `cZKH9Zx4BxDzqLUjTJ8U`, music project `RvXrkOOpQ80Bzl7HqVyJ`. **450 credits.**
- **Settings:** `duration_seconds` 30, `lyrics_type` custom, `instrumental` false. The prompt is the same as title_1.
- **Lyrics:** `[Intro] (instrumental) / [Chant] Aaah... aaah... ooh... / Ooh... aaah... / [Hum] Mmm... mmm... mmm...`
- **Result:** −20.2 LUFS, 0.0 % below 80 Hz (against 60 % for the cancelled test), centroid 451 Hz against 125 Hz. That confirmed the low-end steer before the full titles were run.

### title_1: floating chant, 80 BPM

- Node `MHfAWPcnXxqSCMn3zrY1`, generation `AOdpvhkqfkfi8A2Npzoj`, music project `gFrx7ozofkN3lIVN0ye9`. **1,350 credits.**
- **Settings:** `duration_seconds` 90, `lyrics_type` custom, `instrumental` false.
- **Prompt:**
  > Ethereal, floating ambient electronica, calm but quietly alive at 80 BPM. A soft, breathy female voice sings a slow wordless chant and gentle humming, distant and reverberant, like a small desert-mystic choir heard from far away. Shimmering high pads, glassy crystalline synth arpeggios and soft bell tones drift over a light, steady pulse of muted plucks. Airy, luminous and weightless: the arrangement sits in the mid and high register with a thin, light low end. One continuous gentle mood with no climax, no ending and no fade-out. No heavy drums, no sub-bass, no deep drones, no electric guitar.
- **Lyrics:**
  ```
  [Intro]
  (instrumental)

  [Chant]
  Aaah... aaah... ooh...
  Ooh... aaah...

  [Hum]
  Mmm... mmm... mmm...

  [Chant]
  Aaah... ooh... aaah...

  [Hum]
  Mmm... mmm...
  ```
- **Measured:**
  - **Level:** −21.4 LUFS integrated, LRA 4.0 LU, true peak −5.7 dBTP.
  - **Tempo:** 80.2 BPM.
  - **Spectrum:** centroid 470 Hz. Bands relative to the whole file: <80 Hz −43.6 dB, 80–250 Hz −21.1 dB, 250 Hz–2 kHz −0.0 dB, 2–6 kHz −27.8 dB, >6 kHz −27.4 dB.
  - **Stereo:** L/R correlation 0.65.
  - **Shape:** even level from about 10 s; fades after about 84 s.

### title_2: crystalline pulse and hum, 92 BPM

- Node `cGWQqAJvk9VxUgyh3nqK`, generation `hLw7NXCyplml8ldud7bN`, music project `RexmUq9arqN2yMDNmIGp`. **1,350 credits.**
- **Settings:** `duration_seconds` 90, `lyrics_type` custom, `instrumental` false.
- **Prompt:**
  > Luminous, gently pulsing ambient electronica at 92 BPM, bright and hopeful, like floating in starlit space. Sparkling crystalline synth arpeggios lead in the high register over shimmering airy pads and soft glassy bells, with a light, steady pulse of soft hand percussion and quiet ticking shakers. A soft female voice hums a slow melody and a faint wordless choir of female voices chants from a distance, with an ancient desert-mystic colour. Light and clear, mid and high register, with only a soft warm bass note underneath. It holds one even mood throughout, with no climax, no ending and no fade-out. No heavy drums, no sub-bass, no deep drones, no electric guitar.
- **Lyrics:**
  ```
  [Intro]
  (instrumental)

  [Hum]
  Mmm... mmm... mmm...

  [Chant]
  Aaah... ooh...
  Ooh... aaah...

  [Hum]
  Mmm... mmm...
  ```
- **Measured:**
  - **Level:** −13.3 LUFS, LRA 5.4 LU, true peak −1.3 dBTP.
  - **Tempo:** 91.5 BPM.
  - **Spectrum:** centroid 389 Hz. Bands: <80 Hz −13.1 dB, 80–250 Hz −8.0 dB, 250 Hz–2 kHz −1.0 dB, 2–6 kHz −27.2 dB, >6 kHz −33.1 dB.
  - **Stereo:** L/R correlation 0.60.
  - **Shape:** the first ~6 s are quiet (−23 LUFS over the first 5 s); fades after about 85 s.

### vanguard_1: guitar featured, 148 BPM

- Node `FtJJMKyMDFSvLTrzkSay`, generation `bFdRJ0okpAzNBj92maHy`, music project `nkbaK8FQzcVOcey0K1Mm`. **2,250 credits.**
- **Settings:** `duration_seconds` 150, `lyrics_type` instrumental, `instrumental` true.
- **Prompt:**
  > Up-tempo heroic EDM at 148 BPM with the bright, emotional rush of a Japanese mecha-anime electronic soundtrack. Raw, overdriven, fuzzed garage-blues electric guitar riffs are a featured lead voice, trading punchy, swaggering phrases with soaring heroic synth leads, over crystalline trance arpeggios, driving four-on-the-floor electronic drums with crisp hi-hats and a pumping sidechained synth bass. Energetic intro, a rising build, a big drop where the fuzz riff and the synth lead play together, a short breakdown of shimmering arpeggios, a second build and a bigger final drop that stays at full energy to the end. Luminous, propulsive and triumphant; bright and punchy, not dark or muddy. No vocals.
- **Measured:**
  - **Level:** −12.0 LUFS, LRA 3.0 LU, true peak −0.28 dBTP.
  - **Tempo:** 148.0 BPM.
  - **Spectrum:** centroid 568 Hz. Bands: <80 Hz −3.3 dB, 80–250 Hz −4.9 dB, 250 Hz–2 kHz −8.7 dB, 2–6 kHz −12.9 dB, >6 kHz −16.2 dB.
  - **Stereo:** L/R correlation 0.78.
  - **Shape:** breakdown at about 80–90 s; fades after about 143 s.

### vanguard_2: synth-led, light guitar, 142 BPM

- Node `KPIWtLDCbJjvVYo6d8J9`, generation `72VaaYnEn6d2f4KVdTip`, music project `gRDuc3GDvvH1tGSAzF7E`. **2,250 credits.**
- **Settings:** `duration_seconds` 150, `lyrics_type` instrumental, `instrumental` true.
- **Prompt:**
  > Up-tempo melodic trance EDM at 142 BPM with the soaring, luminous feel of a Japanese mecha-anime electronic soundtrack. Heroic supersaw synth leads and glittering crystalline arpeggios carry the melody over driving electronic drums with rolling off-beat hi-hats and a pumping sidechained synth bass. Raw, fuzzed garage-blues guitar appears only as light accents: short gritty stabs and a brief riff at each drop, sitting behind the synths. Risers and snare rolls build into euphoric drops, with an airy mid-track breakdown of pads and arpeggios before a final soaring drop that stays at full energy to the end. Hopeful, propulsive and bright, clear rather than bass-heavy. No vocals.
- **Measured:**
  - **Level:** −12.2 LUFS, LRA 8.1 LU, true peak +0.08 dBTP with 1 clipped sample.
  - **Tempo:** 142.2 BPM.
  - **Spectrum:** centroid 596 Hz. Bands: <80 Hz −3.0 dB, 80–250 Hz −5.7 dB, 250 Hz–2 kHz −8.1 dB, 2–6 kHz −13.1 dB, >6 kHz −15.8 dB.
  - **Stereo:** L/R correlation 0.80.
  - **Shape:** long breakdown at about 95–120 s (down to −23 LUFS); abrupt ending in the last 0.5 s.

### hollow_1: driving industrial, chant breakdown, 140 BPM

- Node `jHWWST3HVSL7YshszWan`, generation `qCUBtEcn4Uj0MEgOHUAL`, music project `LSfXZGIh2Nu6npqMI4BR`. **1,800 credits.**
- **Settings:** `duration_seconds` 120, `lyrics_type` custom, `instrumental` false.
- **Prompt:**
  > Dark, menacing industrial EDM at 140 BPM in a minor key, built on dread. Hard industrial-tinged electronic drums with a pounding four-on-the-floor kick, harsh metallic snares and clanking percussion; a detuned, growling, distorted synth bass with a snarling mid-range bite; and a hint of down-tuned guitar chugs locked to the kick in the heaviest sections. A dark wordless chant of low male voices rises in the breakdown, over unsettling dissonant drones, eerie detuned bells and reversed textures. Creeping, ominous tension that never stops driving: brooding intro, tense build, pounding drop, a menacing chant breakdown, then a heavier final drop. Electronic first, with an infernal edge; not a metal song. No sung words.
- **Lyrics:**
  ```
  [Intro]
  (instrumental)

  [Build]
  (instrumental)

  [Drop]
  (instrumental)

  [Breakdown]
  Ohhh... ohhh... ohhh...
  Ommm... ohhh...

  [Drop]
  (instrumental)
  ```
- **Measured:**
  - **Level:** −14.7 LUFS, LRA 8.0 LU, true peak −0.47 dBTP.
  - **Tempo:** 140.3 BPM.
  - **Spectrum:** centroid 482 Hz. Bands: <80 Hz −2.7 dB, 80–250 Hz −6.0 dB, 250 Hz–2 kHz −8.3 dB, 2–6 kHz −13.0 dB, >6 kHz −18.0 dB.
  - **Stereo:** L/R correlation 0.74.
  - **Shape, in 5 s steps:**
    - 0–25 s: intro, about −16 LUFS
    - 25–45 s: quieter section, about −19
    - 45–70 s: drop, about −13.5
    - 70–80 s: breakdown, about −18
    - 95–110 s: final drop, about −11
    - after about 112 s: fade

### hollow_2: half-time dread, chant throughout, 140 BPM

- Node `1hPawmtloy9N7cf4YyRk`, generation `xe3m6tOFIETjLsqXc6XZ`, music project `fx05BctYToLDd4yVKLoD`. **1,800 credits.**
- **Settings:** `duration_seconds` 120, `lyrics_type` custom, `instrumental` false.
- **Prompt:**
  > Ominous, slow-burning dark electronic track at 140 BPM with a heavy half-time groove, thick with dread. Sparse, crushing industrial drum hits with metallic echoes, a detuned, distorted synth bass that growls and snarls in the mid-range, dissonant minor-second synth stabs and creeping chromatic lines, and short down-tuned guitar chugs as accents. A dark wordless ritual chant of low voices, with a ghostly female wail high above, hovers through the whole track. Tension creeps and tightens, breaking into a driving double-time section in the second half before sinking back into the half-time menace. Infernal and unsettling but still electronic dance music, not metal. No sung words.
- **Lyrics:**
  ```
  [Intro]
  Ommm... ommm...

  [Verse]
  Ohhh... ohhh...
  Aaah... ohhh...

  [Double-time]
  (instrumental)

  [Outro]
  Ommm... ohhh...
  ```
- **Measured:**
  - **Level:** −12.0 LUFS, LRA 7.7 LU, true peak −0.09 dBTP.
  - **Tempo:** 140.3 BPM. The half-time feel can't be confirmed by measurement.
  - **Spectrum:** centroid 758 Hz. Bands: <80 Hz −4.1 dB, 80–250 Hz −5.7 dB, 250 Hz–2 kHz −6.4 dB, 2–6 kHz −10.1 dB, >6 kHz −17.2 dB.
  - **Stereo:** L/R correlation 0.42, the widest of the six; side/mid −3.9 dB.
  - **Shape:** a steady climb from −16 to −9.4 LUFS over 0–110 s; fades after about 111 s.

No artist, band, game, film or composer names were used in any prompt.

## James's picks and what's in the game (2026-12-08)

James's verdict: he likes **vanguard_2**, **earlier_battle** and **hollow_2**, and rejected the rest. The title takes were "way off": the title needs to be slower, more haunting and far less positive. He also found every track short on tonal character and a memorable hook, and heard no octave fuzz or chanting in any of them, so those prompt lines did nothing.

The picks are in `apps/game-web/public/assets/audio/music/`. Each was cut 0.5 s after its loop end, since nothing later is played, and re-encoded at 160 kbps, 48 kHz with Blender's FFmpeg. Decoded lengths match the cut exactly.

| In game | Source | Loop (s) | Trim |
|---|---|---|---|
| `vanguard_theme.mp3` | `vanguard/vanguard_2.mp3` | 16.974–139.511 (`loops.json`) | 0.626 |
| `hollow_theme.mp3` | `hollow/hollow_2.mp3` | 56.733–104.736 (`loops.json`) | 0.666 |
| `battle_theme.mp3` | `_earlier_brief/earlier_battle.mp3` | 42.900–122.353, 48 bars at 145 BPM (measured for the game; not in `loops.json`) | 0.626 |

The trims bring each track's gated RMS from about −14 dB to −18 dB before the music bus. In a match, round 1 plays the first fighter's theme, round 2 the second fighter's, and the deciding round the battle theme (`soundLibrary.ts` `roundMusicTrack`). The title and menus have no music yet.
