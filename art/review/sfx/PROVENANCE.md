# Sound effects, first pass: provenance

Generated 2026-12-08 for Gravity Well review. There are 22 sounds and 49 kept takes, plus an audition reel.
Nothing here is wired into the game yet.

## Summary

| | |
|---|---|
| Tool | Hosted ElevenLabs MCP server on James's own account (Starter plan): `creative_add_flow_node`, `creative_run_flow_nodes`, `creative_get_flow_run_status`, `account_get_usage`. |
| ElevenLabs flow | "Gravity Well SFX v1" `PuMf56JmzrBseqJ9VzTZ`, 37 sfx nodes. Every take is also in the account's generation history. |
| Models | `eleven_text_to_sound_v3` for 47 of the 49 kept takes. `eleven_text_to_sound_v2` (the fallback) for `well_fall_2` and `ui_back_1`, where v3 kept missing the brief. |
| Settings | Explicit `duration_seconds` on every node, usually 0.1–0.4 s longer than the brief's target so the natural decay could be trimmed. `prompt_influence` was 0.5 for first prompts and 0.6 for revised ones. `loop` was on only for `thruster_loop` and `vortex_ambience`. No other parameters exist for these models. |
| Takes | 132 generations: 4 per node (the tool's default), and 3 for most round-one nodes, where a queue limit cut the fourth. |
| ElevenLabs output | MP3, 44.1 kHz, 128 kbps CBR, stereo, with an ID3v2.4 tag. The model returns the requested length, rounded down to 20 ms steps (for example 0.7 → 0.68 s). |
| Delivered files | MP3, 44.1 kHz, 192 kbps CBR, stereo. Each file is trimmed, faded and peak-normalised to about −1 dBFS (see Processing). |
| Reel | `reel.mp3`: all 49 kept takes in brief order with 0.6 s gaps, 1:48 long. The two loops play twice back to back so the join can be heard. |
| `_source/` | The untouched ElevenLabs downloads of every kept take, with their original tags. For `well_flash` both layers are kept: `_boom` and `_shimmer`. |

Reel timestamps: 0:00 launch_swing · 0:03.6 launch_hit · 0:07.2 dunk_slam · 0:11.5 parry ·
0:15.3 clash · 0:19.2 break · 0:21.7 special · 0:24.7 projectile_fire · 0:26.9 projectile_hit ·
0:29.1 boost · 0:32.8 super_boost · 0:36.8 thruster_loop (each played twice) · 0:50.0 well_fall ·
0:55.3 well_flash · 1:00.4 vortex_ambience (played twice) · 1:30.0 lightning_crackle ·
1:35.2 countdown_tick · 1:36.8 engage · 1:40.7 round_win · 1:44.8 ui_move · 1:46.3 ui_select · 1:48.2 ui_back.

## Credits

| | Credits |
|---|---|
| Account before (`account_get_usage`) | 2,900 of 90,000 used |
| Account after | 6,266 of 90,000 used |
| **This job** (sum of ElevenLabs' per-generation prices for all 132 takes) | **920.7** |
| The rest of the account delta | ~2,445, used by the announcer-voice job running at the same time on the same account |

- **Observed price:** 3.33 credits per second of audio per take, the same for SFX v3 and v2. A 0.5 s blip costs 1.67 credits, a 1 s hit 3.33, and a 15 s ambience 50. Between my usage check after round 2 and the final check, the account rose 148 credits against 145.3 priced for rounds 3 and 4. That is a direct match apart from about 3 credits of the other job's activity.
- **The estimate is 3× too high:** `estimate_only` quotes 10 credits per second per take. Budget with the observed rate, but expect the estimate to read high.
- **Cost per sound** is in each section of the per-sound record below. It ranges from 5 credits (`ui_move`, `ui_select`) to 350 (`vortex_ambience`, 7 × 15 s takes).

## How takes were chosen

There was no listening pass. Every take was decoded and measured with Blender 5.2's bundled `aud` module (FFmpeg decoder) and numpy. The measurements were:

- duration, sample and 4× true peak, and clipped samples
- lead-in silence (time to −50 dB re peak) and tail end (last 10 ms window above −40 and −60 dB re peak)
- attack (onset to loudest 10 ms) and decay (peak to −20 dB)
- crest factor
- spectral centroid and the share of energy below 80 Hz, below 200 Hz and above 4 kHz
- spectral flatness (tonal against noisy)
- left/right level difference, L/R correlation and side/mid ratio (mono safety)
- for loops, a seam test: the file is played twice and the second-difference energy at the join is compared with the 99th percentile elsewhere. A score under 1 means no click.

Rules, in order:

1. **Reject anything that bakes in a position.** The engine pans every cue, so takes more than about 3 dB off centre were dropped. The model likes panning whooshes, and many came out 4–14 dB to one side.
2. **Reject mono-unsafe takes.** Takes with side louder than mid, or a strongly negative L/R correlation, were dropped for tonal UI sounds, where they would thin out on a phone speaker. Wide noise (swings, lightning) was allowed to be uncorrelated.
3. **Fit the brief's frequency shape.** Example: "punchy thump *and* bright crack" means real energy both below 200 Hz and above 4 kHz. Many v3 takes for slams, thrusters and the well came out as pure sub-bass, with a spectral centroid of 45–100 Hz. They would be near-silent on laptop and phone speakers, so they lost to takes with mid and high content.
4. **Then attack and length.** Quick attack for hits. A slow rise before the impact for `engage` and `special_2`. A ring of about 0.5–0.85 s for `parry`.
5. **Level was not a criterion.** Every kept take is normalised afterwards. Very quiet sources (for example `launch_swing_3` at +15.7 dB, `parry_3` at +14.9 dB, `ui_move` at +14 dB) were kept only when nothing better existed. Their encoder noise rises with the gain, but at 128 kbps on a short transient that should not be audible.

The rejected takes and the reason for each pattern are in "What the model got wrong" below. The kept files are numbered best first by these measures. That ranking is a measurement call, not a listening one.

## Processing of the delivered files

- **Hits and one-shots (`hit` mode):**
  - Start 3 ms before the first sample above −45 dB re peak, with a 1.5 ms fade-in. The measured lead-in after decoding is 0–3 ms on every file.
  - End where the 10 ms envelope last exceeds −45 dB re peak, with a 30 ms raised-cosine fade.
  - If that is later than a cap (about the brief's target plus 15–25 %), cut at the cap with a longer fade, no earlier than 40 ms after the peak.
- **`well_fall`, `well_flash`, `round_win` (`long` mode):** the same, but the end threshold is −55 dB and the fade can reach 0.4–0.6 s.
- **Gain:** each file is scaled to −1.0 dBFS sample peak, then encoded. If the decoded result had exceeded −0.3 dBFS it would have been pulled down and re-encoded, but none needed it. Delivered peaks are −1.0 to −1.9 dBFS sample and −0.6 to −1.8 dBFS true peak. No file has a clipped sample. No EQ, compression or limiting was applied.
- **Loudness is not matched across sounds.** It was matched only by peak. Maximum 50 ms RMS ranges from about −22 dBFS (`ui_move`, which is a click) to −6 dBFS (`well_fall_2`, `thruster_loop_2`). Set relative mix levels per route in the game.
- **Stereo:** files were left as generated, with no downmix. Kept takes are within ±3 dB L/R. The widest are `well_fall_1` (−3.0 dB), `lightning_crackle_3` (−2.8 dB) and `launch_swing_3` (+2.7 dB).
- **Encoding:** Blender's FFmpeg/LAME at 192 kbps.
  - Decoded lengths match the intended sample counts exactly, so the encoder delay and padding are signalled correctly in the LAME tag. The exception is `lightning_crackle_3`, which decodes 20 samples (0.5 ms) long.
- **Checked in real browser engines** (Playwright, OfflineAudioContext `decodeAudioData`):
  - **Chromium 156** honours the gapless data: 0–3 ms lead-in, exact lengths.
  - **Playwright's WebKit 26.5** (Linux, GStreamer decoding) ignores it. Every file gains about 25 ms of lead-in and pads to a whole MP3 frame at the end. That is over the brief's 20 ms. ElevenLabs' own originals gain about 10 ms there, because their encoder adds less delay than LAME.
  - Real Safari (CoreAudio) and Firefox were not tested.
  - If Safari matters, the cheap fixes are a per-browser start offset in the engine (`source.start(t, offset)`), or shipping AAC/M4A or WAV.
- **`well_flash` is layered** (see its section). Two single-prompt attempts (7 takes) never produced the bright half of "deep sub boom with a bright shimmering light burst". Following the model guide ("For layered sound design, give each layer its own node"), a separate shimmer layer was generated. Each file is one boom take plus one shimmer take, aligned at their onsets. The shimmer's loudest 50 ms sits 6 dB below the boom's, which is a fixed rule, not a mixed-by-ear choice. Both source layers are in `_source/well_flash/`.

## Looping

- **Did the model's loop option work?** Partly:
  - Only 2 of 18 loop-mode takes joined cleanly as generated: the two kept `thruster_loop` takes, v1 t1 and t3 (seam scores 0.76 and 0.84).
  - One more, `vortex_ambience` t4, was marginal at 1.14.
  - The other 15 scored 2–108, which is a clear click. That includes six of the seven `vortex_ambience` takes and all eight revised thruster takes.
- **Ambience fix:** `vortex_ambience_1` has a 0.5 s equal-power crossfade of its tail into its head, so it is 14.5 s, not 15 s.
- **MP3 breaks loops at the end of the file, and this was fixed:**
  - A crossfaded loop that measured 0.42 in memory measured 7.6 after MP3 encoding (and 13.7 as Ogg Vorbis). The encoder flushes the last frame against silence.
  - The fix: encode the loop followed by its own first 1,152 samples, then add 1,152 to the encoder-padding field of the file's LAME/Info tag and recompute the tag CRC. My CRC matched the encoder's own before patching.
  - Decoders that honour gapless metadata drop those samples and return exactly the loop length.
  - **Verified in Chromium 156:** the delivered loops decode sample-exact, with seam scores of 0.73, 0.90 and 0.63. The same ambience without the patch scores 7.62. Edge and other Chromium-based WebViews should behave the same, but that is untested.
  - A decoder that ignores the tag, such as Playwright's WebKit on Linux, plays a gap of about 50–60 ms at the join. That is no worse than any MP3 there, because the encoder's own delay and padding cause the gap anyway.
  - For a guaranteed seamless loop in every browser, ship loops as WAV, or loop with `loopStart`/`loopEnd` on the decoded buffer.
- **The engine has no loop playback yet.** There is no `loop` in `apps/game-web/src/view/audio/`, so these two files are ready for when it does.

## Licence position (ElevenLabs sound effects, paid Starter plan)

What I could confirm from ElevenLabs' published pages on 2026-12-08 (read by a web-fetch helper, quoted):

- **Commercial use:** Starter includes a "Commercial License" (https://elevenlabs.io/pricing). Free-tier users "may only use the Services for non-commercial purposes" (https://elevenlabs.io/terms-of-use §1(c)). The creative terms allow use "by incorporating it into films, trailers, advertising, video, games, applications" (https://elevenlabs.io/creative-terms, Exhibit 4 §2).
- **Ownership:** "as between you and ElevenLabs, you retain all rights in and to your Output" (terms-of-use §4(c)(ii)). No attribution requirement was found.
- **Restrictions relevant to a game:**
  - Use is allowed "only in respect of Output combined with other material", so it is fine inside a game.
  - Raw Output may not be sold, licensed or distributed "as part of any sound, sample, effects, or music library" (creative-terms Exhibit 4 §2).
  - No using Output to train AI models (https://elevenlabs.io/use-policy §12).
  - Output is not exclusive: "Two different parties may receive the same or similar Output" (terms-of-use §10).

What I could not confirm:

- **Whether licensed rights survive cancelling the subscription.** The creative terms tie commercial use to "where your plan permits commercial use". The sound-effects page has a "Rights survive cancellation" row, but its Starter value did not come through.
- **The UK/EEA version of the terms** (https://elevenlabs.io/terms-of-use-eu), which may apply to James, was not read.
- **The help-centre article** on publishing generated content returned HTTP 403.
- **The full Terms of Use** were only read to about 39k of 61k characters.

**Provenance metadata needs a decision.** The ElevenLabs downloads carry an ID3 tag with an embedded C2PA content-credentials manifest, as the announcer run found. The use policy (§10) says "You must not remove, alter, or conceal ElevenLabs watermarks, metadata or other provenance signals."

Trimming, normalising and re-encoding necessarily drops that manifest from the delivered files. Its signature would no longer match the edited audio anyway. The untouched originals, with their manifests, are kept in `_source/`.

Before shipping, James should decide whether that satisfies the policy or whether the game build should carry the credentials some other way. One option is an asset manifest that links each shipped file to its source generation ID; the IDs are below.

## What the model got wrong, and the prompts I'd change

- **Sub-bass bias.** "Massive", "deep", "boom", "thruster", "hum" and anything with `loop` on pulled v3 towards a 45–100 Hz centroid with nothing above 4 kHz:
  - `dunk_slam` v1 and `well_flash` v1/v2
  - `thruster_loop` v2/v3, which went *more* sub-heavy despite "airy hiss" and "turbine whine"
  - `well_fall` v2/v3
  - Putting the bright element first and naming a mid-range texture ("crunchy mid-range smash", "sharp bright electric crack over a short low thump") fixed `dunk_slam` and `launch_hit`.
  - I would rewrite the remaining sub-heavy prompts the same way, or generate a separate high layer as with `well_flash`.
- **Baked-in panning.** Whooshes and some blips came out hard to one side, by up to 14 dB (`well_fall`, `launch_swing`, `ui_back` v2).
  - Adding "mono" to the prompt did not fix it. `well_fall` v3 was still 2.6–6.3 dB off. Three of the four `ui_back` SFX-v2 takes were off-centre or phase-inverted despite "mono".
  - SFX v2 with the plain `well_fall` prompt gave four centred takes.
  - Next time, add an automatic mono-compatibility check, and downmix whooshes to mono in the pipeline if the engine's pan should own all placement.
- **`thruster_loop`:** only round one gave usable loops. `thruster_loop_2` is a 69 Hz hum that will barely register on small speakers. Next time try a non-loop 6 s generation of "jet engine idle, steady airy hiss, mid-range whine" and make the loop by crossfading.
- **`vortex_ambience`:** no take has audible "electric crackle", with under 0.5 % of energy above 4 kHz in all seven. Better to treat crackle as `lightning_crackle` one-shots fired at random over the drone, which the brief already plans.
- **`well_fall`:** no single take did "whoosh, then pitch drop into the deep". `well_fall_1` is the bright whoosh (first prompt, SFX v3) and `well_fall_2` the centred deep plunge (SFX v2). Layering the two, as with `well_flash`, is the obvious next try.
- **`ui_back`:** v3 kept giving 130–170 Hz tones (too low for laptop speakers) or hard-panned / phase-inverted beeps. `ui_back_1` is the v2 take at about 390 Hz.
- **`special_1`, `boost_2`, `boost_3`, `super_boost_2`, `countdown_tick_1`, `ui_select_2`:** the model ended the clip while still sounding (last 50 ms at about −30 dBFS). They end on a 30 ms fade, which may sound slightly clipped. A longer `duration_seconds` would give them room.
- **Nothing failed** at the API level apart from rate limits. Round one hit "too many content generations queued" on the 4th take of every node, and on all of `ui_back`, while the announcer job was also generating. Failed requests were not charged, and the missing takes were re-run in later batches.

## Picks at a glance

| Sound | Kept (file ← take) | Why | Main rejects |
|---|---|---|---|
| launch_swing | 1←t3, 2←t5, 3←t1 | The bright whooshes (centroid 4–6 kHz), centred | t2: 6.4 dB left and bassy. t4, t6, t7: sub thumps, not swings |
| launch_hit | 1←t7, 2←t4, 3←t5 | t7 has both thump and crack (39 % below 80 Hz, 12 % above 4 kHz). t4 is the punchiest (20 dB crest). t5 is bright | t1–t3, t6: almost no top end. t8: 4.8 dB left |
| dunk_slam | 1←t6, 2←t7, 3←t4 | Revised-prompt takes with sub *and* mid/high content | v1 t1–t3: pure sub (centroid 66–147 Hz). t5: like t4 but widest |
| parry | 1←t3, 2←t6, 3←t5 | t3 is a bright tonal ring of about 0.7 s. t6 is a short bright clang. t5 has more body and a longer ring, cut at 0.85 s | t1, t4: quiet high whistles. t2: 9.5 kHz and noisy. t7: L/R correlation 0.20 |
| clash | 1←t3, 2←t2, 3←t1 | All centred and bright; ordered by attack speed | none |
| break | 1←t1, 2←t3 | t1 is solid and centred. t3 is the most shattered (brightest, noisiest) | t2: in between |
| special | 1←t2, 2←t1 | t2 snaps up, then hums. t1's hum rises into an impact | t3: close to t1 |
| projectile_fire | 1←t3, 2←t1 | Fastest attack, centred | t2: correlation 0.43 |
| projectile_hit | 1←t3, 2←t2 | Bright, centred | t1: quiet, 4.7 dB left |
| boost | 1←t6, 2←t4, 3←t5 | Revised prompt has hiss on top. All three centred | v1 t1–t3 and v2 t7: bassy, ≤ 4 % above 4 kHz |
| super_boost | 1←t1, 2←t3 | Centred | t2: correlation 0.55, least top end |
| thruster_loop | 1←t1, 2←t3 | The only two takes that loop cleanly as generated. t1 is the only one with mid-range content | Other 9 takes: seam clicks, off-centre, or both |
| well_fall | 1←t3, 2←t14 | t3 (first prompt, SFX v3) is the bright whoosh, least off-centre of its round. t14 (SFX v2) is the deep plunge, centred | t1, t2: 6–7 dB off-centre. v2 and v3 takes: sub-only and 2.6–8 dB off-centre |
| well_flash | 1←boom t2 + shimmer t1, 2←boom t4 + shimmer t2 | Layered (see Processing). The booms are the centred, loud ones. The shimmers are the centred ones | 5 other booms: mostly sub, with ≤ 5 % above 4 kHz. Shimmer t3: 3.5 dB left. Shimmer t4: correlation 0.40 |
| vortex_ambience | 1←t2 | Most slow movement (100 ms level s.d. 8.2 dB), centred. Join fixed with a crossfade | t4 was the only near-seamless take, but static and 10 dB quieter |
| lightning_crackle | 1←t3, 2←t1, 3←t2 | All three: wide, bright crackle | none |
| countdown_tick | 1←t2, 2←t3 | Clean tonal ticks at about 1 kHz and 520 Hz, centred | t1: stereo-wide |
| engage | 1←t3, 2←t1 | t3 has the longest riser (~0.8 s) and is brightest. t1 has a shorter riser and more weight | t2: in between |
| round_win | 1←t1, 2←t3 | t1 is bright and wide. t3 is warmer | t2: quietest, close to t3 |
| ui_move | 1←t2, 2←t1 | Soft clicks, centred | t3: quietest |
| ui_select | 1←t1, 2←t2 | Centred | t3: 2.6 dB right |
| ui_back | 1←t13 | SFX v2, about 390 Hz, centred: lower than ui_select but still audible on small speakers | Prompts v1 and v3: 130–170 Hz. Prompt v2: hard-panned, phase-inverted or brighter than ui_select. SFX v2 t14–t16: off-centre or phase-inverted |

## Per-sound record

Generation IDs refer to items on the flow above and in the ElevenLabs history. Takes marked **→ file** are the kept ones. The rest were generated and not used. Measurements in the second table are of the delivered files.

### launch_swing

7 takes, 16.3 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Fast energy lance swing, sharp sci-fi whoosh with a crackling electric edge, dry, close-mic` | `Mfu1sG938UYMEMIiV3ql` | `eleven_text_to_sound_v3` | 0.7 s / 0.5 / off | t1 `MGXhiUfZgQ2pGbq2b9j4` → **launch_swing_3**<br>t2 `mjf41s8Ye9gyPeEKD0po`<br>t3 `54OQXoGVKS4uZjCpYgbW` → **launch_swing_1**<br>t4 `1O85xnMKf862O57DBrsy`<br>t5 `EbDXoiHJsv5TXruasOKZ` → **launch_swing_2**<br>t6 `NstsGxIfY5F3bCh7bXfk`<br>t7 `Wbod50EimVgmUwUzJRfy` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `launch_swing_1.mp3` | 0.58 s | -1.1 dBFS | 0 ms | -17.0 dBFS | 3950 Hz | -0.4 dB | trim 0 ms, natural end, 30 ms fade, gain +7.8 dB |
| `launch_swing_2.mp3` | 0.60 s | -1.9 dBFS | 0 ms | -16.2 dBFS | 5113 Hz | -0.6 dB | trim 0 ms, cut at 0.60 s, 200 ms fade, gain +9.7 dB |
| `launch_swing_3.mp3` | 0.59 s | -1.5 dBFS | 2 ms | -17.2 dBFS | 5941 Hz | +2.7 dB | trim 86 ms, cut at 0.60 s, 200 ms fade, gain +15.7 dB |

### launch_hit

8 takes, 26.7 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Heavy sci-fi energy impact, punchy low thump and a bright electric crack, dry, close-mic` | `ftk80rT52bObCZ1ZoXsP` | `eleven_text_to_sound_v3` | 1.0 s / 0.5 / off | t1 `jS6NTX0w3f9hcs8sizCj`<br>t2 `7DttXg9mNVP1ymTEyDSK`<br>t3 `GML5NGF5xCdPlBWsrdDM`<br>t4 `tRCG04v0Hs5EY0MGo9es` → **launch_hit_2** |
| v2: `Punchy sci-fi energy hit, sharp bright electric crack over a short low thump, dry, close-mic` | `Nf0TfKmSw72I5WymhtG4` | `eleven_text_to_sound_v3` | 1.0 s / 0.6 / off | t5 `0oHFJnBZr6g17MZIoWeK` → **launch_hit_3**<br>t6 `6mbPzIwYa3sBJ46mj9j9`<br>t7 `HmNnXV1auboNU7TXTniT` → **launch_hit_1**<br>t8 `JquSilUFyFiqsqy2Tzto` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `launch_hit_1.mp3` | 0.42 s | -1.5 dBFS | 1 ms | -14.1 dBFS | 1418 Hz | -1.5 dB | trim 151 ms, natural end, 30 ms fade, gain +4.3 dB |
| `launch_hit_2.mp3` | 0.71 s | -1.3 dBFS | 1 ms | -16.4 dBFS | 603 Hz | -1.8 dB | trim 0 ms, natural end, 30 ms fade, gain +0.2 dB |
| `launch_hit_3.mp3` | 0.70 s | -1.1 dBFS | 0 ms | -14.3 dBFS | 1280 Hz | -2.3 dB | trim 0 ms, natural end, 30 ms fade, gain +6.6 dB |

### dunk_slam

7 takes, 32.7 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Massive downward slam impact, deep sub-bass boom with a sci-fi energy shockwave, short decay` | `TPUSrWF3YJJY3Gw9WLre` | `eleven_text_to_sound_v3` | 1.4 s / 0.5 / off | t1 `6AK6HofTPfpEeCabXhDD`<br>t2 `MQg3VQW07nAs9u5YOcQa`<br>t3 `oDMpYHZbmzBElim7aeNN` |
| v2: `Massive heavy slam impact, crunchy mid-range smash with a crackling energy shockwave and a deep boom, dry` | `2PUO3kHocuLneHxQF3zr` | `eleven_text_to_sound_v3` | 1.4 s / 0.6 / off | t4 `rToUaNfvdxpDNZAMsJOJ` → **dunk_slam_3**<br>t5 `FiRjjHfyuXEeh1kWZpRx`<br>t6 `OQidO0foI9ZhpSrERrSh` → **dunk_slam_1**<br>t7 `tdG5bqz7Jd2EEKvZ7UKT` → **dunk_slam_2** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `dunk_slam_1.mp3` | 0.75 s | -1.5 dBFS | 1 ms | -14.6 dBFS | 600 Hz | +0.2 dB | trim 344 ms, natural end, 30 ms fade, gain +0.3 dB |
| `dunk_slam_2.mp3` | 0.87 s | -1.5 dBFS | 0 ms | -13.5 dBFS | 711 Hz | +0.1 dB | trim 0 ms, natural end, 30 ms fade, gain +0.6 dB |
| `dunk_slam_3.mp3` | 0.85 s | -1.4 dBFS | 2 ms | -14.2 dBFS | 1063 Hz | -0.3 dB | trim 176 ms, natural end, 30 ms fade, gain +0.4 dB |

### parry

7 takes, 23.3 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Crystalline metallic deflect, bright resonant ring like a struck tuning fork, sci-fi energy blade parry, dry` | `J8RA9A4N88Mc0f3AKR3p` | `eleven_text_to_sound_v3` | 1.0 s / 0.5 / off | t1 `NPA8M8FuDmw4gdP4cJJ6`<br>t2 `3kHj5uq4hXvWbKx070U5`<br>t3 `nsePad2qkdMmG5bybHD9` → **parry_1** |
| v2: `Sharp metallic sword parry clang with a bright crystalline ring, dry, close-mic` | `qBcw4kgAjNuXG5TbDhCR` | `eleven_text_to_sound_v3` | 1.0 s / 0.6 / off | t4 `d3M6Hp02JdZOY10kjj2R`<br>t5 `ctoTy1ZS3s2lLMGpxuCx` → **parry_3**<br>t6 `B7pu2Gk8V0xIinUp1Wvx` → **parry_2**<br>t7 `zoNrQoY8yfIjk4uMT6XV` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `parry_1.mp3` | 0.72 s | -1.1 dBFS | 0 ms | -17.3 dBFS | 5354 Hz | -0.6 dB | trim 0 ms, natural end, 30 ms fade, gain +2.3 dB |
| `parry_2.mp3` | 0.48 s | -1.3 dBFS | 0 ms | -15.4 dBFS | 5307 Hz | +0.1 dB | trim 0 ms, natural end, 30 ms fade, gain +1.8 dB |
| `parry_3.mp3` | 0.85 s | -1.1 dBFS | 0 ms | -12.7 dBFS | 4132 Hz | +0.4 dB | trim 0 ms, cut at 0.85 s, 300 ms fade, gain +14.9 dB |

### clash

3 takes, 9.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Two sci-fi energy swords clashing, sharp metallic bite with crackling sparks, dry, close-mic` | `rljPQPWIzMWENA32LZOo` | `eleven_text_to_sound_v3` | 0.9 s / 0.5 / off | t1 `mseBqPFdyNUq5zImDb9u` → **clash_3**<br>t2 `mPEQMvZczqIZHCHgDqns` → **clash_2**<br>t3 `cJnD6tetlxrlw48XtfSs` → **clash_1** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `clash_1.mp3` | 0.75 s | -1.1 dBFS | 0 ms | -12.5 dBFS | 5099 Hz | +0.0 dB | trim 0 ms, cut at 0.75 s, 250 ms fade, gain +0.7 dB |
| `clash_2.mp3` | 0.61 s | -1.4 dBFS | 1 ms | -13.0 dBFS | 5207 Hz | +0.0 dB | trim 0 ms, natural end, 30 ms fade, gain +0.2 dB |
| `clash_3.mp3` | 0.66 s | -1.1 dBFS | 1 ms | -13.4 dBFS | 5416 Hz | +0.1 dB | trim 3 ms, natural end, 30 ms fade, gain -0.4 dB |

### break

3 takes, 10.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Energy force field shattering outward, crystalline burst with an electric pop, sci-fi, dry` | `dncfVMWFcEmO1DiBcPqD` | `eleven_text_to_sound_v3` | 1.0 s / 0.5 / off | t1 `BbsPQnpdKc5LrUo90jaE` → **break_1**<br>t2 `kQHF61jAgOyIs3lbT2pG`<br>t3 `MCZHxCPj5IxfcJRkRgEh` → **break_2** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `break_1.mp3` | 0.64 s | -1.4 dBFS | 2 ms | -15.3 dBFS | 1523 Hz | +0.2 dB | trim 2 ms, natural end, 30 ms fade, gain +0.4 dB |
| `break_2.mp3` | 0.69 s | -1.2 dBFS | 1 ms | -16.8 dBFS | 4045 Hz | +0.7 dB | trim 1 ms, natural end, 30 ms fade, gain +1.0 dB |

### special

3 takes, 11.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Sci-fi energy shield snapping up, quick rising electric hum ending in a solid impact, dry` | `0rnm4fa85uDKlLlGu1aM` | `eleven_text_to_sound_v3` | 1.1 s / 0.5 / off | t1 `R4A9OcOx8s5XQ3DuJ7GG` → **special_2**<br>t2 `LQfzBZJ7B7lICK3ecSIG` → **special_1**<br>t3 `eMpoT1T0ufK0RS7LuY9L` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `special_1.mp3` | 0.89 s | -1.6 dBFS | 2 ms | -12.3 dBFS | 1593 Hz | -0.3 dB | trim 1 ms, natural end, 30 ms fade, gain +0.6 dB |
| `special_2.mp3` | 0.95 s | -1.2 dBFS | 1 ms | -12.0 dBFS | 449 Hz | +0.4 dB | trim 2 ms, cut at 0.95 s, 300 ms fade, gain +2.0 dB |

### projectile_fire

3 takes, 6.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Sci-fi energy bolt fired, quick plasma zap with a punchy attack, dry` | `qvtsN2V1DJqkdJs9B7ZS` | `eleven_text_to_sound_v3` | 0.6 s / 0.5 / off | t1 `w8JXdfS146leTOd7m8it` → **projectile_fire_2**<br>t2 `DMc0ttW6aO2EPxto5Kqm`<br>t3 `LWkfwJz8WdOqzOtFAaZy` → **projectile_fire_1** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `projectile_fire_1.mp3` | 0.50 s | -1.3 dBFS | 0 ms | -11.5 dBFS | 1749 Hz | +0.3 dB | trim 0 ms, natural end, 30 ms fade, gain -0.2 dB |
| `projectile_fire_2.mp3` | 0.50 s | -1.2 dBFS | 0 ms | -10.3 dBFS | 1187 Hz | +0.2 dB | trim 0 ms, cut at 0.50 s, 150 ms fade, gain -0.2 dB |

### projectile_hit

3 takes, 6.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Sci-fi energy bolt impact, short electric burst and thud, dry` | `q8kcx6g4rcH8mLKAtte8` | `eleven_text_to_sound_v3` | 0.6 s / 0.5 / off | t1 `eKNvHyCsfoXZ0WqDCirm`<br>t2 `vmQo0Ql8n4dbEeBGfqaX` → **projectile_hit_2**<br>t3 `h22lxDzToBRZSaHfGyyy` → **projectile_hit_1** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `projectile_hit_1.mp3` | 0.50 s | -1.3 dBFS | 0 ms | -11.3 dBFS | 1638 Hz | -0.0 dB | trim 0 ms, cut at 0.50 s, 150 ms fade, gain +0.3 dB |
| `projectile_hit_2.mp3` | 0.50 s | -1.4 dBFS | 0 ms | -11.1 dBFS | 814 Hz | -0.1 dB | trim 0 ms, cut at 0.50 s, 150 ms fade, gain +0.8 dB |

### boost

7 takes, 21.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Mech thruster ignition burst, quick jet blast whoosh, sci-fi, dry` | `fUNUZFLZLpqw48A2xLLF` | `eleven_text_to_sound_v3` | 0.9 s / 0.5 / off | t1 `wXooe0d0w8Gt9uI72RCT`<br>t2 `dw7HrUAa2fkuXa39M4lr`<br>t3 `pXvD5mbBXYw53wyZYFX6` |
| v2: `Mech thruster ignition, sharp hissing jet burst with a roaring kick, dry` | `7QJtNd0qp3sKnO2Ax09g` | `eleven_text_to_sound_v3` | 0.9 s / 0.6 / off | t4 `NycMLr8BSDw6HZwoB9S2` → **boost_2**<br>t5 `WfQP2EA1rxAYr9SDR9Jx` → **boost_3**<br>t6 `DRlWhidrEVbtSaYhtRoe` → **boost_1**<br>t7 `igvVGExrUZqWNVhFfoZj` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `boost_1.mp3` | 0.64 s | -1.2 dBFS | 0 ms | -11.3 dBFS | 1686 Hz | -0.2 dB | trim 0 ms, natural end, 30 ms fade, gain +4.7 dB |
| `boost_2.mp3` | 0.63 s | -1.3 dBFS | 0 ms | -9.4 dBFS | 963 Hz | -0.4 dB | trim 0 ms, natural end, 30 ms fade, gain +0.3 dB |
| `boost_3.mp3` | 0.62 s | -1.1 dBFS | 1 ms | -12.7 dBFS | 1616 Hz | -1.2 dB | trim 46 ms, natural end, 30 ms fade, gain +0.3 dB |

### super_boost

3 takes, 16.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Big afterburner ignition, explosive jet thrust into a powerful roar, sci-fi mech` | `rBJuMEHidAmbiJ7hbiPL` | `eleven_text_to_sound_v3` | 1.6 s / 0.5 / off | t1 `eHkkzkSeO7KjScDMlIue` → **super_boost_1**<br>t2 `JN69xZoBo2Oru6fBXbNR`<br>t3 `tFDGFcIrVOMANCwCdwsL` → **super_boost_2** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `super_boost_1.mp3` | 1.40 s | -1.3 dBFS | 2 ms | -10.9 dBFS | 341 Hz | -0.2 dB | trim 1 ms, cut at 1.40 s, 400 ms fade, gain +0.4 dB |
| `super_boost_2.mp3` | 1.34 s | -1.2 dBFS | 1 ms | -10.8 dBFS | 387 Hz | +0.1 dB | trim 50 ms, natural end, 30 ms fade, gain +0.5 dB |

### thruster_loop

11 takes, 110.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Steady sci-fi mech thruster hum, constant smooth jet engine drone` | `z0qzqc56sjncP0j4jEw2` | `eleven_text_to_sound_v3` | 3.0 s / 0.5 / on | t1 `Br0qIvmDmqnSqh2rLKte` → **thruster_loop_1**<br>t2 `dHQRYM2yxZPw0HitPJc3`<br>t3 `yolEfNGcSYjLFRdGpHIe` → **thruster_loop_2** |
| v2: `Steady sci-fi jet thruster, constant airy rushing hiss over a smooth engine hum` | `noQmdhtFGPvF9oMIABbm` | `eleven_text_to_sound_v3` | 3.0 s / 0.6 / on | t4 `TkYwgXYrGhYk9mkgBEQt`<br>t5 `pAY52jhzXzcHS1uOVrFT`<br>t6 `IcBis9O2X57tesf6UYOI`<br>t7 `MMsqc2EiUrvSAR8nfqIS` |
| v3: `Sci-fi spaceship engine idle, steady turbine whine with a soft jet hiss` | `FYcdvxh4FGiGV0j043pc` | `eleven_text_to_sound_v3` | 3.0 s / 0.6 / on | t8 `tForI14MclUboYWfnNPh`<br>t9 `YhbJph8nVCLoFCZEw0Sg`<br>t10 `HeWTAfMlYDc388R8YBV3`<br>t11 `MGb9OLtPDusWFnccSPDD` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `thruster_loop_1.mp3` | 3.00 s | -1.1 dBFS | 0 ms | -10.6 dBFS | 732 Hz | -0.3 dB | gain +5.6 dB, no crossfade, wrap-padded |
| `thruster_loop_2.mp3` | 3.00 s | -1.3 dBFS | 0 ms | -6.2 dBFS | 69 Hz | -0.6 dB | gain +13.0 dB, no crossfade, wrap-padded |

### well_fall

15 takes, 110.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Descending sci-fi whoosh plunging into a vortex, pitch dropping down into a deep rumble` | `7f1siQ47eyYXEiCgZ411` | `eleven_text_to_sound_v3` | 2.2 s / 0.5 / off | t1 `hAgU6UPg4qtqaDU7nHMI`<br>t2 `mRrS0haPlq1RKsPoSDgD`<br>t3 `GOZ6twbZXF6W9n93CfbW` → **well_fall_1** |
| v2: `Long falling whoosh, pitch sweeping steadily downward into a deep sub rumble, sci-fi vortex` | `IfUNkpuD6AujecxQpr2i` | `eleven_text_to_sound_v3` | 2.2 s / 0.6 / off | t4 `GgTSiyA2iz6oKpjXPe8b`<br>t5 `wfsEwbi0IClLytawkTdP`<br>t6 `X1uDq2cyWHmAM7QaEOxA`<br>t7 `W5U1w2jjD3ZqNjoyX1R9` |
| v3: `Sci-fi whoosh falling away down a deep shaft, pitch dropping from high to low, mono` | `c7XFtzW95YWHsePx7RDn` | `eleven_text_to_sound_v3` | 2.2 s / 0.6 / off | t8 `qGjX6rmfh2TSG2hBsxz5`<br>t9 `yxe7qNpnwmncqjToFiob`<br>t10 `asuZ4s1fvx06HYVFEiCs`<br>t11 `vLvOaiARBeenP6r9WV2S` |
| sfx-v2: `Descending sci-fi whoosh plunging into a vortex, pitch dropping down into a deep rumble` | `ieGBKKq9IvReYJSVctLL` | `eleven_text_to_sound_v2` | 2.2 s / 0.5 / off | t12 `MqfJBuuTK61x73wLMqxb`<br>t13 `gUjgShN16RgKaCgCehnf`<br>t14 `cOkS905GoMqNtftRreqy` → **well_fall_2**<br>t15 `sdPdGqj1i5aM2rDzjXlc` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `well_fall_1.mp3` | 2.07 s | -1.3 dBFS | 0 ms | -15.5 dBFS | 2266 Hz | -3.0 dB | trim 0 ms, natural end, 30 ms fade, gain -0.2 dB |
| `well_fall_2.mp3` | 2.06 s | -1.3 dBFS | 1 ms | -6.0 dBFS | 142 Hz | +1.3 dB | trim 0 ms, natural end, 30 ms fade, gain -0.8 dB |

### well_flash

7 takes, 58.3 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Deep sub-bass boom with a bright shimmering crystalline burst, sci-fi energy flash` | `e4cBTsmNKNz9jZ5oSabK` | `eleven_text_to_sound_v3` | 2.5 s / 0.5 / off | t1 `FWJGg9ekgoFS7nLgwE0k`<br>t2 `E8w6PO6WwRGOB3QOEuPe` → **well_flash_1 (boom)**<br>t3 `TANhvyWFhj1UQFgvMtZx` |
| v2: `Bright shimmering crystalline energy burst with sparkling high chimes over a deep sub boom` | `xLqiZJi9T3TLpYA9pfjb` | `eleven_text_to_sound_v3` | 2.5 s / 0.6 / off | t4 `8zPOcteqA216aMEZS0QX` → **well_flash_2 (boom)**<br>t5 `18Nu0NBPZ3D5dRcgLL04`<br>t6 `ojj2ys5VM8ZaRl2tsZUz`<br>t7 `d7xrcd3eACLpT7VC9iIS` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `well_flash_1.mp3` | 2.10 s | -1.3 dBFS | 0 ms | -10.4 dBFS | 1022 Hz | -0.8 dB | trim 0 ms, cut at 2.10 s, 600 ms fade, gain +0.3 dB |
| `well_flash_2.mp3` | 1.84 s | -1.3 dBFS | 0 ms | -10.6 dBFS | 2046 Hz | +0.3 dB | trim 0 ms, natural end, 30 ms fade, gain +1.3 dB |

### well_flash_shimmer

4 takes, 26.7 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| shimmer layer: `Bright crystalline shimmer burst, sparkling glassy energy chime` | `hlDxsaCi1Ln16zEGIuwz` | `eleven_text_to_sound_v3` | 2.0 s / 0.6 / off | t1 `F2RuvqtTtA1ryZ9q1UpT` → **well_flash_1 (shimmer)**<br>t2 `6lnafYecRo9aE68RpURK` → **well_flash_2 (shimmer)**<br>t3 `qUzLOqMTyuonhP5iFHPm`<br>t4 `3eWq1oQLippg56aiCPFw` |

### vortex_ambience

7 takes, 350.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Low cosmic drone, slow swirling wind and distant electric crackle, deep space vortex ambience` | `y5ClYTTmvo7VlsbDVG1o` | `eleven_text_to_sound_v3` | 15 s / 0.5 / on | t1 `XEa6cKgLtLb1kV6vLqph`<br>t2 `5qMnZH3ag8fa3hO5QivU` → **vortex_ambience_1**<br>t3 `cCSz5Tp7Ywerv0AeVl9m` |
| v2: `Deep space vortex ambience, low swirling wind drone with occasional distant electric crackles, steady` | `WIFKCt912YLPQYv1mDnH` | `eleven_text_to_sound_v3` | 15 s / 0.6 / on | t4 `4LuPemZDgbJHJ9Jip35A`<br>t5 `YfGULc4glg0mbEKEtUos`<br>t6 `fNPcGgcdSFVnQyXFpL0K`<br>t7 `vvWK8FytViSHiqR9A61H` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `vortex_ambience_1.mp3` | 14.50 s | -1.3 dBFS | 0 ms | -11.5 dBFS | 234 Hz | -1.7 dB | gain +11.7 dB, 0.5 s crossfade, wrap-padded |

### lightning_crackle

3 takes, 13.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Distant electric discharge, crackling lightning arc, sci-fi energy` | `Jl7d40rEgU1P61ncsFo6` | `eleven_text_to_sound_v3` | 1.3 s / 0.5 / off | t1 `YC6ov3GO6p8QTxoae7tY` → **lightning_crackle_2**<br>t2 `ffIl6JrIBfMKLPJh1E8P` → **lightning_crackle_3**<br>t3 `OnZXNEikhYVVJi5qIx7S` → **lightning_crackle_1** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `lightning_crackle_1.mp3` | 1.08 s | -1.2 dBFS | 2 ms | -16.7 dBFS | 5923 Hz | -1.3 dB | trim 67 ms, natural end, 30 ms fade, gain -0.6 dB |
| `lightning_crackle_2.mp3` | 1.12 s | -1.9 dBFS | 1 ms | -16.4 dBFS | 5918 Hz | -0.7 dB | trim 0 ms, natural end, 30 ms fade, gain +2.3 dB |
| `lightning_crackle_3.mp3` | 1.15 s | -1.4 dBFS | 0 ms | -16.7 dBFS | 5731 Hz | -2.8 dB | trim 0 ms, cut at 1.15 s, 300 ms fade, gain +2.8 dB |

### countdown_tick

3 takes, 5.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Clean calm synthetic pulse tick, single soft electronic blip` | `51mFXFgPJ4R6qdybiGkg` | `eleven_text_to_sound_v3` | 0.5 s / 0.5 / off | t1 `AmzwiMTnoAUbVM2BctML`<br>t2 `saN6J62e5raJ86cUDvSt` → **countdown_tick_1**<br>t3 `oCcJPHGiHJagVGd6gFsf` → **countdown_tick_2** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `countdown_tick_1.mp3` | 0.13 s | -1.3 dBFS | 0 ms | -9.8 dBFS | 1050 Hz | +0.0 dB | trim 0 ms, natural end, 30 ms fade, gain +1.7 dB |
| `countdown_tick_2.mp3` | 0.27 s | -1.3 dBFS | 0 ms | -8.8 dBFS | 523 Hz | -0.3 dB | trim 0 ms, natural end, 30 ms fade, gain +4.8 dB |

### engage

3 takes, 15.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Bold synthetic riser swelling into a punchy impact hit, sci-fi` | `5BD1L7Fz5l9a9DuvJuu4` | `eleven_text_to_sound_v3` | 1.5 s / 0.5 / off | t1 `8Vcwc1QP5G6wRG2n1IuP` → **engage_2**<br>t2 `bPM8NXwbRgfjBVgHOjsp`<br>t3 `hQqVuLkZzNUATUC6r9Ly` → **engage_1** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `engage_1.mp3` | 1.32 s | -1.5 dBFS | 3 ms | -11.4 dBFS | 1215 Hz | +0.1 dB | trim 102 ms, natural end, 30 ms fade, gain +0.6 dB |
| `engage_2.mp3` | 1.41 s | -1.1 dBFS | 2 ms | -12.3 dBFS | 782 Hz | -0.0 dB | trim 9 ms, natural end, 30 ms fade, gain +0.5 dB |

### round_win

3 takes, 18.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Short cool sci-fi synth stinger, shimmering electronic chord hit, clean` | `sro2MbXd6hhHCWP8nJ4c` | `eleven_text_to_sound_v3` | 1.8 s / 0.5 / off | t1 `82fAGWfM1SI9mL072bt8` → **round_win_1**<br>t2 `S4U7rOdRP0fbKmFQXlKr`<br>t3 `akdgVMEINd6MyPBYmU3h` → **round_win_2** |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `round_win_1.mp3` | 1.51 s | -1.0 dBFS | 0 ms | -14.3 dBFS | 2052 Hz | -0.6 dB | trim 0 ms, natural end, 30 ms fade, gain +1.7 dB |
| `round_win_2.mp3` | 1.39 s | -1.3 dBFS | 2 ms | -12.0 dBFS | 912 Hz | +0.2 dB | trim 0 ms, natural end, 30 ms fade, gain +1.2 dB |

### ui_move

3 takes, 5.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Soft synthetic UI tick, subtle short click, clean` | `D0g04n4O9zcvIhsUhrTY` | `eleven_text_to_sound_v3` | 0.5 s / 0.5 / off | t1 `XE6ATTldBe54HHKLV14J` → **ui_move_2**<br>t2 `x4n722pykPRjRZIE3KiT` → **ui_move_1**<br>t3 `8vZf2lsz5FZCjXp9i7iC` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `ui_move_1.mp3` | 0.18 s | -1.4 dBFS | 3 ms | -21.1 dBFS | 6313 Hz | -0.0 dB | trim 1 ms, cut at 0.18 s, 60 ms fade, gain +14.4 dB |
| `ui_move_2.mp3` | 0.18 s | -1.1 dBFS | 0 ms | -21.7 dBFS | 7828 Hz | +0.3 dB | trim 0 ms, cut at 0.18 s, 60 ms fade, gain +14.2 dB |

### ui_select

3 takes, 5.0 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Bright clean UI confirm blip, short rising synthetic chirp` | `RCKMw4no3KgLE9RHMZ94` | `eleven_text_to_sound_v3` | 0.5 s / 0.5 / off | t1 `KXAIRDL5zv3jirCpUD3q` → **ui_select_1**<br>t2 `TiRPH9B0SiDNaahiFbxQ` → **ui_select_2**<br>t3 `C5gXIpb61EG3OHpjUYzZ` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `ui_select_1.mp3` | 0.35 s | -1.2 dBFS | 0 ms | -9.8 dBFS | 2286 Hz | -0.2 dB | trim 0 ms, cut at 0.35 s, 100 ms fade, gain +4.5 dB |
| `ui_select_2.mp3` | 0.28 s | -1.2 dBFS | 2 ms | -13.9 dBFS | 3141 Hz | -0.1 dB | trim 47 ms, natural end, 30 ms fade, gain +5.3 dB |

### ui_back

16 takes, 26.7 credits.

| Prompt | Node | Model | Duration / influence / loop | Takes (generation ID → use) |
|---|---|---|---|---|
| v1: `Soft low UI cancel blip, short falling synthetic tone` | `v7mQAMGCbH0hhC6XPBZm` | `eleven_text_to_sound_v3` | 0.5 s / 0.5 / off | t1 `A2NXO0e44wipRCGCF1K2`<br>t2 `u3lY6rGfT6vZIBV20kWh`<br>t3 `8z3HLbidSsrdj3UAlPpx`<br>t4 `S5B74xvVR9fdzh4G1FIS` |
| v2: `Soft UI cancel blip, short descending two-tone synth beep, mid pitch, clean` | `qp0PEApzgulYgAS2KXGW` | `eleven_text_to_sound_v3` | 0.5 s / 0.6 / off | t5 `tOXwi1iPaOWq1d9xLxIH`<br>t6 `p2keiwlmGJJMSYDbpGO9`<br>t7 `32RCxcf32UX0nFlcmoQt`<br>t8 `D6xWqqJYAo04R8qlByqn` |
| v3: `Soft UI back blip, single short mid-low synth tone gently falling in pitch, clean, mono` | `Dy9KDg5WiAAjCMJ78ZLT` | `eleven_text_to_sound_v3` | 0.5 s / 0.6 / off | t9 `TGSjRpXYHMzmPUyglnbJ`<br>t10 `hvzpAoPAIRWAAqjNiv0R`<br>t11 `siOs4ULZ0Pnu2MXE2M8q`<br>t12 `4KEQpDgoCX3eobtWJuAg` |
| sfx-v2: `Soft UI back blip, single short mid-low synth tone gently falling in pitch, clean, mono` | `kTx1lFouqRIEK0JLvHlu` | `eleven_text_to_sound_v2` | 0.5 s / 0.6 / off | t13 `dhMZ3dLxqFCWsyMiKn9N` → **ui_back_1**<br>t14 `Brdm9j94YoqRcUdgPZR8`<br>t15 `1VqaFo23onhCxuqt27KV`<br>t16 `yhxoapozksgclECJI7cQ` |

| File | Length | Peak | Lead-in | Max 50 ms RMS | Centroid | L−R | Processing |
|---|---|---|---|---|---|---|---|
| `ui_back_1.mp3` | 0.30 s | -1.3 dBFS | 0 ms | -7.2 dBFS | 392 Hz | +0.7 dB | trim 0 ms, cut at 0.30 s, 80 ms fade, gain -0.4 dB |
