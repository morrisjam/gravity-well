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

## Title round 2: composition plan (2026-12-08), stopped before generating

**Nothing was generated and no credits were spent.** The brief was to test ElevenLabs Music's section-by-section control
(a composition plan) on two title takes, and to stop rather than fall back to plain prompts if that route was missing.
It is missing from the MCP tools in this session, so the round stopped.

- **What the tool offers:** `creative_get_model_schema` for `eleven_music_v2_5` (and v2 and v1) lists only `duration_seconds`,
  `lyrics_type`, `instrumental` and `lyrics`, plus input ports `prompt`, `lyrics`, `audio` and `voice`. The model guide is the
  generic "1–3 sentences" music guide and mentions no sections. No app in `creative_search_apps` exposes sections either.
  Round one had already noted "no composition-plan input in this tool" (Summary table above).
- **The probe:** a free `creative_add_flow_node` call with a `composition_plan` in `model_parameters` was refused:
  "Unknown parameter(s) for model 'eleven_music_v2_5': composition_plan. Valid parameters: audio, duration_seconds,
  instrumental, lyrics, lyrics_type." The node was not created. The flow made for this round,
  "Gravity Well Music – title round 2 (composition plan)" `JwnXYDjzs6he9aDj4LdA`, is empty.
- **Credits:** 23,269 of 90,000 used before and after (`account_get_usage`).
- **Logged with ElevenLabs:** the missing capability was recorded through the server's `get_more_tools`.

**Where section control does exist** (ElevenLabs docs, read by a web-fetch helper on 2026-12-08; not verified here):

- **API:** `POST /v1/music` takes a `composition_plan` instead of a prompt. For `music_v2`/`music_v2_5` the plan is a list of
  up to 30 `chunks`, each with `text`, `duration_ms` (3,000–120,000), `positive_styles`, `negative_styles` and
  `context_adherence`. Section durations are "always enforced" for v2 and v2.5. The older `music_v1` plan uses `sections`
  with global and local styles; v1 is due to be removed on 31 January 2027.
  (https://elevenlabs.io/docs/eleven-api/guides/how-to/music/composition-plans)
- **Web app (elevenlabs.io/app/music):** the docs describe editing lyrics, adding or removing sections, setting section
  durations and per-section include and exclude styles, then pressing Generate. No API key is needed in the browser.
  (https://elevenlabs.io/docs/eleven-creative/products/music)
- **Also API-only:** inpainting (keep a time range of a stored song and regenerate the rest) and a documented loop
  technique with a short `[Glue]` chunk. "Audio Reference" in the web app takes up to about 30 s of audio but "does not
  copy or remix the uploaded audio", so it cannot carry a hummed hook.

**The plan as drafted, ready for the web-app section editor or the API.** It is 96 s at 60 BPM (4 s bars), so every
section boundary falls on a bar line. The intended loop is 12–84 s (18 bars). The 12 s run-out repeats the hook only
so the loop end isn't in a fade. Cost at 15 credits per second: 1,440 per take, 2,880 for both.

- **Global include, both takes:** slow haunting dark ambient score; 60 BPM, slow free-floating pulse; D minor, modal and
  unresolved; ominous, vast, lonely, cosmic; one recurring hook of five slow falling notes, A, G, F, E, then a drop down
  to B flat, held and left unresolved.
- **Global exclude, both takes:** drums; EDM beat; major key; uplifting chord changes; bright arpeggios; heroic brass;
  booming sub-bass; fade-out; sung words.

Take A, voice-led:

| Section | Length | Include | Exclude | Lines |
|---|---|---|---|---|
| Intro | 12 s | soft deep sustained drone, round and quiet; one distant slow tolling bell; faint glass harmonica shimmer; solo bowed cello hints the first three notes of the hook, very quiet | vocals; drums | none |
| Hook | 24 s | breathy wordless solo female voice, close with long reverb, sings the hook twice; solo bowed cello answers each phrase from below; drone and glass shimmer continue; bell tolls once every two bars | choir; drums; major key | `Ah... ah... ah... ah... ooh...` ×2 |
| Chant | 24 s | low male choir, wordless ritual chant in unison and open fifths, clearly audible as the lead; cello plays the hook in its low register beneath; drone and bell continue | female voice; drums; major key | `Ommm... ommm... ommm... ommm... ohhh...` ×2 |
| Hook return | 24 s | female voice sings the hook an octave higher, more distant; male choir hums softly beneath; cello doubles the hook; glass shimmer; same steady level as the Hook | crescendo; drums; heroic brass | `Ah... ah... ah... ah... ooh...` ×2 |
| Run-out | 12 s | exactly as the Hook section, same level, still playing at the last second | fade-out; ending; slowing down; silence | `Ah... ah... ah... ah... ooh...` |

Take B, instrument-led: the same sections, lengths and global styles, with these changes.

| Section | Include | Lines |
|---|---|---|
| Intro | drone; tolling bell; a bowed steel plate swelling slowly; glass shimmer | none |
| Hook | solo bowed cello, close and expressive, plays the hook twice; bowed metal rings beneath; a breathy female voice holds a soft distant "ooh" far behind, as texture only | `Ooh...` |
| Chant | low male choir chants as the lead, clearly audible; bowed metal plays the hook as a ghostly echo; cello holds a low drone | `Ommm... ommm... ommm... ommm... ohhh...` ×2 |
| Hook return | bowed crystal carries the hook an octave higher; cello answers below; voice and choir as a soft pad; same steady level | `Ooh... ahh...` |
| Run-out | the cello hook again as in the Hook section, same level, still playing at the last second | none |

## Round 2 (API, composition plans), 2026-12-08

Five new takes made with the ElevenLabs Music HTTP API directly. The MCP tools have no composition-plan input (see "Title round 2"
above), but the API does. The takes are:

- **title_a** and **title_b:** the two drafted title plans above.
- **vanguard_v2**, **battle_v2** and **hollow_v2:** one variation each of the three tracks in the game. Each plan adds a stated hook, one
  section where the signature texture leads, and steady sections to loop.

Nothing is wired into the game, and nothing was committed. **Nobody has listened to these files.** Every judgement below is a
measurement, and measurement cannot say whether a hook is memorable, or whether the fuzz guitar and the chant can actually be heard
(see "What measurement can't tell").

### Summary

| | |
|---|---|
| Tool | `POST https://api.elevenlabs.io/v1/music`, called with curl. The key was sent only as a header from `~/.config/gravity-well/elevenlabs.header`. It is not in any file, command line or log here. |
| Docs read | A web-fetch helper read these on 2026-12-08: the API reference pages `/docs/api-reference/music/compose`, `/create-composition-plan` and `/compose-detailed`; the capability page `/docs/capabilities/music`; the best-practices page; the composition-plans guide (`/docs/eleven-api/guides/how-to/music/composition-plans`); the models page. |
| Model | `music_v2_5`, as in round one. v2 and v2.5 take the `chunks` plan shape. The `sections` shape, with `positive_global_styles` and `respect_sections_durations`, is only for `music_v1`, which is deprecated and due to be removed on 31 January 2027. |
| Plan shape | `composition_plan.chunks[]`. Each chunk has `text` (a `[Section name]`, then lyric lines and `{directions}`), `duration_ms` (3,000–120,000), `positive_styles`, `negative_styles` and `context_adherence` (`high`). Per the docs, v2 and v2.5 always enforce durations. **The chunk shape has no global styles,** so the drafted global styles are repeated at the start of every chunk. ElevenLabs' own planner does the same with tempo and key (see below). |
| Free checks | **The plan endpoint `POST /v1/music/plan` is free** (docs: "does not cost any credits"), and the credit readings confirm it. I used it twice over: once to see how the planner writes v2.5 chunks, and once per take, sending each plan as `source_composition_plan`. All five plans came back HTTP 200 with the same text and durations. The only change was one style reworded ("ghostly echo" to "ghostly hint"), which I did not adopt. |
| Planner conventions adopted | Asked for a short piece with wordless female and male voices, the planner (`music_v2_5`) wrote wordless vocals as parenthesised syllables, one per line (`(ah)`, `(ahh...)`). It put the tempo and key first in every chunk and used about 9 short style phrases per chunk. The plans here follow that. Each hook phrase is one parenthesised line, for example `(ah... ah... ah... ah... ooh...)`. |
| Output | `output_format=mp3_48000_320` **was accepted on Starter**. It is MPEG-1 Layer III, 320 kbps CBR, 48 kHz, joint stereo, the highest MP3 the API lists. `sign_with_c2pa: true` was sent, and every file has an ID3v2.4 tag (16,927 bytes) holding a GEOB frame (the C2PA manifest) and a TSSE frame. **There is no gapless Info tag,** unlike round one's MCP files, so the decoded length includes one extra frame: 96.024 s for a 96 s request. The other parameters were left at their defaults: `store_for_inpainting` false, no `seed`. |
| Delivered | `round2/<name>.mp3`, **untouched API output**, byte-identical to the response body. `round2/_requests/<name>.json` holds the exact request bodies sent. `round2/loops.json` holds the loop points. `round2/_seams/` has 16 s seam clips (review aids only, re-encoded at 192 kbps): `<name>_seam.mp3` for the suggested loop, `<name>_alt_seam.mp3` for the alternative. |
| Calls | Five compose calls, one per take, made one at a time (Starter's music concurrency limit is 2). **All returned HTTP 200 on the first try, with no failures and no retries.** Each took 14–21 s. Title A went first alone, to check the format and the price before the other four. |
| Credits | **23,269 → 30,849 of 90,000: 7,580 for the round** (cap 9,500). That is **12.5 credits per second of music** through the API, against 15 through the MCP in round one. Title A, measured alone, cost 1,200 (23,269 → 24,469). The other four are inferred at 12.5 per second, and their sum matches the account exactly. The six plan-endpoint calls cost nothing. The reading was stable across two checks a minute apart. |
| Monthly minutes | This round is 10.1 minutes of music, so the month's total is about 28.6. Round one found two figures for Starter's monthly music cap, 17 minutes (Music Terms) and 33 (/music page). Nothing has been refused yet. |

No artist, composer, game, film or band names were used in any request. "Japanese mecha-anime electronic soundtrack"
describes a style, as in round one.

### The takes

| Take | File | song-id (response header) | Started (UTC) | Requested → decoded | Credits |
|---|---|---|---|---|---|
| title_a | `round2/title_a.mp3` | `xPCGf2D6wfo8FogSTCfO` | 22:24:25 | 96.000 → 96.024 s | 1,200 (measured alone) |
| title_b | `round2/title_b.mp3` | `bfk3xHafYdbrkUKb6bSW` | 22:26:45 | 96.000 → 96.024 s | 1,200 |
| vanguard_v2 | `round2/vanguard_v2.mp3` | `dg0KNqY1hpKmCyre8mrP` | 22:26:59 | 148.732 → 148.752 s | 1,859 |
| battle_v2 | `round2/battle_v2.mp3` | `V8tQH0Wouy22zXY0uzcv` | 22:27:18 | 145.655 → 145.680 s | 1,821 |
| hollow_v2 | `round2/hollow_v2.mp3` | `iSkKT7q3b91PfmaiMG8B` | 22:27:36 | 120.000 → 120.072 s | 1,500 |
| **Total** | | | | **606.4 s** | **7,580** |

The API returns no generation or history id, only the `song-id` header (and an `x-trace-id`). The songs were not stored for
inpainting, so these ids probably can't be used as `source_from` or `conditioning_ref` later. Set `store_for_inpainting: true` next time
if section-by-section repairs might be wanted. Its cost is unknown.

### Measurements

Measured as in round one: Blender 5.2 `aud` decoding, numpy, BS.1770 loudness, band powers relative to the whole file
(8,192-point FFT), and the fault scan (dropouts, DC offset, stuck samples). **No faults in any take.** Tempo is new this round: beats are tracked
through each take with dynamic programming around the planned tempo, then fitted per section.

| Take | Tempo (asked → measured) | Key (asked → chroma estimate) | Integrated loudness | LRA | Energy below 80 Hz | 2–6 kHz level | True peak | Fade |
|---|---|---|---|---|---|---|---|---|
| title_a | 60 → no pulse to measure | D minor → D-centred, third ambiguous (D minor 0.62, D major 0.61) | −14.9 LUFS | 15.2 LU | 42.3 % (−3.8 dB) | −25.6 dB | −0.24 dBTP | Yes: falls from about 82 s, 3 dB under its body level by 88 s; last 2 s at −56 LUFS |
| title_b | 60 → no pulse to measure | D minor → D and A, open fifths; third ambiguous (D major 0.71, D minor 0.58) | −16.6 LUFS | 13.6 LU | 9.7 % (−9.1 dB) | −26.5 dB | −0.05 dBTP | Yes: falls from about 85 s, 3 dB under by 87 s; last 2 s at −52 LUFS |
| vanguard_v2 | 142 → **141.97** (sections 141.90–142.35) | E♭ major → **G minor** (0.63, the same in every third) | −10.2 LUFS | 4.6 LU | 35.0 % (−4.7 dB) | −9.4 dB | +0.13 dBTP, 0 clipped | **None.** Full level to the last sample (−9.1 LUFS in the last second): a hard cut |
| battle_v2 | 145 → **145.00** | B♭ minor → A♭ minor (0.60) | −9.6 LUFS | 4.3 LU | 32.5 % (−5.2 dB) | −9.2 dB | **+0.55 dBTP, 26 clipped samples** | **None.** −8.5 LUFS in the last second: a hard cut |
| hollow_v2 | 140 → **140.00** | B♭ minor, flat second → unclear (A♭ minor 0.36) | −11.6 LUFS | **1.8 LU** | 49.5 % (−3.3 dB) | −15.7 dB | −0.37 dBTP | **None.** −11.3 LUFS in the last second: a hard cut |

**The kept round-one tracks, for comparison:**

| Track | Loudness | LRA | Energy below 80 Hz | 2–6 kHz level | Centroid |
|---|---|---|---|---|---|
| vanguard_2 | −12.2 LUFS | 8.1 LU | 50.5 % | −13.1 dB | 596 Hz |
| earlier_battle | −11.3 LUFS | 2.2 LU | 31.8 % | −10.3 dB | 785 Hz |
| hollow_2 | −12.0 LUFS | 7.7 LU | 39.5 % | −10.1 dB | 758 Hz |

**How the variations compare:**

- **vanguard_v2:** brighter, with 3.7 dB more at 2–6 kHz and a centroid of 988 Hz against 596. It is lighter below 80 Hz.
- **battle_v2:** about the same spectral balance as earlier_battle (1.1 dB brighter at 2–6 kHz, centroid 833 Hz against 785), but 1.7 dB louder. Its LRA is 4.3 LU against 2.2, because the breakdown dips deeper.
- **hollow_v2:** darker, 5.6 dB less at 2–6 kHz (centroid 354 Hz), and far steadier: an LRA of 1.8 LU against 7.7.
- **Loudness:** the match variations are 0.4–2 dB louder than the tracks in the game. That doesn't matter there, because the game trims each track before the music bus.
- **battle_v2 clips** (26 samples, +0.55 dBTP). Play it a dB or more below full scale.
- **The titles:** both are dark, with 2–6 kHz at about −26 dB, much like round one's titles. That suits "haunting, less positive".

**Per section.** Levels are LUFS. The band columns are dB relative to that section's own total power.

| Take | Section (planned s) | LUFS | Below 80 Hz | 250 Hz–2 kHz | 2–6 kHz | Centroid |
|---|---|---|---|---|---|---|
| title_a | Intro 0–12 | −32.3 | 0.1 % | −8.4 | −44.6 | 164 Hz |
| | Hook 12–36 | −19.8 | 0.0 % | −0.7 | −28.1 | 428 Hz |
| | Chant 36–60 | −14.7 | **52.8 %** | −5.1 | −22.9 | 247 Hz |
| | Hook Return 60–84 | −12.8 | 42.4 % | −3.7 | −28.7 | 290 Hz |
| | Run-out 84–96 | −23.2 | 26.2 % | −1.5 | −25.3 | 355 Hz |
| title_b | Intro 0–12 | −28.7 | 0.0 % | −7.8 | −46.3 | 183 Hz |
| | Hook 12–36 | −17.2 | 0.0 % | −3.4 | −41.1 | 227 Hz |
| | Chant 36–60 | −16.7 | 9.3 % | −2.7 | −27.0 | 264 Hz |
| | Hook Return 60–84 | −16.1 | 23.4 % | −3.7 | −24.2 | 275 Hz |
| | Run-out 84–96 | −24.2 | 15.4 % | −6.0 | −24.2 | 219 Hz |
| vanguard_v2 | Intro 0–13.5 | −11.3 | 38.4 % | −9.1 | −13.8 | 569 Hz |
| | Drop A 13.5–40.6 | −9.3 | 34.7 % | −8.6 | −9.0 | 1,084 Hz |
| | **Fuzz Riff** 40.6–67.6 | −11.0 | 31.5 % | −8.0 | −8.7 | 1,057 Hz |
| | Breakdown 67.6–81.1 | −9.1 | 34.5 % | −8.7 | −9.0 | 1,095 Hz |
| | Drop B 81.1–121.7 | −9.2 | 33.3 % | −8.5 | −8.7 | 1,139 Hz |
| | Run-out 121.7–148.7 | −12.8 | 34.8 % | −8.1 | −10.8 | 574 Hz |
| battle_v2 | Intro 0–13.2 | −12.2 | 41.0 % | −10.4 | −14.2 | 517 Hz |
| | **Trade** 13.2–39.7 | −9.8 | 31.8 % | −8.3 | −10.6 | 674 Hz |
| | Breakdown 39.7–53.0 | −15.1 | **0.1 %** | −0.9 | −12.6 | 1,227 Hz |
| | Build 53.0–66.2 | −9.7 | 31.4 % | −8.2 | −10.7 | 716 Hz |
| | Unison Drop 66.2–92.7 | −9.7 | 31.8 % | −8.4 | −10.7 | 698 Hz |
| | **Trade Again** 92.7–119.2 | −8.3 | 27.3 % | −7.9 | −7.2 | 1,075 Hz |
| | Run-out 119.2–145.7 | −8.4 | 29.5 % | −8.4 | −7.9 | 988 Hz |
| hollow_v2 | Intro 0–13.7 | −12.5 | 50.9 % | −10.3 | −20.1 | 177 Hz |
| | Groove 13.7–41.1 | −12.2 | 49.0 % | −10.1 | −15.8 | 342 Hz |
| | **Chant** 41.1–68.6 | −11.0 | 43.2 % | **−7.3** | −14.6 | 419 Hz |
| | Groove Return 68.6–96.0 | −11.0 | 43.6 % | −6.9 | −15.5 | 426 Hz |
| | Run-out 96.0–120.0 | −11.8 | 47.9 % | −9.4 | −15.9 | 294 Hz |

### What the section control did and didn't do

**It did:**

- **It kept to the section timing.** In the three match tracks, each section's first tracked downbeat falls 1–17 ms from its
  planned start. Two exceptions: vanguard's Fuzz Riff and Run-out are 120 ms off, and the intros are a beat in. The beat grid
  restarts at chunk boundaries, as vanguard's Run-out shows: it shifts half a beat against Drop B. So each chunk seems to be rendered
  on its own grid, placed at its planned time.
- **Many sections change where the plan says.** A texture-novelty measure (a checkerboard kernel over 4 s, peaks above the take's
  90th percentile) peaks within 0.7 s of 13 of the 23 planned boundaries:
  - title_a: all four;
  - vanguard_v2: Drop A, Fuzz Riff and Run-out;
  - battle_v2: Trade, Breakdown, Build and Trade Again;
  - hollow_v2: Chant (at −0.01 s, the strongest peak in the take). Its Groove and Run-out peak 1.3 s and 1.8 s off;
  - title_b: Hook only.
- **The tempos are exact:** 141.97, 145.00 and 140.00 BPM. Round one's autocorrelation method reads these same takes as 142.23,
  144.76 and 140.3, so its figures for the kept tracks (142.2, 144.3, 140.3) are good only to a few tenths.
- **The match tracks no longer fade.** All three play at full level to the last sample. In round one, every take faded or wound down.
  The 16-bar run-out did its job of keeping any ending well after the loop end.
- **Hollow is steady:** an LRA of 1.8 LU against hollow_2's 7.7 LU crescendo. "Steady intensity in repeating 16-bar sections"
  plus a negative `crescendo` worked, as round one suggested.
- **The planned dips happened in battle_v2.** Its Breakdown is 5 dB down, with practically nothing below 80 Hz, so the kick and bass drop out as asked.
- **320 kbps output and a C2PA manifest,** both on Starter.

**It didn't:**

- **The titles still fade.** Despite `fade-out`, `ending`, `slowing down`, `silence` and `final chord` as negatives, and a run-out
  restating the hook, both titles wind down from about 82–85 s into a decaying last phrase. A 12 s run-out is too short. The
  model seems to treat the final chunk as an ending in this ambient style, and not in the EDM tracks.
- **title_a crescendos.** "Same steady level" and a negative `crescendo` didn't stop it: Hook −19.8, Chant −14.7, Hook Return −12.8
  LUFS, with an LRA of 15.2 LU. The **Chant brought in heavy low end** (52.8 % below 80 Hz, from 0.0 % in the Hook) despite the global
  negative `booming sub-bass`.
- **title_b shows almost no change** at three of its four planned boundaries. Its level jumps around: for example, a near-silence
  at 35–40 s (−30.8 LUFS) across the Hook-to-Chant change, then −12.5 at 40–45 s. That suggests phrases separated by near-silence.
- **The keys weren't followed.** vanguard_v2 came out in **G minor** where E♭ major was asked, battle_v2 in A♭ minor where B♭ minor was asked, and
  hollow_v2 is unclear. The titles centre on D, but the chroma can't tell major from minor.
- **vanguard_v2's sections didn't take the shapes asked.** Its Breakdown (67.6–81.1 s) is as loud as the drops, while dips of 4–6 dB
  appear at the start of the **Fuzz Riff** (40–50 s) and of the **Run-out** (120–130 s) instead. So the Run-out did not come out "the same as
  the first drop", and the planned loop (Drop A to Run-out) doesn't match at its seam.

### What measurement can't tell

**I cannot tell from these numbers whether any hook is memorable or even present, or whether the fuzz guitar and the chant can be heard.**
The spectra give only indirect hints:

- **vanguard_v2 Fuzz Riff:** something changes at 40.6 s (a novelty peak at +0.06 s, and the first ~8 s are 4–5 dB quieter). But the section
  is spectrally almost identical to the drops (2–6 kHz −8.7 against −9.0 dB). Across the whole take, vanguard_v2 is 3.7 dB brighter at 2–6 kHz
  than vanguard_2. That fits more guitar or lead in the upper mids, and it equally fits a brighter mix.
- **battle_v2:** the Breakdown has the shape of pads and a voice (no low end, 250 Hz–2 kHz dominant), but a voice can't be confirmed.
  Trade Again is the brightest section (2–6 kHz −7.2 dB, centroid 1,075 Hz). The Trade and Unison sections are spectrally alike.
- **hollow_v2 Chant:** 250 Hz–2 kHz rises 2.8 dB above the Groove, and the centroid moves from 342 to 419 Hz. The rise stays through
  Groove Return, where the chant was asked to answer underneath, and falls back in the Run-out, which was asked to have no vocals.
  Low male voices sit in that band, but so do many synths.
- **title_a Chant:** the jump below 80 Hz is more than low male voices alone would give, so a drone or sub tone probably came with them.
- **Wordless vocals in general:** unverified, as in round one.

James's ear is the test for all of it.

### Loops

Same intended use as round one: play from 0, then loop between `loop_start` and `loop_end` (Web Audio `loopStart`/`loopEnd`).
All points are in `round2/loops.json`.

**What changed from round one:** each loop now starts and ends **on a downbeat**, and in the match tracks it holds **a whole number of
4-bar phrases**, with both ends at the same place in the phrase.

- **Bars:** beats are tracked through the take. Each section's downbeats are counted from the tracked beat at its planned start.
- **Candidates:** pairs of bar lines, scored like round one on texture match, rhythm match, waveform match and level match.
  Level steps and clicks now weigh more.
- **Refining:** the best 12 are refined (length ±40 ms by rhythm, then ±3 ms by waveform). The seam is slid at most ±20 ms so
  it stays on the bar.
- **Fade:** the loop must end before the take leaves 3 dB of its body level.
- **Titles:** they have no measurable pulse, so the bars are the planned 4 s ones.
- **The planned loop** (section 2's start to the run-out's start) is always measured. It is suggested only when it scores within 0.1 of
  the best found. **It never did**, so it is the alternative everywhere.

| Take | Suggested loop (s) | Length | Spans | Texture | Rhythm (one-bar range in the take) | Waveform | Click | Level before end → after start | Alternative (planned) |
|---|---|---|---|---|---|---|---|---|---|
| title_a | 35.984 → 83.963 | 47.979 s, 12 bars | Chant start → Run-out start (Chant and Hook Return) | 0.35 | n/a | 0.11 | 0.01 | −13.7 → −13.7 | 11.983 → 83.970 s, 18 bars: 7 dB step (−13.7 → −20.8) |
| title_b | 23.989 → 75.961 | 51.972 s, 13 bars | Hook bar 4 → Hook Return bar 5 | 0.49 | n/a | 0.87 | 0.00 | −18.2 → −13.2 (the original rises the same way at 76 s: −13.3) | 12.011 → 84.036 s, 18 bars: texture −0.29 |
| vanguard_v2 | 15.214 → 103.102 | 87.889 s, 52 bars (207.95 beats) | Drop A bar 2 → Drop B bar 14 (all of Fuzz Riff and Breakdown) | 0.74 | 0.55 (0.48–0.87) | 0.62 | 0.18 | −9.4 → −9.1 | 13.545 → 121.822 s, 64 bars: texture −0.25 (the Run-out opens with a dip) |
| battle_v2 | 33.117 → 125.808 | 92.691 s, 56 bars (224.00 beats) | Trade bar 13 → Run-out bar 5 (everything else) | 0.40 | 0.48 (0.29–0.79) | 0.42 | 0.10 | −8.4 → −9.6 | 13.268 → 119.204 s, 64 bars: texture 0.05, click 0.71 |
| hollow_v2 | 18.879 → 114.879 | 96.000 s, 56 bars (224.00 beats) | Groove bar 4 → Run-out bar 12 | 0.82 | 0.83 (0.49–0.68) | 0.60 | 0.16 | −12.4 → −11.9 | 13.737 → 96.031 s, 48 bars: rhythm 0.18 |

- **How strong the seams are:** hollow_v2 and vanguard_v2 match well on every measure. battle_v2 is good on rhythm and waveform, with a
  moderate texture match. **No seam scores near a click** (all under 0.2, where 1.0 is the 99th percentile of the take's own sample-to-sample change).
- **The title loops are the weak ones.** Both titles are through-composed, with large level changes:
  - **title_a's loop** omits the quieter first Hook.
  - **title_b's loop** steps up 5 dB at the join, the same rise the original makes at that point.
  - **If a title seam sounds wrong,** a short crossfade in the engine would hide it.
- **Timeline caveat:** with no gapless tag, every decoder should include the same extra frame, so the round-one caveat about
  WebKit ignoring the tag shouldn't apply. Decoders that skip the 529-sample MP3 decoder delay would shift points by 11 ms. That is untested.

### Next time

- **Titles:** make the run-out at least 24 s, or put the run-out's level as positive styles ("soft, quiet, intimate level") in every chunk.
  Add `sub-bass` and `deep drone` to the Chant chunk's own negatives. The global negative alone did not hold.
- **Keys:** naming a key didn't hold for vanguard (it came out G minor). If key matters, add "major key" to the positives and "minor key" to the
  negatives of every chunk, and check one short take first.
- **Repairs:** set `store_for_inpainting: true`, so a good take with one wrong section can be repaired by regenerating that section
  (`source_from` with the song id) instead of paying for the whole track again.
- **Ending:** the match tracks end with a hard cut at full level. That is fine for looping, but a take played to its end would need a
  short fade added in the engine.

### Per-take request bodies

Each body was sent as `POST https://api.elevenlabs.io/v1/music?output_format=mp3_48000_320`, with `Content-Type: application/json` and the
`xi-api-key` header. The exact bytes sent are in `round2/_requests/<name>.json`. Below they are reformatted with one chunk per line;
the content is identical (checked by parsing both).

**title_a** (voice-led; song-id `xPCGf2D6wfo8FogSTCfO`, 1,200 credits)

```json
{"composition_plan": {"chunks": [
  {"text": "[Intro]", "duration_ms": 12000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "soft deep sustained drone, round and quiet", "one distant slow tolling bell", "faint glass harmonica shimmer", "solo bowed cello hints the first three notes of the hook, A, G, F, very quiet"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "vocals"], "context_adherence": "high"},
  {"text": "[Hook]\n(ah... ah... ah... ah... ooh...)\n(ah... ah... ah... ah... ooh...)", "duration_ms": 24000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "breathy wordless solo female voice, close, with long reverb", "the voice sings the five-note falling hook twice", "solo bowed cello answers each phrase from below", "drone and glass shimmer continue", "the bell tolls once every two bars"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "choir"], "context_adherence": "high"},
  {"text": "[Chant]\n(ommm... ommm... ommm... ommm... ohhh...)\n(ommm... ommm... ommm... ommm... ohhh...)", "duration_ms": 24000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "low male choir, wordless ritual chant in unison and open fifths", "the male chant is the lead, clearly audible and upfront", "the chant follows the five-note falling hook", "cello plays the hook in its low register beneath", "drone and bell continue"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "female voice"], "context_adherence": "high"},
  {"text": "[Hook Return]\n(ah... ah... ah... ah... ooh...)\n(ah... ah... ah... ah... ooh...)", "duration_ms": 24000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "breathy wordless solo female voice sings the hook an octave higher, more distant", "low male choir hums softly beneath", "bowed cello doubles the hook", "glass harmonica shimmer", "same steady level as the first hook section"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "crescendo"], "context_adherence": "high"},
  {"text": "[Run-out]\n(ah... ah... ah... ah... ooh...)", "duration_ms": 12000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "breathy wordless solo female voice, close, with long reverb, sings the hook", "solo bowed cello answers from below", "drone and glass shimmer continue", "same level as the hook section, still playing at the last second"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "ending", "slowing down", "silence", "final chord"], "context_adherence": "high"}
]}, "model_id": "music_v2_5", "sign_with_c2pa": true}
```

**title_b** (cello and bowed metal; song-id `bfk3xHafYdbrkUKb6bSW`, 1,200 credits)

```json
{"composition_plan": {"chunks": [
  {"text": "[Intro]", "duration_ms": 12000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "soft deep sustained drone, round and quiet", "one distant slow tolling bell", "a bowed steel plate swelling slowly", "faint glass harmonica shimmer"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "vocals"], "context_adherence": "high"},
  {"text": "[Hook]\n(ooh...)", "duration_ms": 24000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "solo bowed cello, close and expressive, plays the five-note falling hook twice", "bowed metal rings beneath", "a breathy female voice holds one soft distant ooh far behind, as texture only", "drone continues"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "choir"], "context_adherence": "high"},
  {"text": "[Chant]\n(ommm... ommm... ommm... ommm... ohhh...)\n(ommm... ommm... ommm... ommm... ohhh...)", "duration_ms": 24000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "low male choir, wordless ritual chant in unison and open fifths", "the male chant is the lead, clearly audible and upfront", "bowed metal plays the hook as a ghostly echo", "the cello holds a low drone"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "female voice"], "context_adherence": "high"},
  {"text": "[Hook Return]\n(ooh... ahh...)", "duration_ms": 24000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "bowed crystal glass carries the hook an octave higher", "solo bowed cello answers below", "female voice and male choir as a soft distant pad", "same steady level as the first hook section"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "crescendo"], "context_adherence": "high"},
  {"text": "[Run-out]", "duration_ms": 12000, "positive_styles": ["60 BPM", "D minor", "slow haunting dark ambient score", "slow free-floating pulse", "modal and unresolved", "ominous, vast, lonely and cosmic", "mournful and desolate", "one recurring hook of five slow falling notes: A, G, F, E, then a drop down to B-flat, held and left unresolved", "solo bowed cello, close and expressive, plays the five-note falling hook again", "bowed metal rings beneath", "drone continues", "same level as the hook section, still playing at the last second"], "negative_styles": ["drums", "EDM beat", "major key", "uplifting chord changes", "hopeful", "bright arpeggios", "heroic brass", "booming sub-bass", "fade-out", "ending", "slowing down", "silence", "final chord"], "context_adherence": "high"}
]}, "model_id": "music_v2_5", "sign_with_c2pa": true}
```

**vanguard_v2** (song-id `dg0KNqY1hpKmCyre8mrP`, 1,859 credits)

```json
{"composition_plan": {"chunks": [
  {"text": "[Intro]", "duration_ms": 13521, "positive_styles": ["142 BPM", "E-flat major", "up-tempo melodic trance EDM", "soaring, luminous Japanese mecha-anime electronic soundtrack feel", "driving electronic drums with rolling off-beat hi-hats", "pumping sidechained synth bass", "glittering crystalline arpeggios", "hopeful, propulsive and bright, clear rather than bass-heavy", "one catchy hook: a short rising five-note motif, B-flat, E-flat, F, G, then up to a long high B-flat", "a bright detuned supersaw lead with a fast portamento glide plays the hook, stated right away, twice", "arpeggios and filtered drums building", "rising energy"], "negative_styles": ["vocals", "choir", "muddy boomy low end", "fade-out"], "context_adherence": "high"},
  {"text": "[Drop A]", "duration_ms": 27042, "positive_styles": ["142 BPM", "E-flat major", "up-tempo melodic trance EDM", "soaring, luminous Japanese mecha-anime electronic soundtrack feel", "driving electronic drums with rolling off-beat hi-hats", "pumping sidechained synth bass", "glittering crystalline arpeggios", "hopeful, propulsive and bright, clear rather than bass-heavy", "one catchy hook: a short rising five-note motif, B-flat, E-flat, F, G, then up to a long high B-flat", "full-energy euphoric drop", "a bright detuned supersaw lead with a fast portamento glide plays the hook again and again", "big four-on-the-floor kick", "arpeggios sparkle around the hook"], "negative_styles": ["vocals", "choir", "muddy boomy low end", "fade-out"], "context_adherence": "high"},
  {"text": "[Fuzz Riff]\n{octave-fuzz guitar riff}", "duration_ms": 27043, "positive_styles": ["142 BPM", "E-flat major", "up-tempo melodic trance EDM", "soaring, luminous Japanese mecha-anime electronic soundtrack feel", "driving electronic drums with rolling off-beat hi-hats", "pumping sidechained synth bass", "glittering crystalline arpeggios", "hopeful, propulsive and bright, clear rather than bass-heavy", "one catchy hook: a short rising five-note motif, B-flat, E-flat, F, G, then up to a long high B-flat", "raw, overdriven octave-fuzz garage guitar riff leads, loud and upfront", "the fuzz guitar plays the five-note hook as a swaggering riff", "gritty octave-up fuzz tone with garage-blues attitude", "synths step back to pads", "drums and pumping bass keep full energy"], "negative_styles": ["vocals", "choir", "muddy boomy low end", "fade-out", "supersaw lead", "clean guitar", "metal"], "context_adherence": "high"},
  {"text": "[Breakdown]", "duration_ms": 13521, "positive_styles": ["142 BPM", "E-flat major", "up-tempo melodic trance EDM", "soaring, luminous Japanese mecha-anime electronic soundtrack feel", "driving electronic drums with rolling off-beat hi-hats", "pumping sidechained synth bass", "glittering crystalline arpeggios", "hopeful, propulsive and bright, clear rather than bass-heavy", "one catchy hook: a short rising five-note motif, B-flat, E-flat, F, G, then up to a long high B-flat", "airy breakdown of pads and arpeggios", "the hook on a soft glassy bell synth", "kick drops out, snare roll and riser build at the end"], "negative_styles": ["vocals", "choir", "muddy boomy low end", "fade-out", "silence"], "context_adherence": "high"},
  {"text": "[Drop B]", "duration_ms": 40563, "positive_styles": ["142 BPM", "E-flat major", "up-tempo melodic trance EDM", "soaring, luminous Japanese mecha-anime electronic soundtrack feel", "driving electronic drums with rolling off-beat hi-hats", "pumping sidechained synth bass", "glittering crystalline arpeggios", "hopeful, propulsive and bright, clear rather than bass-heavy", "one catchy hook: a short rising five-note motif, B-flat, E-flat, F, G, then up to a long high B-flat", "biggest drop, full energy, triumphant", "the octave-fuzz guitar and the supersaw lead play the hook together in octaves", "crisp drums and pumping bass"], "negative_styles": ["vocals", "choir", "muddy boomy low end", "fade-out"], "context_adherence": "high"},
  {"text": "[Run-out]", "duration_ms": 27042, "positive_styles": ["142 BPM", "E-flat major", "up-tempo melodic trance EDM", "soaring, luminous Japanese mecha-anime electronic soundtrack feel", "driving electronic drums with rolling off-beat hi-hats", "pumping sidechained synth bass", "glittering crystalline arpeggios", "hopeful, propulsive and bright, clear rather than bass-heavy", "one catchy hook: a short rising five-note motif, B-flat, E-flat, F, G, then up to a long high B-flat", "full-energy euphoric drop, the same as the first drop", "a bright detuned supersaw lead with a fast portamento glide plays the hook", "big four-on-the-floor kick", "same level, still playing at the last second"], "negative_styles": ["vocals", "choir", "muddy boomy low end", "fade-out", "ending", "outro", "slowing down", "breakdown"], "context_adherence": "high"}
]}, "model_id": "music_v2_5", "sign_with_c2pa": true}
```

**battle_v2** (song-id `V8tQH0Wouy22zXY0uzcv`, 1,821 credits)

```json
{"composition_plan": {"chunks": [
  {"text": "[Intro]", "duration_ms": 13241, "positive_styles": ["145 BPM", "B-flat minor", "high-energy electronic battle theme", "Japanese mecha-anime electronic soundtrack style", "driving four-on-the-floor electronic drums with crisp hi-hats", "sidechain-pumping synth bass", "crystalline trance arpeggios", "one hook: a punchy syncopated four-note riff, B-flat, D-flat, E-flat, then a slide down to A-flat", "hard-hitting intro", "the octave-fuzz guitar states the riff hook straight away", "the synth lead answers once", "raw, overdriven octave-fuzz garage-blues guitar with a gritty octave-up tone", "a big riser at the end"], "negative_styles": ["muddy boomy low end", "fade-out", "vocals"], "context_adherence": "high"},
  {"text": "[Trade]\n{fuzz guitar and synth lead trade the hook}", "duration_ms": 26483, "positive_styles": ["145 BPM", "B-flat minor", "high-energy electronic battle theme", "Japanese mecha-anime electronic soundtrack style", "driving four-on-the-floor electronic drums with crisp hi-hats", "sidechain-pumping synth bass", "crystalline trance arpeggios", "one hook: a punchy syncopated four-note riff, B-flat, D-flat, E-flat, then a slide down to A-flat", "explosive full-energy drop", "the fuzz guitar plays the hook, then the synth lead answers with the same hook, trading every two bars", "call and response, both loud and upfront", "raw, overdriven octave-fuzz garage-blues guitar with a gritty octave-up tone", "a screaming bright synth lead with wide vibrato", "pumping bass and four-on-the-floor kick"], "negative_styles": ["muddy boomy low end", "fade-out", "vocals"], "context_adherence": "high"},
  {"text": "[Breakdown]\n(aah... aah... aah... ohh...)\n(aah... aah... aah... ohh...)", "duration_ms": 13242, "positive_styles": ["145 BPM", "B-flat minor", "high-energy electronic battle theme", "Japanese mecha-anime electronic soundtrack style", "driving four-on-the-floor electronic drums with crisp hi-hats", "sidechain-pumping synth bass", "crystalline trance arpeggios", "one hook: a punchy syncopated four-note riff, B-flat, D-flat, E-flat, then a slide down to A-flat", "half-time breakdown", "an ethereal wordless female chant sings the hook slowly over pads", "arpeggios shimmer", "sparse drums"], "negative_styles": ["muddy boomy low end", "fade-out"], "context_adherence": "high"},
  {"text": "[Build]", "duration_ms": 13241, "positive_styles": ["145 BPM", "B-flat minor", "high-energy electronic battle theme", "Japanese mecha-anime electronic soundtrack style", "driving four-on-the-floor electronic drums with crisp hi-hats", "sidechain-pumping synth bass", "crystalline trance arpeggios", "one hook: a punchy syncopated four-note riff, B-flat, D-flat, E-flat, then a slide down to A-flat", "riser and snare roll", "arpeggios play the hook faster and faster", "short fuzz guitar stabs"], "negative_styles": ["muddy boomy low end", "fade-out", "vocals"], "context_adherence": "high"},
  {"text": "[Unison Drop]", "duration_ms": 26483, "positive_styles": ["145 BPM", "B-flat minor", "high-energy electronic battle theme", "Japanese mecha-anime electronic soundtrack style", "driving four-on-the-floor electronic drums with crisp hi-hats", "sidechain-pumping synth bass", "crystalline trance arpeggios", "one hook: a punchy syncopated four-note riff, B-flat, D-flat, E-flat, then a slide down to A-flat", "biggest drop, full energy", "the fuzz guitar and the synth lead play the hook together in octaves", "raw, overdriven octave-fuzz garage-blues guitar with a gritty octave-up tone", "a screaming bright synth lead with wide vibrato"], "negative_styles": ["muddy boomy low end", "fade-out", "vocals"], "context_adherence": "high"},
  {"text": "[Trade Again]\n{fuzz guitar and synth lead trade the hook}", "duration_ms": 26482, "positive_styles": ["145 BPM", "B-flat minor", "high-energy electronic battle theme", "Japanese mecha-anime electronic soundtrack style", "driving four-on-the-floor electronic drums with crisp hi-hats", "sidechain-pumping synth bass", "crystalline trance arpeggios", "one hook: a punchy syncopated four-note riff, B-flat, D-flat, E-flat, then a slide down to A-flat", "full-energy drop, the same as the first drop", "the fuzz guitar plays the hook, then the synth lead answers with the same hook, trading every two bars", "call and response, both loud and upfront", "raw, overdriven octave-fuzz garage-blues guitar with a gritty octave-up tone", "a screaming bright synth lead with wide vibrato"], "negative_styles": ["muddy boomy low end", "fade-out", "vocals"], "context_adherence": "high"},
  {"text": "[Run-out]", "duration_ms": 26483, "positive_styles": ["145 BPM", "B-flat minor", "high-energy electronic battle theme", "Japanese mecha-anime electronic soundtrack style", "driving four-on-the-floor electronic drums with crisp hi-hats", "sidechain-pumping synth bass", "crystalline trance arpeggios", "one hook: a punchy syncopated four-note riff, B-flat, D-flat, E-flat, then a slide down to A-flat", "full-energy drop, the same as the first drop", "the fuzz guitar plays the hook, then the synth lead answers with the same hook, trading every two bars", "call and response, both loud and upfront", "raw, overdriven octave-fuzz garage-blues guitar with a gritty octave-up tone", "a screaming bright synth lead with wide vibrato", "same level, still playing at the last second"], "negative_styles": ["muddy boomy low end", "fade-out", "vocals", "ending", "outro", "slowing down", "breakdown"], "context_adherence": "high"}
]}, "model_id": "music_v2_5", "sign_with_c2pa": true}
```

**hollow_v2** (song-id `iSkKT7q3b91PfmaiMG8B`, 1,500 credits)

```json
{"composition_plan": {"chunks": [
  {"text": "[Intro]", "duration_ms": 13714, "positive_styles": ["140 BPM with a heavy half-time groove", "B-flat minor with a dark flat second", "ominous, slow-burning dark electronic dance music", "thick with dread, infernal and unsettling", "sparse, crushing industrial drum hits with metallic echoes", "a detuned, distorted synth bass that growls and snarls in the mid-range", "steady intensity in repeating 16-bar sections", "one hook: a slow sinister four-note motif, B-flat, up a half step to C-flat, back to B-flat, then a tritone drop to E", "brooding intro over dissonant drones", "a cold, bit-crushed metallic bell-synth lead plays the four-note motif twice", "the heavy half-time drums enter"], "negative_styles": ["metal song", "double-time", "crescendo", "major key", "uplifting", "fade-out", "vocals"], "context_adherence": "high"},
  {"text": "[Groove]", "duration_ms": 27429, "positive_styles": ["140 BPM with a heavy half-time groove", "B-flat minor with a dark flat second", "ominous, slow-burning dark electronic dance music", "thick with dread, infernal and unsettling", "sparse, crushing industrial drum hits with metallic echoes", "a detuned, distorted synth bass that growls and snarls in the mid-range", "steady intensity in repeating 16-bar sections", "one hook: a slow sinister four-note motif, B-flat, up a half step to C-flat, back to B-flat, then a tritone drop to E", "heavy half-time groove at full weight", "a cold, bit-crushed metallic bell-synth lead plays the four-note motif again and again", "dissonant minor-second synth stabs", "short down-tuned guitar chugs as accents"], "negative_styles": ["metal song", "double-time", "crescendo", "major key", "uplifting", "fade-out", "vocals"], "context_adherence": "high"},
  {"text": "[Chant]\n(ommm... ommm... ommm... ohhh...)\n(ommm... ommm... ommm... ohhh...)\n(ommm... ommm... ommm... ohhh...)\n(ommm... ommm... ommm... ohhh...)", "duration_ms": 27428, "positive_styles": ["140 BPM with a heavy half-time groove", "B-flat minor with a dark flat second", "ominous, slow-burning dark electronic dance music", "thick with dread, infernal and unsettling", "sparse, crushing industrial drum hits with metallic echoes", "a detuned, distorted synth bass that growls and snarls in the mid-range", "steady intensity in repeating 16-bar sections", "one hook: a slow sinister four-note motif, B-flat, up a half step to C-flat, back to B-flat, then a tritone drop to E", "a dark wordless chant of low male voices leads, loud, upfront and clearly audible", "the low chant sings the four-note motif", "ritual, menacing dread", "heavy half-time drums and the growling bass keep full weight underneath", "the synth lead steps back"], "negative_styles": ["metal song", "double-time", "crescendo", "major key", "uplifting", "fade-out", "female voice", "bell-synth lead"], "context_adherence": "high"},
  {"text": "[Groove Return]\n(ommm... ommm... ommm... ohhh...)\n(ommm... ommm... ommm... ohhh...)", "duration_ms": 27429, "positive_styles": ["140 BPM with a heavy half-time groove", "B-flat minor with a dark flat second", "ominous, slow-burning dark electronic dance music", "thick with dread, infernal and unsettling", "sparse, crushing industrial drum hits with metallic echoes", "a detuned, distorted synth bass that growls and snarls in the mid-range", "steady intensity in repeating 16-bar sections", "one hook: a slow sinister four-note motif, B-flat, up a half step to C-flat, back to B-flat, then a tritone drop to E", "heavy half-time groove at full weight", "a cold, bit-crushed metallic bell-synth lead plays the four-note motif", "the low chant answers the motif underneath", "a ghostly female wail high above"], "negative_styles": ["metal song", "double-time", "crescendo", "major key", "uplifting", "fade-out"], "context_adherence": "high"},
  {"text": "[Run-out]", "duration_ms": 24000, "positive_styles": ["140 BPM with a heavy half-time groove", "B-flat minor with a dark flat second", "ominous, slow-burning dark electronic dance music", "thick with dread, infernal and unsettling", "sparse, crushing industrial drum hits with metallic echoes", "a detuned, distorted synth bass that growls and snarls in the mid-range", "steady intensity in repeating 16-bar sections", "one hook: a slow sinister four-note motif, B-flat, up a half step to C-flat, back to B-flat, then a tritone drop to E", "heavy half-time groove at full weight, the same as the first groove", "a cold, bit-crushed metallic bell-synth lead plays the four-note motif", "dissonant minor-second synth stabs", "same level, still playing at the last second"], "negative_styles": ["metal song", "double-time", "crescendo", "major key", "uplifting", "fade-out", "vocals", "ending", "outro", "slowing down"], "context_adherence": "high"}
]}, "model_id": "music_v2_5", "sign_with_c2pa": true}
```

**How the drafted plans were adapted:**

- **The titles follow the draft above,** with the global include and exclude lists added to every chunk and lines in the planner's
  parenthesised form. Two deliberate changes:
  - The global exclude `sung words` was dropped, because it risked suppressing the voice altogether. Round one's "No sung words" prompts may
    be why no chant was heard.
  - "mournful and desolate" and `hopeful` were added, for "way less positive".
- **The match tracks** take their global styles from the round-one prompts: vanguard_2's for vanguard_v2, earlier_battle's (on flow
  `Cb07O5Y3CKANbv8GLpVA`) for battle_v2, and hollow_2's for hollow_v2.
- **Keys** come from a chroma estimate of the kept takes: vanguard_2 E♭ major (0.67), earlier_battle B♭ minor (0.37, weak), hollow_2
  B♭ with a strong B♮.
- **Hooks** were written for those keys: rising B♭–E♭–F–G–high B♭ (Vanguard); a syncopated B♭–D♭–E♭, sliding to A♭ (battle); B♭–C♭–B♭, then
  a tritone drop to E (Hollow).
- **hollow_2's double-time section was left out,** to keep the loop steady.

**Section lengths** are whole bars, rounded on the cumulative timeline:

- **vanguard_v2:** 8 + 16 + 16 + 8 + 24 + 16 = 88 bars at 142 BPM.
- **battle_v2:** 8 + 16 + 8 + 8 + 16 + 16 + 16 = 88 bars at 145 BPM.
- **hollow_v2:** 8 + 16 + 16 + 16 + 14 = 70 bars at 140 BPM.
- **titles:** 3 + 6 + 6 + 6 + 3 bars of 4 s.

The measurement scripts are in `/tmp/gw-music-r2/tools/` on homebox (`analyse.py` and `faults.py` from round one, plus `bars.py`,
`key.py` and `make_plans.py`, which built these bodies). `/tmp` is not kept.

## Round 2 in the game (2026-12-08)

James's verdict: both titles are good and he hasn't chosen between them; all three v2 match tracks "should go in". He was worried the tracks are too long to hear their best bits in a single match.

- **The v2 tracks replace round one's match music.** Each was cut 0.5 s after its loop end, as nothing later plays, and re-encoded at 160 kbps, 48 kHz with Blender's FFmpeg. Each is trimmed to about −18 dB gated RMS before the music bus.

| In game | Source | Loop (s) | Trim | Starts so this lands on "Engage" |
|---|---|---|---|---|
| `vanguard_theme_v2.mp3` | `round2/vanguard_v2.mp3` | 15.214–103.102 | 0.573 | Drop A, 13.521 s |
| `hollow_theme_v2.mp3` | `round2/hollow_v2.mp3` | 18.879–114.879 | 0.552 | Groove, 13.714 s |
| `battle_theme_v2.mp3` | `round2/battle_v2.mp3` | 33.117–125.808 | 0.525 | Unison Drop, 66.207 s (the deciding round) |
| `title_theme_a.mp3` | `round2/title_a.mp3` | 35.984–83.963 | 0.783 | — (from the top) |
| `title_theme_b.mp3` | `round2/title_b.mp3` | 23.989–75.961 | 1.065 | — (from the top) |

- **Round start:** each round's track begins just before its first big moment, so that moment hits on "Engage" (`roundMusicStart` in `soundLibrary.ts`). Vanguard's fuzz section and the Hollow's chant then arrive about 27 s into the round, and the battle theme's trade about 26 s in.
- **Title:** the title and menus play title A or B, alternating from one visit to the next (`pickTitleTrack`), until James picks one.
- **Checked in the browser:** the drop landed 2.9 s after the match started, against 2.85 s of countdown.
