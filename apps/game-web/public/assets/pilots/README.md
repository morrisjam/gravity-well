# Pilot portraits

The HUD shows each fighter's portrait and swaps it by expression (src/view/pilotCards.ts):
`<character>/<expression>.jpg`, for the expressions focused, straining, fierce, hurt, desperate, shocked, triumphant and defeated. Any missing expression falls back to `standin.jpg` with a colour and framing treatment.

The drawn sets (`<expression>.jpg`, 256 px crops) are Shinkawa-style ink portraits generated with Higgsfield (Seedream 5.5) on 2026-12-08: Vanguard's pilot and the Hollow (Duelist), eight expressions each. The full-size sources, alternates and provenance (model, prompt, job IDs, credits) are in art/reference/portraits/generated/.

The `standin.jpg` files are crops of the concept document's art (art/reference/concept/), which the document captions as AI generated: the ink pilot sketch for Vanguard and the Hollow's skull for Duelist. They are placeholders until the Shinkawa-style sets in art/reference/portraits/ are finished.

The Abyssal has no drawn set yet, so all eight expressions use its `standin.jpg`: the eye cluster from its concept art (art/reference/abyssal/concept-abyssal-b.jpg), cropped by art/source/abyssal_sprite_v1.py.
