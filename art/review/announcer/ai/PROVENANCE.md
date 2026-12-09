# Announcer voice candidates, round two (calm synthetic AI): provenance

Generated 2026-12-08 for Gravity Well review. James's note on round one (arena, kombat, herald): "Not
sure I like any of them in practice, maybe a more synthetic and calm voice like a sci-fi AI or
something." This round gives four calm, synthetic announcer candidates, plus one effected variant,
each reading the same 13 lines as round one with full stops in place of exclamation marks. Nothing
here is wired into the game. Round one's files in `../` were not touched.

## Summary

| | `cockpit/` | `system/` | `oracle/` | `starship/` |
|---|---|---|---|---|
| Take on the brief | Calm female mech-cockpit AI: smooth, precise, faintly digital | Androgynous starship computer: low-mid, flat, measured, buzzy electronic timbre | Serene, otherworldly synthetic intelligence: soft, warm, slow | Male "space computer" system voice from the library |
| Voice | Gravity Well – Cockpit AI | Gravity Well – System AI | Gravity Well – Oracle AI | Sigma Centauri - AI Robot |
| Voice ID | `QglAlUJH10mp2YBnmED6` | `GbmJhi2dSyyP3eQKBAaT` | `Hlvzaevv634RdX0B6riB` | `bAq8AI9QURijOtmeFFqT` |
| Source | Designed (Voice Design, saved to James's account) | Designed (saved to James's account) | Designed (saved to James's account) | ElevenLabs Voice Library (professional) |
| Model | `eleven_v4` | `eleven_v4` | `eleven_v4` | `eleven_v4` |
| Audio tags | `[calm]` | `[calm] [monotone]` | `[serene]` | `[calm]` |
| ElevenLabs flow | "Gravity Well announcer – AI cockpit" `XFnqU1rJneyBV8yRpsXd` | "… – AI system" `mfey0wGTjtG4ZQHrYAdf` | "… – AI oracle" `6uA7jxT62HiAlxv4UZcI` | "… – AI starship" `6yJDAMQ9TPuRqioPitqa` |
| Median pitch of chosen takes | 175 Hz | 143 Hz | 163 Hz | 130 Hz |
| Mean speech level | −18.9 dBFS | −19.1 dBFS | −19.4 dBFS | −23.7 dBFS (about 4.5 dB quieter; match at integration) |
| Share of energy above 1.5 kHz | 0.13 | 0.38 (bright, buzzy) | 0.11 | 0.04 (dark) |

**Extra variant, `cockpit_robot/`:** the cockpit clips run through ElevenLabs' Audio Effects `robot`
filter, then blended back with the dry voice at 60% dry and 40% robot, level-matched to the dry clip.
See [Effect variant](#effect-variant-cockpit_robot) below.

- **Tools:** the hosted ElevenLabs MCP server (`creative_list_voices`, `creative_design_voice`,
  `creative_save_designed_voice`, `creative_generate_speech`, `creative_get_flow_run_status`,
  `creative_transcribe_audio`, the Audio Effects node and `account_get_usage`), signed in to James's
  own ElevenLabs account (Starter).
- **Model:** `eleven_v4` for every final clip, the same as round one. One credit per character,
  including the tag text, as reported per generation. See [Credits](#credits) for a discrepancy.
- **Settings:** default voice settings for every clip, with no `stability`, `similarity` or `speed`
  overrides. Each prompt is the candidate's tag or tags, then the line as written. Every call made
  two takes, the default.
- **Output from ElevenLabs:** MP3, 44.1 kHz, 128 kbps CBR, mono, with an ID3 tag carrying C2PA
  content credentials. The `cockpit_robot` clips are re-encoded at 192 kbps. See below.

## Voices added to James's account

Voice slots went from **0 of 10 to 3 of 10**. These are the only changes to his voice list. Nothing
was edited or deleted.

1. **Gravity Well – Cockpit AI** `QglAlUJH10mp2YBnmED6`
2. **Gravity Well – System AI** `GbmJhi2dSyyP3eQKBAaT`
3. **Gravity Well – Oracle AI** `Hlvzaevv634RdX0B6riB`

Sigma Centauri is a library voice used by ID. It was not added to the account.

## Voice design

All three designs used `creative_design_voice` with model `eleven_ttv_v3` and the defaults
(guidance scale 5, loudness 0.5, enhance on), language `en`. The preview text was the 13 lines
themselves, 136 characters:

> Round one. Round two. Final round. Engage. Launch. Dunk. Parry. Break. Clash. Perfect. Vanguard wins. The Hollow wins. Lost to the Well.

Each round returned three previews at 136 credits per round. All nine previews are in
`_design_previews/<candidate>/p<index>_<generated_voice_id>.mp3`, so James can hear the timbres
that were not picked. Saved voices keep the preview ID as their voice ID.

**cockpit** (kept preview 1, `QglAlUJH10mp2YBnmED6`; discarded `9pv0x2yBfycFvPQXofC1`, `uZGQI4Inp4DOrUkvyuRn`)

> A calm female onboard AI in a mech cockpit. Smooth, precise and unhurried, with a cool, composed mid-range tone and crisp, clean diction. Clearly synthetic: a faint digital sheen, very even pitch, perfectly steady rhythm, no breathiness. Clear and pleasant, never shouting. Neutral accent, clean studio audio.

It was picked by measurement: the brightest and crispest of the three previews (1.5 kHz+ share 0.10
against 0.07), with the smoothest pitch movement and the tightest pacing.

**system** (kept preview 1, `GbmJhi2dSyyP3eQKBAaT`; discarded `Aa2Xm7qxWfjrh3cniPlD`, `mj8aN0kt9cuSA58xVT0B`)

> An androgynous synthetic system voice for a starship's central computer. Low-to-mid pitch, flat and measured, with minimal inflection and precise, evenly spaced words. Distinctly machine-like and impassive, with a subtle electronic resonance, yet clear and easy to understand. Calm and unhurried, never emotional or loud. Neutral accent, clean studio audio.

All three previews measured as heavily processed, and the pitch tracker struggled on them. To
check intelligibility, each preview was transcribed with Scribe (`eleven_scribe_v1`). Previews 0
and 1 transcribed word-perfect. Preview 2 came back as "**Vandard** wins". Preview 1 was kept for
its androgynous 136 Hz pitch, its bright electronic timbre and its tighter pacing. Preview 0
measured oddly (most frames read as unvoiced or high) and is the more extreme alternative.

**oracle** (kept preview 1, `Hlvzaevv634RdX0B6riB`; discarded `rgCunk3Ojo7YJvMUWzVk`, `GehpphYuw1l7HdbFA9Vy`)

> A serene, otherworldly synthetic voice, like an ancient cosmic intelligence speaking from the heart of a glowing violet vortex. Soft, warm female timbre with a gentle airy shimmer and a faintly artificial, harmonic resonance. Slow, graceful and composed, calm and reassuring, never loud. Neutral accent, clean studio audio.

It was picked for the steadiest pitch of the three (SD 2.4 against 2.6 and 3.5 semitones).
Preview 0 is clearer and brighter. Preview 2 is the darkest and slowest, at 27 s against 21 s.

No description names or imitates a specific character or actor.

## Library search

The searches were AI computer, robot, android synthetic, the `robotic` descriptive, spaceship,
ethereal, system with `calm`, and futuristic. All were English. The notable hits:

- **Sigma Centauri - AI Robot** `bAq8AI9QURijOtmeFFqT`, used as `starship`. Its description reads
  "a calm, futuristic AI system voice with a classic space-computer tone… Ideal for spaceship
  announcements, onboard computers… Inspired by classic science-fiction computer voices." It
  gives the set a male voice and the most "ship's computer" register.
- **Female Humanoid - Futuristic** `ZD29qZCdYhhdqzBLRKNH`: "clear, articulate female AI assistant
  voice with a futuristic, slightly robotic tone." Its preview has by far the flattest pitch
  measured in this round, an SD of 0.7 semitones. It is the obvious next try if James wants
  *more* synthetic. It was not used here because it overlaps `cockpit`.
- Also seen: "Vector - Tec Voice" `NoiYxL9g25M4orC8Q0ls` (slightly robotic male tech assistant),
  "Ezra - Voice of AI Itself" `NoLUBf40dkvyOmP4uxfh` (neutral, lightly emotive, less synthetic),
  "Humanoid Neutral RBT" `VukfMVtvHInVUWoMNPiQ` (monotone, mechanical), "The Curator"
  `gJ4a5qWqzRc6NDQT0dIz` (flat, precise, unsettling), "Retro Robot" `ZEcx3Wdpj4EvM8PltzHY`
  (1950s robot) and the "AGEIS-7" family (androgynous British AI).

**Model check for Sigma Centauri.** Its creator recommends `eleven_v3`. The `round_1` pilot ran on
both models. On `eleven_v3` it came out 10–13 dB louder (−10.7 and −13.3 dBFS speech RMS) and
more projected, with a drawn-out "one". On `eleven_v4` it was −23.4 dBFS and calmer. `eleven_v4`
was kept so all four candidates share one model. The unused v3 takes are `wMnFn5gD0Y6uHsPgKqJO` and
`L81kxzGHBmfzrTklgLr8`. Its library preview is much brighter than what v4 produced, so v3 may
bring back more of its processed character.

## Licence

- **cockpit, system, oracle:** designed with ElevenLabs Voice Design on James's own account. These
  are his voices, not third-party library voices, so no creator can withdraw them. Use of the
  generated audio follows his ElevenLabs plan terms. Paid plans, Starter included, carry a
  commercial licence. Confirm against the current terms before release.
- **starship (Sigma Centauri):** a community or professional Voice Library voice. Before it ships,
  read its Voice Library page for usage terms and the notice period, because a library voice can be
  withdrawn by its creator. Its description says it is "inspired by classic science-fiction
  computer voices". Listen for any closeness to a specific famous film computer before using it.
- **cockpit_robot:** the same licence as `cockpit`. The Audio Effects node is an ElevenLabs
  processing step and added no third-party material.

## How takes were chosen

There was no listening pass, as in round one. Takes were measured with Blender 5.2's bundled audio
module (`aud`) and NumPy. The measures were speech level, peak, speech bounds at −50 dBFS, speech
segments, energy above 1.5 kHz, and an autocorrelation pitch track. Because the brief is *calm and
even*, the rule inverts round one's: **for each line, keep the take with the smaller pitch spread**.
That is the interquartile range of pitch in semitones, with octave errors folded back into ±6
semitones because the buzzy `system` timbre fools the tracker. Ties within 0.3 semitones go to the
shorter, tighter read.

Before ranking, takes were dropped if they clipped (none did), had more separate bursts than the
line has words, did not fall silent before the end of the file, or ran more than 1.5 times the
length of the other take. This removed two `starship` takes, one each for `round_1` and `break`.
Each had low-level sound running to the end of the file.

**Intelligibility:** only the three `system` design previews were transcribed. The final clips
were neither transcribed nor listened to. A listening pass is the next step.

## Post-processing of the clips in `cockpit/`, `system/`, `oracle/` and `starship/`

- **Lossless trim:** each clip is cut on MP3 frame boundaries (1,152 samples, about 26 ms) with no
  re-encode. Lead-in is 0.080–0.105 s. Tail after the −50 dBFS point is 0.094–0.138 s.
- **Accuracy:** the trimmed clips decode identically to the ElevenLabs originals after the first
  frame (difference −143 dBFS or lower). In the first, lead-in frame the difference is −70.7 dBFS
  or lower.
- **ID3 and C2PA:** the original tag and C2PA manifest were dropped, as in round one, because the
  signature no longer matches trimmed audio. A plain ID3v2.3 tag replaces them, with the line, voice
  name, voice ID, model, prompt, generation ID and flow ID.
- **`_source/<candidate>/<line>.mp3`:** the untouched ElevenLabs downloads of the chosen takes, with
  valid C2PA credentials.
- **Levels:** no gain was applied. `starship` sits about 4.5 dB below the others.

## Effect variant (`cockpit_robot/`)

- **Effect:** ElevenLabs Audio Effects (`eleven_audio_effects`), `filter_preset_id: robot`, no
  room, no noise, distance 0. It cost 0 credits. The 13 trimmed cockpit clips were joined into one
  WAV with 1 s gaps, uploaded to the cockpit flow and run through one Audio Effects node
  (`Z3VMTbn8N3lGjeDLGV6X`, generation `ElhIo1xeurLMJZlAKINM`). The result was aligned back to the
  dry audio by cross-correlation (offset 14 samples) and cut back into lines. The untouched effected
  file is `_source/cockpit_robot/robot_filter_pass_all_lines.mp3`.
- **Why a blend:** the preset is heavy, not subtle. Dry-to-wet waveform correlation is only
  0.07–0.46 per line, and it roughly doubles the spectral centroid. To get a "faint sheen", each
  line is 60% dry plus 40% robot (gain-matched first), then matched back to the dry clip's speech
  level.
- **Format:** re-encoded by Blender's `aud` (ffmpeg) at 192 kbps, 44.1 kHz, mono, with the same
  plain ID3v2.3 tag fields plus the effect settings. Lead-in and tail are about the same as the dry
  clips: lead 0.085–0.120 s, tail 0.084–0.133 s. Peaks are at or below −4.0 dBFS.
- **Reference:** `reels/cockpit_robot_full_all_lines.mp3` is 100% robot, to show the far end of
  the dial. It is a reel only, with no per-line clips.

## Reels (`reels/`)

These are audition copies only, not for shipping. They were re-encoded by Blender at 192 kbps.

- `<candidate>_all_lines.mp3` for `cockpit`, `system`, `oracle`, `starship` and `cockpit_robot`:
  the 13 lines in order, with 0.6 s gaps.
- `cockpit_robot_full_all_lines.mp3`: the 100% robot reference.
- `compare_by_line.mp3`: for each line in turn, cockpit, system, oracle, starship, then
  cockpit_robot, with 0.6 s between voices and 1.2 s between lines (about 2 minutes).

## Credits

| | Credits |
|---|---|
| Account before (Starter plan) | 2,492 of 90,000 used |
| **Account after** | **6,118 of 90,000 used** |
| **This round, by account** | **3,626** (budget 6,000) |

The costs the tools reported per call add up to **2,857**:

| Item | Reported credits |
|---|---|
| Voice design: 3 rounds of 3 previews | 408 |
| Scribe transcription of the 3 system previews (estimate said about 7 each, actual 115–125 each) | 357 |
| Pilot `round_1`: 4 candidates plus Sigma on `eleven_v3`, 2 takes each | 196 |
| Full sets, 12 more lines each, 2 takes: cockpit 396, system 660, oracle 444, starship 396 | 1,896 |
| Audio Effects `robot` pass | 0 |

That leaves **769 credits the account shows that no tool reported**. Usage stayed at 6,118 across a
quiet spell of several minutes, so billing was not lagging and nothing else was running in that
window. The cause is unknown. Possibilities include the transcriptions billing above their reported
price, or the two queue-rejected oracle requests (59 credits) being charged. Check the ElevenLabs
usage page if it matters.

## Per-line record

"IQR" is the folded pitch spread in semitones that decided each pick. The chosen take is listed
first, then the other take. All prompts used `eleven_v4`.

### cockpit (Gravity Well – Cockpit AI, `[calm]`)

| File | Prompt | Chosen | Other take | IQR chosen / other |
|---|---|---|---|---|
| `round_1.mp3` | `[calm] Round one.` | `4ObMGQC2UsMp1YJzebt6` | `6RL6FlJ06NO3tP7pjBaF` | 4.03 / 4.33 |
| `round_2.mp3` | `[calm] Round two.` | `JenHCtaOk7pzbaWBi19r` | `hOIbz49FVNHB1lyRcfKr` | 4.45 / 4.67 |
| `final_round.mp3` | `[calm] Final round.` | `zHQiwUNd97jJMyZHP35b` | `yC4DVxRHb9Xrh9P9L7sG` | 4.63 / 5.15 |
| `engage.mp3` | `[calm] Engage.` | `bloHfOBgmbc3ReI0plC9` | `BqrgeXHDkavGvoPlugGx` | 2.53 / 3.13 |
| `launch.mp3` | `[calm] Launch.` | `maqWdOjeEbqHvTaIugyl` | `SKSMR1stebHGuvH3XPKt` | 3.50 / 4.03 |
| `dunk.mp3` | `[calm] Dunk.` | `AtOEMW5Z1orza6a1aJBI` | `jeUwDg4u1dzuYZ0J91Cz` | 3.74 / 5.04 |
| `parry.mp3` | `[calm] Parry.` | `HMXrGuC4NwU640TuQfIo` | `Xf5upLGrh2gCQvVxdzM4` | 2.93 / 3.55 |
| `break.mp3` | `[calm] Break.` | `sye9yuWIMne02Gi9Hzpe` | `qQhO319eSKAQGe206sf6` | 3.06 / 6.25 |
| `clash.mp3` | `[calm] Clash.` | `t4FrZ6Sh7PImWhKMyC8L` | `OM1JE9OwDgBqFzP20Hcf` | 4.64 / 5.52 |
| `perfect.mp3` | `[calm] Perfect.` | `lepxcHvfZwxzr01cNkdv` | `zO2IbFn1dAPJUEfre5UW` | 2.14 / 3.16 |
| `vanguard_wins.mp3` | `[calm] Vanguard wins.` | `gMIOiQjMjzBrK3m7ZNNc` | `p1Q4fGGfc0NHJYuKlRSU` | 4.49 / 5.17 |
| `hollow_wins.mp3` | `[calm] The Hollow wins.` | `Sk4s6wHWFlSiplDA7kLx` | `9H8eniSomyeyet7nvEDW` | 2.30 / 4.15 |
| `lost_to_the_well.mp3` | `[calm] Lost to the Well.` | `0Q16pu32M0dZmqFqDS4X` | `SD6NCE3YClAbdddphUtJ` | 1.39 / 1.99 |

### system (Gravity Well – System AI, `[calm] [monotone]`)

| File | Prompt | Chosen | Other take | IQR chosen / other |
|---|---|---|---|---|
| `round_1.mp3` | `[calm] [monotone] Round one.` | `frAjKAbCIs0zNTZELnSC` | `yYXv0PL03rGBVhnSE0r6` | 2.84 / 3.09 |
| `round_2.mp3` | `[calm] [monotone] Round two.` | `QXs4CQkDN8qK3X3MIq7l` | `11KM7R5bjtMNWFHyjwk1` | 3.30 / 3.55 |
| `final_round.mp3` | `[calm] [monotone] Final round.` | `IjGCVN0MG0K6nJOfoCzP` | `MbToAs73zM4d0Tew67BR` | 1.45 / 2.19 |
| `engage.mp3` | `[calm] [monotone] Engage.` | `hTiCSnUeqCD37Ecy2xQC` | `cc7WEoxVKj2xSmULnehg` | 2.46 / 2.59 |
| `launch.mp3` | `[calm] [monotone] Launch.` | `Qes54aRjvosZz3FBzLGb` | `z952OQlGRyNhnAyYe9NE` | 3.22 / 3.52 |
| `dunk.mp3` | `[calm] [monotone] Dunk.` | `HPUBFR7hqon4UILfpwZV` | `xvEyJdbx3oOyK7qsMWBs` | 2.73 / 7.67 |
| `parry.mp3` | `[calm] [monotone] Parry.` | `NCHBGqKjWTLqFN296eK6` | `xghPgcWHJahiz3mxuI2F` | 4.09 / 4.43 |
| `break.mp3` | `[calm] [monotone] Break.` | `fLZTu5a3mCBEXkHYpKXA` | `rMcgx8ydmoMRnSj3OWmg` | 3.83 / 7.15 |
| `clash.mp3` | `[calm] [monotone] Clash.` | `TryaEtmTz280nGaKkOzl` | `ePii1x6E68eg62pfzxKD` | 4.12 / 6.99 |
| `perfect.mp3` | `[calm] [monotone] Perfect.` | `Dd946GA2mClOSQvZ2VKh` | `F0NZQyd1Lp6JSrDwdBfv` | 3.10 / 5.39 |
| `vanguard_wins.mp3` | `[calm] [monotone] Vanguard wins.` | `ew7mAmsq9PNWTeflVYgh` | `WG8STZLkzp4br7zXNaXK` | 1.33 / 3.58 |
| `hollow_wins.mp3` | `[calm] [monotone] The Hollow wins.` | `YX5YeAp2y7y9FwTfVWuq` | `YrtURJ6CMpKtr0hhKZj8` | 2.33 / 2.44 |
| `lost_to_the_well.mp3` | `[calm] [monotone] Lost to the Well.` | `GnRyTUeypfHaY8gd9tgU` | `gybZXM3OkdTCI960vrIM` | 1.21 / 1.35 |

### oracle (Gravity Well – Oracle AI, `[serene]`)

| File | Prompt | Chosen | Other take | IQR chosen / other |
|---|---|---|---|---|
| `round_1.mp3` | `[serene] Round one.` | `SyrEDcdMO2SDehIqALNA` | `TCWrfj4ZTpur3NmeonIe` | 5.13 / 5.20 |
| `round_2.mp3` | `[serene] Round two.` | `3uHE3KYAHS37Zhb8mfU0` | `Ewqg4dJudrAR2PTAwajb` | 3.16 / 3.50 |
| `final_round.mp3` | `[serene] Final round.` | `0eCBdjDisk1JOVDklrjU` | `UfCnV5sDlVqC7wun8iPw` | 3.41 / 4.30 |
| `engage.mp3` | `[serene] Engage.` | `1oW4c9U1cVsScF8hOKQT` | `H0Pkub8R3TbXsfhg05Nz` | 3.33 / 4.38 |
| `launch.mp3` | `[serene] Launch.` | `SeOdCqCu7tZJVd9tbhii` | `ikSGYe3JuvteyHwmyzeW` | 3.32 / 4.37 |
| `dunk.mp3` | `[serene] Dunk.` | `WmOCNoxRC2L4010GSKuU` | `DIji2Xk7bpbBRCxi4fci` | 4.77 / 6.02 |
| `parry.mp3` | `[serene] Parry.` | `alwGNqTcB2106owRENr3` | `9J5uAgvysceTiAgEmcRu` | 2.06 / 2.17 |
| `break.mp3` | `[serene] Break.` | `JHCCMmR0TTMQ9s8TDr5o` | `LfU3c3rJ0cMkx26Sxgv7` | 2.93 / 3.21 |
| `clash.mp3` | `[serene] Clash.` | `jAf9895XRE0bnq3wTvgv` | `9Ej0uPKgrBcIJUInpUm6` | 5.62 / 5.82 |
| `perfect.mp3` | `[serene] Perfect.` | `44yEmPXENk4rhAbX0fDI` | `rBh1pEmth4I0fiBpPqF7` | 3.84 / 5.08 |
| `vanguard_wins.mp3` | `[serene] Vanguard wins.` | `cPSs3Ohytdrb6Scj3Gi3` | `ke7pIp9k2K04QdYzGEca` | 3.85 / 4.79 |
| `hollow_wins.mp3` | `[serene] The Hollow wins.` | `DaJ87yqY0qq0iNsnuJEp` | `NZVFp97QmVgC0Th2xFUg` | 2.73 / 3.25 |
| `lost_to_the_well.mp3` | `[serene] Lost to the Well.` | `FDyLEvBKVrFKEufYFEKc` | `DN5fe67fCbjpze2CWoMh` | 2.34 / 2.60 |

The oracle `round_2` pair, and the second `final_round` take, were re-queued after the first
requests were rejected by ElevenLabs' queue limit (HTTP 429). `final_round`'s second take
`UfCnV5sDlVqC7wun8iPw` was requested as a single take.

### starship (Sigma Centauri - AI Robot, `[calm]`)

| File | Prompt | Chosen | Other take | IQR chosen / other |
|---|---|---|---|---|
| `round_1.mp3` | `[calm] Round one.` | `tOVfdoOoHhCgHwD5lipi` | `IhZAONa9VbVs39k0WapJ` (dropped: sound ran to end of file) | 4.54 / 4.20 |
| `round_2.mp3` | `[calm] Round two.` | `Z2gHiQg1dZao3Cw5oI8F` | `M9zpeUdYV6z997BLlCGi` | 3.80 / 4.22 |
| `final_round.mp3` | `[calm] Final round.` | `LTPkxJd45zQIzwUquLGn` | `F2bPRz8pjpEU1YR3JyPA` | 3.27 / 3.80 |
| `engage.mp3` | `[calm] Engage.` | `onLwe3SKKWbWy46ylJRX` | `cC5qjvpRUQsstaLqMocP` | 2.08 / 2.73 |
| `launch.mp3` | `[calm] Launch.` | `mvq3uXKBYMWExaqcpUyU` | `LZJzE0wZuZgFDNV8jwhG` | 4.66 / 4.98 |
| `dunk.mp3` | `[calm] Dunk.` | `jpNUKx8gAln7iYaLoxlQ` | `GqUz08phtot30s5934rB` | 3.41 / 5.63 |
| `parry.mp3` | `[calm] Parry.` | `asFSDwKa1rwKbcnO8BeS` | `WI5ge08f75Sa6xWsNtTc` | 3.12 / 4.03 |
| `break.mp3` | `[calm] Break.` | `pnpe6a3lavJhcYpUC86h` | `NlrsByak62P8P5y16mKA` (dropped: extra burst running to end of file) | 5.52 / 4.18 |
| `clash.mp3` | `[calm] Clash.` | `9VTUz5UKeih4qzti5d3k` | `mwfxYOAAclEJhMSn4vxe` | 4.68 / 4.67 (tie, shorter read) |
| `perfect.mp3` | `[calm] Perfect.` | `JKWKkMExy1KuxKN1AyMX` | `AIx8rPRLKCgah808LKiJ` | 6.52 / 7.24 |
| `vanguard_wins.mp3` | `[calm] Vanguard wins.` | `fw4a5oGBISn3gdKTTrry` | `vwxr7iFUHselksA5tSKE` | 1.14 / 1.99 |
| `hollow_wins.mp3` | `[calm] The Hollow wins.` | `aKgxGxBwCH5NJDMQrhE6` | `wi0oymlT29G87d9rfPyQ` | 1.62 / 2.21 |
| `lost_to_the_well.mp3` | `[calm] Lost to the Well.` | `ytYW8ltaLk79qzSKUv5Y` | `jBcioyUZ6FpkWFdYwQzk` | 3.31 / 5.15 |

## Other ElevenLabs items made this round

- Flow "Gravity Well announcer – AI round, preview checks" `YM4ktqlJlXTpEf3lPtQ7`. It holds the three
  uploaded system previews, their three Scribe transcriptions, and one unrun transcription node
  (`KzDac09I02HTOqhsvM3w`) left by a zero-cost `estimate_only` call.
- On the cockpit flow: the uploaded joined WAV (asset `8gQLdmerH1lgCXOpLpNw`, node
  `znxpS7cOI40wKJ7dgVIU`) and the Audio Effects node `Z3VMTbn8N3lGjeDLGV6X`.

## Addendum, 2026-12-09: "The Abyssal wins."

James asked for an "Abyssal wins" line for the third fighter ("gen them"). It is made the same way as the shipped `cockpit_robot` lines. Files: `abyssal_wins/abyssal_wins.mp3` (also shipped in `apps/game-web/public/assets/audio/announcer/`), with the untouched downloads of both takes and both robot passes in `abyssal_wins/_source/`. "The Abyssal" is the working name; if James renames it, regenerate the line.

- **Voice and settings:** Gravity Well – Cockpit AI `QglAlUJH10mp2YBnmED6`, `eleven_v4`, default settings, prompt `[calm] The Abyssal wins.`, 2 takes. Speech node `W99qzIdabZ13xjJM6tqi` on the cockpit flow `XFnqU1rJneyBV8yRpsXd`: take 1 `TZsQPJHJkig6AI30fetB` (**kept**), take 2 `fEqAba3i6RRBnvKd0y4f`.
- **Pick:** the calm rule from this round, the smaller pitch spread. Take 1 had an interquartile range of 4.10 semitones against 4.53, with the same timing (speech 0.18–1.70 s) and level.
- **Robot pass:** Audio Effects (`eleven_audio_effects`, `filter_preset_id: robot`, distance 0) run on both takes, 0 credits: take 1 through the static node `1IzrXC2WlljHcZVtV2Kl` and the effects node `RIOhXBhenpSHCy1UCk19` (generation `2D9E3ujgBT262zOaRsE1`); take 2 through `MbHbiFcsFL2TIpFS4HMY` (`n79KtMtVfK72bX3r9SdY`).
- **Blend:** as for `cockpit_robot`: the robot pass aligned to the dry take by cross-correlation (19 samples), gain-matched by speech level, mixed 60 % dry and 40 % robot, matched back to the dry speech level. Trimmed to 0.09 s before the −50 dBFS speech start and 0.12 s after its end, with a 30 ms fade; 2,048 samples of silence pad the end (Blender's MP3 writer clicks on a file's last samples otherwise; see the SFX provenance addendum). Encoded by Blender's `aud` at 192 kbps mono, 1.81 s, peak −5.0 dBFS.
- **In game:** the `abyssal_wins` variant of the announcer sample, trim 1.603 (−20.1 to −16 dBFS over its active part, like the other lines), said after "Lost to the Well" when the Abyssal takes the match.
- **Intelligibility check:** Scribe (`eleven_scribe_v1`) transcribed the final clip as "The Abyssal Winds", and the dry take the same way. It also transcribes the shipped `hollow_wins.mp3` as "The hollow winds", so the "winds" is how this voice closes "wins", not a fault of this take. The three uploads and transcriptions are on the cockpit flow: final (asset `aWMjJgCQHpdYAzPy4DJB`, transcription node `M4RYf0YuQBFyoGiPx3HL`), dry take 1 (`imbgRy35IRth9dHrKjuY`, `Mzyf8kXlCsg9KociXtZs`) and the shipped Hollow line (`CLfoQFSLAaSG6TmoPsaU`, `yaU8ykqgnbQMAFOx0cX8`).
- **Cost:** 48 credits for the speech, 0 for the effects, 30 for the three transcriptions. With the 32-credit Reel catch (SFX provenance), the account went from 33,593 to 33,703 of 90,000 used.
