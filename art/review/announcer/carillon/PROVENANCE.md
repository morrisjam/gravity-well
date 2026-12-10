# "Carillon wins." announcer line

Recorded 2026-12-10, in the same way as "The Void Seer wins" (`art/review/announcer/void_seer/PROVENANCE.md`).

- Voice: Gravity Well – Cockpit AI (`QglAlUJH10mp2YBnmED6`), model `eleven_v4`, via the ElevenLabs hosted MCP on flow `XFnqU1rJneyBV8yRpsXd`.
- Prompt: `[calm] Carillon wins.`. There's no "The": Carillon is a proper name, like "Vanguard wins.", whereas "The Hollow", "The Abyssal" and "The Void Seer" are epithets.
- Speech node `5GWgdEwOCl4RFy44sk1T`, which made two takes:
  - Take 1: generation `zu9pnmD6EbX1geZhqEsm`, history `McTsZcfJdNcIn88ZoGOB`.
  - Take 2: generation `cA8IEesQkWhu2j2cKw9j`, history `eMpDRlE4Aiu4gcUBS9K5`.
- Robot blend: as for the shipped lines.
  - Effect: `eleven_audio_effects`, robot preset, distance 0, 0 credits. Static node for take 1 is `1n1NTKKfPWsmeKdYwgx4`.
  - Take 1: robot node `JYPRON9EHvPzb9rahsuI`, generation `yJRHS61QA7YceeswuMuN`.
  - Take 2: robot node `jRZTEaNCL4IgQanN8sDO`, generation `Rm9yVH4mRAiVO3EjVXFL`.
  - Mixing: the robot pass is aligned to the dry take and mixed in.
- Alignment: the old recipe took the argmax of |cross-correlation| over ±50 ms, which locked onto wrong and sometimes inverted lags for these takes. These takes use a coarse envelope lag (2 ms hop, ±50 ms), then the best *positive* waveform correlation within ±132 samples.
- Credits: carillon4 (2 takes × 1 credit per character). The total for both lines (Vigil and Carillon) was 78, measured with the subscription endpoint (66,325 → 66,403).

## Files

- `carillon_wins_take1.mp3` and `carillon_wins_take2.mp3`: the finished blends.
- `_source/`: the dry and robot passes for each take.
- `reel.mp3` and `reel.mp4`: the shipped Vanguard, Hollow, Abyssal and Void Seer lines, then take 1, take 2, and "Lost to the Well" with the pick.

## Pick: carillon5

Both Carillon takes read 3–4 semitones higher and flatter than the shipped lines.

- Take 1 is closer in pitch: 203 Hz with a 1.78-semitone spread.
- Its blend is also better aligned: lag −43 samples, correlation 0.317.

## In game

Take 1 is added as `apps/game-web/public/assets/audio/announcer/bell_wins.mp3`, with the line id `bell_wins` and `WIN_LINES` `bell: 'bell_wins'`.

- Its active part measures −19.1 dB, so it's trimmed with a gain of 1.429.
- `LINE_SECONDS` is 1.52.
