# "Vigil wins." announcer line

Recorded 2026-12-10, in the same way as "The Void Seer wins" (`art/review/announcer/void_seer/PROVENANCE.md`).

- Voice: Gravity Well – Cockpit AI (`QglAlUJH10mp2YBnmED6`), model `eleven_v4`, via the ElevenLabs hosted MCP on flow `XFnqU1rJneyBV8yRpsXd`.
- Prompt: `[calm] Vigil wins.`. There's no "The": Vigil is a proper name, like "Vanguard wins.", whereas "The Hollow", "The Abyssal" and "The Void Seer" are epithets.
- Speech node `3upmPZ74KacnXPG0n1yD`, which made two takes:
  - Take 1: generation `ZpGgY1llh2NcH3bZ7YLt`, history `zLdUAqvKdGFwFJs2moxg`.
  - Take 2: generation `YzDDazK2Ibp41YnHZKU7`, history `s6MuiStVnORZbY8wC2VF`.
- Robot blend: as for the shipped lines.
  - Effect: `eleven_audio_effects`, robot preset, distance 0, 0 credits. Static node for take 1 is `9ZCHIL38HiKKF81fhChr`.
  - Take 1: robot node `CrKoAa4rM0ncahBqRqL9`, generation `tqo4usxJu1MwRtESRDjb`.
  - Take 2: robot node `0nb6shljtFx7ToYBTvYA`, generation `kGStPo77e9apBUoxaY18`.
  - Mixing: the robot pass is aligned to the dry take and mixed in.
- Alignment: the old recipe took the argmax of |cross-correlation| over ±50 ms, which locked onto wrong and sometimes inverted lags for these takes. These takes use a coarse envelope lag (2 ms hop, ±50 ms), then the best *positive* waveform correlation within ±132 samples.
- Credits: vigil4 (2 takes × 1 credit per character). The total for both lines (Vigil and Carillon) was 78, measured with the subscription endpoint (66,325 → 66,403).

## Files

- `vigil_wins_take1.mp3` and `vigil_wins_take2.mp3`: the finished blends.
- `_source/`: the dry and robot passes for each take.
- `reel.mp3` and `reel.mp4`: the shipped Vanguard, Hollow, Abyssal and Void Seer lines, then take 1, take 2, and "Lost to the Well" with the pick.

## Pick: vigil5

I compared the takes with the shipped lines, which have a median pitch of 165–184 Hz and a spread (pitch IQR) of 3.6–5.4 semitones.

- Take 2 measures 186 Hz with a 5.41-semitone spread. That almost matches the old "Vanguard wins" (184 Hz, 5.35 semitones).
- Its alignment is also the strongest (lag 584 samples, correlation 0.332). Take 1's is 0.181.

## In game

Take 2 replaces `apps/game-web/public/assets/audio/announcer/vanguard_wins.mp3`, keeping the `vanguard_wins` line id.

- Its active part measures −19.0 dB, so it's trimmed to −16 with a gain of 1.413.
- `LINE_SECONDS` is 1.37: the file length minus the 0.046 s encoder pad.
