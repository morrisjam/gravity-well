# Pilot portraits

The HUD shows each fighter's portrait and swaps it by expression (src/view/pilotCards.ts):
`<character>/<expression>.jpg`, for the expressions focused, straining, fierce, hurt, desperate, shocked, triumphant and defeated. Any missing expression falls back to `standin.jpg` with a colour and framing treatment.

The `standin.jpg` files are crops of the concept document's art (art/reference/concept/), which the document captions as AI generated: the ink pilot sketch for Vanguard and the Hollow's skull for Duelist. They are placeholders until the Shinkawa-style sets in art/reference/portraits/ are finished.
