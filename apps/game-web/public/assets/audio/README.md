# Gravity Well audio

- `sfx/`: first-pass sound effects, ElevenLabs Sound Effects (2026-12-08). Prompts, takes, costs and licence notes: `art/review/sfx/PROVENANCE.md`.
- `announcer/`: the announcer, James's pick "cockpit robot": the designed Gravity Well – Cockpit AI voice (his own) blended with ElevenLabs' robot effect (2026-12-08). Details: `art/review/announcer/ai/PROVENANCE.md`.
- `music/`: the match music, James's picks from the first ElevenLabs Music round (2026-12-08): the Vanguard and Hollow themes and the battle theme. Details and loop points: `art/review/music/PROVENANCE.md`.

`src/view/audio/soundLibrary.ts` lists every file with its loudness trim; `soundDirector.ts` decides when they play. Re-measure a take's loudness when replacing it.
