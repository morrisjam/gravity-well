# Gravity Well audio

- `sfx/`: first-pass sound effects, ElevenLabs Sound Effects (2026-12-08). Prompts, takes, costs and licence notes: `art/review/sfx/PROVENANCE.md` `reel_catch_*` (the Abyssal Reel catching) followed on 2026-12-09, and `void_step_vanish`/`void_step_arrive` (the Void Seer's Void Step, candidate "Air") on 2026-12-10: `art/review/sfx/void_step/PROVENANCE.md`.
- `announcer/`: the announcer, James's pick "cockpit robot": the designed Gravity Well – Cockpit AI voice (his own) blended with ElevenLabs' robot effect (2026-12-08). Details: `art/review/announcer/ai/PROVENANCE.md` "The Abyssal wins" was added the same way on 2026-12-09, and "The Void Seer wins" (take 2) on 2026-12-10: `art/review/announcer/void_seer/PROVENANCE.md`.
- `music/`: the music, James's picks from ElevenLabs Music round 2, composed section by section (2026-12-08): the Vanguard, Hollow and battle themes for matches, and two title takes for the menus, which alternate from one visit to the next. Details and loop points: `art/review/music/PROVENANCE.md` and `art/review/music/round2/loops.json`. The Void Seer's theme (`void_seer_theme`, take B, 2026-12-10): `art/review/music/void_seer/PROVENANCE.md` and `loops.json` there.

`src/view/audio/soundLibrary.ts` lists every file with its loudness trim; `soundDirector.ts` decides when they play. Re-measure a take's loudness when replacing it.
