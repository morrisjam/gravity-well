# Gravity Well audio

- `sfx/`: first-pass sound effects, ElevenLabs Sound Effects (2026-12-08). Prompts, takes, costs and licence notes: `art/review/sfx/PROVENANCE.md` `reel_catch_*` (the Abyssal Reel catching) followed on 2026-12-09.
- `announcer/`: the announcer, James's pick "cockpit robot": the designed Gravity Well – Cockpit AI voice (his own) blended with ElevenLabs' robot effect (2026-12-08). Details: `art/review/announcer/ai/PROVENANCE.md` "The Abyssal wins" was added the same way on 2026-12-09.
- `music/`: the music, James's picks from ElevenLabs Music round 2, composed section by section (2026-12-08): the Vanguard, Hollow and battle themes for matches, and two title takes for the menus, which alternate from one visit to the next. Details and loop points: `art/review/music/PROVENANCE.md` and `art/review/music/round2/loops.json`.

`src/view/audio/soundLibrary.ts` lists every file with its loudness trim; `soundDirector.ts` decides when they play. Re-measure a take's loudness when replacing it.
