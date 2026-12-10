# Pilot portraits

The HUD shows each fighter's portrait and swaps it by expression (src/view/pilotCards.ts):
`<character>/<expression>.jpg`, for the expressions focused, straining, fierce, hurt, desperate, shocked, triumphant and defeated. Any missing expression falls back to `standin.jpg` with a colour and framing treatment.

The drawn sets (`<expression>.jpg`, 256 px crops) are Shinkawa-style ink portraits, eight expressions each:

- Vanguard's pilot and the Hollow (Duelist), generated with Higgsfield (Seedream 5.5) on 2026-12-08;
- the Abyssal's pilot, the heavyset pilot from the concept doc, generated with ElevenLabs (Seedream 5.5) on 2026-12-09;
- the Void Seer's pilot, after the concept doc's young woman in an organic cockpit, generated with ElevenLabs (Seedream 5.5) on 2026-12-09 (provenance in art/reference/portraits/generated/PROVENANCE.md). Its set covers every expression, so it has no `standin.jpg`.
- the Bell's pilot, the young woman in the white gown from the opening, generated with ElevenLabs (Seedream 5.5) on 2026-12-09 (sources in art/reference/portraits/generated/bell-pilot/, provenance in art/reference/portraits/generated/PROVENANCE.md). Its set also covers every expression, with no `standin.jpg`.

The Abyssal's crops are the 1536 px square at (256, 128) of each 2048 px original, scaled to 256 px, which matches the framing of the other two sets. The exception is `focused`, cropped to the 1328 px square at (352, 160), because the expression edits came out slightly closer in than it; this keeps his head the same size when the HUD swaps between them. The full-size sources, alternates and provenance (model, prompt, job IDs, credits) are in art/reference/portraits/generated/.

The `standin.jpg` files are crops of the concept document's art (art/reference/concept/), which the document captions as AI generated: the ink pilot sketch for Vanguard and the Hollow's skull for Duelist. They are placeholders until the Shinkawa-style sets in art/reference/portraits/ are finished.

The Abyssal's `standin.jpg` is the eye cluster from its concept art (art/reference/abyssal/concept-abyssal-b.jpg), cropped by art/source/abyssal_sprite_v1.py. Its drawn set covers every expression, so the HUD no longer shows the stand-in.
