# Portrait provenance

Generated 2026-12-08 with the Higgsfield MCP server (`https://mcp.higgsfield.ai/mcp`) on the Higgsfield account of the AIM Claude Code profile (Starter plan; account email not recorded here). The account had 270 credits before this work and 231 after. That is **39 credits spent** on 26 jobs: 25 completed and 1 flagged and refunded. Every completed job is saved below.

All outputs are 2048x2048 PNG files, downloaded unaltered from the result URLs below. Each "Credits" figure is the amount the Higgsfield transaction log charged for that job.

## Source references

These were uploaded to Higgsfield as generation inputs. Both come from James's original concept document, which captions them as AI generated (see `art/reference/concept/README.md`).

| Higgsfield media ID | Local file | Uploaded URL |
|---|---|---|
| `6d0d1c30-ddac-4ae1-a556-023d43e68316` | `art/reference/concept/pilot-ink-young-man.jpg` | https://d2ol7oe51mr4n9.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/6d0d1c30-ddac-4ae1-a556-023d43e68316.jpg |
| `1236bbcd-d3b2-4fbb-bb1a-f9902846108f` | `art/reference/concept/mech-hollow-skull-biomech.jpg` | https://d2ol7oe51mr4n9.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/1236bbcd-d3b2-4fbb-bb1a-f9902846108f.jpg |

## Method

1. **Style test:** for each character, one `focused` candidate each from Nano Banana 2.1, GPT Image 2.6 and Seedream 5.5, all using the same prompt and reference image. Seedream 5.5 won for both characters.
2. **Expressions:** each kept expression is a Seedream 5.5 edit of that character's kept `focused` image, passed as the only reference by its Higgsfield job ID. This keeps the likeness, framing and scale.
3. The prompts name Yoji Shinkawa as a style reference. The licensing record should note that the outputs imitate a living artist's style.

## Other jobs (not kept)

- `e8896196-9959-4c62-ab5b-003583fc7fd3`: GPT Image 2.6, pilot `focused` style test (same prompt as `vanguard-pilot/focused.png`). Blocked by the safety filter ("nsfw" status). Charged 2 credits, then refunded 2: net 0.
- Two submissions were rejected before a job was created (concurrency limit of 4). They were resubmitted, so they have no job ID and no charge.

## Kept: Vanguard pilot (House Valenholm)

### `vanguard-pilot/focused.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** uploaded media `6d0d1c30-ddac-4ae1-a556-023d43e68316` = `art/reference/concept/pilot-ink-young-man.jpg`, role `image_references`
- **Job ID:** `3a37f8ac-48e9-4477-9333-ba81d865e7da`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144328_3a37f8ac-48e9-4477-9333-ba81d865e7da.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `0d21a83e5b30f278338d53b0aba63374a8a543a3e2c2e4b3c4db4b360bd120cf`
- **Note:** Style-test winner; base for all other pilot expressions.
- **Prompt (verbatim):**

  > Character portrait in the style of Yoji Shinkawa's Metal Gear Solid codec portraits and concept art: loose sumi-e ink brushwork, dry-brush strokes, ink splatter and drips, bold gestural linework, high contrast. Near-monochrome palette: warm ink black on an off-white rice-paper ground, with one restrained accent of cold steel blue. Subject: the same young man as in the reference image, keep his likeness: stern, short dark tousled hair, square jaw, intense heavy brows, straight nose. He wears organic biomechanical pilot armour with ribbed cockpit tubing at the collar. Head-and-shoulders bust, facing the viewer straight on, face centred and filling about 60% of the square frame. Expression: focused, calm and determined, eyes forward, mouth set. Plain empty background. No frame, no border, no text, no signature, no scanlines.

### `vanguard-pilot/straining.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `afffb72f-20d2-418b-82d4-5d636608ac58`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144535_afffb72f-20d2-418b-82d4-5d636608ac58.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `450fe465c1dba81943010fc252072af7dc587f06ecc92f0ab867e34b0e536085`
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale, head position and straight-on angle, face centred. Change only his expression to: straining with effort, teeth gritted and bared, jaw clenched, brows knotted hard, tendons standing out in his neck. No frame, no text, no scanlines.

### `vanguard-pilot/fierce.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `541aa6a8-a070-4507-9785-6fc7af171e7a`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144541_541aa6a8-a070-4507-9785-6fc7af171e7a.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `8fee62feda59a8cf7e273381fe0d6df4e853b73cba0b884342d5ae9702908293`
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale, head position and straight-on angle, face centred. Change only his expression to: a fierce battle shout mid-attack, mouth wide open yelling, brows driven down, eyes blazing, face tense with aggression. No frame, no text, no scanlines.

### `vanguard-pilot/hurt.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `b32b5d63-02c3-4842-9a1b-cfa1ed8700d4`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144544_b32b5d63-02c3-4842-9a1b-cfa1ed8700d4.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `3e04a4fee228fc4bce2fbf74b8a63f5d9dd4c5df2874dacabe538106f17b746f`
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale and head position, face centred. Change only his expression to: hurt and flinching from a hit, eyes squeezed shut, face screwed up in pain, teeth clenched, head tilted only slightly aside, a small cut on his cheekbone. No frame, no text, no scanlines.

### `vanguard-pilot/desperate.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `9e6063b8-492e-457d-ad1d-ba84da28a714`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144959_9e6063b8-492e-457d-ad1d-ba84da28a714.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `898419c63728043a00db773a99f018e63de3b7f0130225c68da4da1e56a5eb73`
- **Note:** Second take; first take was too mild (see alternates).
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale, head position and straight-on angle, face centred. Change only his expression to: desperate fear, eyes stretched wide with whites showing all round the irises, brows pushed up and pinched together, heavy streaks of sweat running down his forehead and cheeks, mouth open gasping, strands of damp hair stuck to his brow. No frame, no text, no scanlines.

### `vanguard-pilot/shocked.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `0c6efb0a-8eb2-4e0d-ba6b-41d34dcd1861`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144634_0c6efb0a-8eb2-4e0d-ba6b-41d34dcd1861.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `ccd944c9bedf61b59b9cec608cd1041f8ea0870fc48e7f20145354b6d01c3493`
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale, head position and straight-on angle, face centred. Change only his expression to: stunned shock, eyes wide open, brows shot up high, mouth hanging open. No frame, no text, no scanlines.

### `vanguard-pilot/triumphant.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `3a45c928-0f5c-4193-bb1a-aa8e516eb9a0`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144906_3a45c928-0f5c-4193-bb1a-aa8e516eb9a0.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `8ab9a3488026bca1ee9d2f7cd95590bfbcd20beb0fda03726a2a2e7cc27e7745`
- **Note:** Second take; first take read as a friendly smile.
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale, head position and straight-on angle, face centred. Change only his expression to: a fierce, savage victorious grin, lips pulled back baring clenched teeth, brows still low and hard, eyes narrowed and glaring with predatory triumph, not friendly. No frame, no text, no scanlines.

### `vanguard-pilot/defeated.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `51e46ef3-c8d6-4097-b409-890955076cef`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144858_51e46ef3-c8d6-4097-b409-890955076cef.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `fd0fdc65774168ef151efbb072f7d55d00684c0a7d1b39ec447c19dabe3a0a26`
- **Note:** Second take; first take looked down rather than closing the eyes.
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale and shoulders. Change only: his head bowed forward and down in defeat, both eyes fully closed, face slack and exhausted, a dark trickle of ink-black blood running from his hairline down his temple, hair falling over his brow. No frame, no text, no scanlines.

## Kept: The Hollow (Duelist)

### `hollow/focused.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** uploaded media `1236bbcd-d3b2-4fbb-bb1a-f9902846108f` = `art/reference/concept/mech-hollow-skull-biomech.jpg`, role `image_references`
- **Job ID:** `f8604225-6143-4a8c-a3b8-3a8cba603351`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144415_f8604225-6143-4a8c-a3b8-3a8cba603351.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `393750a9080e08613b705ef97c9fa630791538b43b519aa0b60e59d0fa820344`
- **Note:** Style-test winner; base for all other Hollow expressions.
- **Prompt (verbatim):**

  > Creature portrait in the style of Yoji Shinkawa's Metal Gear Solid concept art: loose sumi-e ink brushwork, dry-brush strokes, ink splatter and drips, bold gestural linework, high contrast. Near-monochrome palette: warm ink black on an off-white rice-paper ground, the bone touched with a thin rust-sepia wash, and one accent colour: ember orange-red glowing deep in the eye sockets and in a few fine cracks. Subject: the head of the creature in the reference image, redrawn in ink. It has no human face: an elongated, bulbous alien skull of rust-red bone and sinew, a smooth domed cranium swept back, deep dark eye sockets, a long narrow tapering jaw, a sinewy neck and shoulders of exposed sinew and bone plates. Head-and-shoulders bust, head turned slightly three-quarter toward the viewer, skull centred and filling about 60% of the square frame. Expression: focused, tiny ember pinpoints deep in the sockets, jaw shut. Plain empty background. No wings, no frame, no border, no text, no signature, no scanlines.

### `hollow/straining.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `76a9eebd-abef-454f-ac3c-6f9ae7b366c5`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144633_76a9eebd-abef-454f-ac3c-6f9ae7b366c5.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `7075c97515739700053f5b29867b841f9be7675cde08415f3d8fdbf1703aa5a1`
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep everything else identical: the same elongated bulbous rust-red bone skull with domed cranium, side knob, deep eye sockets and narrow tapering jaw; the same sinew neck and shoulders; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter; the same off-white paper ground and rust-sepia palette with ember orange-red as the only accent; the same head-and-shoulders framing, scale, head position and three-quarter angle. Change only: the narrow jaw clenched tight, sinews of the jaw and neck pulled taut, the embers in the eye sockets glowing brighter and larger. No frame, no text, no scanlines.

### `hollow/fierce.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `b0e9c567-0b11-41da-86b7-7228ab68543a`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144716_b0e9c567-0b11-41da-86b7-7228ab68543a.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `ff25867c49640d08584ff1043690ee45d4650f588dddbb4df899e49305fd32c4`
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep everything else identical: the same elongated bulbous rust-red bone skull with domed cranium, side knob, deep eye sockets and narrow tapering jaw; the same sinew neck and shoulders; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter; the same off-white paper ground and rust-sepia palette with ember orange-red as the only accent; the same head-and-shoulders framing, scale, head position and three-quarter angle. Change only: the narrow jaw dropped wide open in a roar, showing a dark maw lined with thin bone teeth, the eye sockets blazing with intense ember fire, ember light leaking through cracks in the skull. No frame, no text, no scanlines.

### `hollow/hurt.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `aced0f65-fbc2-45de-9df1-b2095c031dd9`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144746_aced0f65-fbc2-45de-9df1-b2095c031dd9.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `57f0a02fc4a61243a2d42738c8dfd64c7afe93a657518f97b53488204f77e5ea`
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep everything else identical: the same elongated bulbous rust-red bone skull with domed cranium, side knob, deep eye sockets and narrow tapering jaw; the same sinew neck and shoulders; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter; the same off-white paper ground and rust-sepia palette with ember orange-red as the only accent; the same head-and-shoulders framing and scale. Change only: the head jerked sharply aside as if struck, a fresh jagged crack splitting across the cranium with ember glow inside it, small bone chips and ink spatter flying off the impact, the socket embers squeezed down small. No frame, no text, no scanlines.

### `hollow/desperate.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `0d9aa5b7-4c22-4e4f-a1b1-a742f0479974`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144749_0d9aa5b7-4c22-4e4f-a1b1-a742f0479974.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `6ef496e2fd6c51f20143768282b1a556a8ceed19d702b54cf92d10d82263da36`
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep everything else identical: the same elongated bulbous rust-red bone skull with domed cranium, side knob, deep eye sockets and narrow tapering jaw; the same sinew neck and shoulders; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter; the same off-white paper ground and rust-sepia palette with ember orange-red as the only accent; the same head-and-shoulders framing, scale, head position and three-quarter angle. Change only: the embers in the eye sockets flickering low and dim, guttering almost out, the jaw slightly slack, the head drawn back defensively, ink drips running down the skull like sweat. No frame, no text, no scanlines.

### `hollow/shocked.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `8fa62067-75c6-4a91-98d8-cb9cfe741edd`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144957_8fa62067-75c6-4a91-98d8-cb9cfe741edd.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `8eb6b28daec777ce4c5536d48718fb000b23aeec72efcfd4a0276e8ed90a94b1`
- **Note:** Second take with a shape lock; first take drifted to a human skull.
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep the skull's exact shape unchanged: the long, elongated alien skull, NOT a human skull, with the high bulbous domed cranium, the knob on the side of the head, almond-shaped deep eye sockets and the long narrow tapering beak-like jaw. Keep the same sinew neck and shoulders, the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter, the same off-white paper ground and rust-sepia palette with ember orange-red as the only accent, and the same head-and-shoulders framing and scale. Change only: the head snapped back a little in shock, the long narrow jaw hanging open, and both eye sockets flaring wide with bright ember light spilling out. No frame, no text, no scanlines.

### `hollow/triumphant.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `7b6f1d9f-44f6-4fc4-a8b6-039651626834`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_145121_7b6f1d9f-44f6-4fc4-a8b6-039651626834.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `1c5168e25cf55ee45a44940c76db40c0c046a77705f8709aa64cf61fafde8d61`
- **Note:** Third take, kept because it is clearly distinct from `fierce`; the jaw reads closed-ish and the flame wisps are more painterly than ink.
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep the skull's exact shape unchanged: the long, elongated alien skull, NOT a human skull, with the high bulbous domed cranium, the knob on the side of the head, almond-shaped deep eye sockets and the long narrow tapering beak-like jaw. Keep the same sinew neck and shoulders, the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter, the same off-white paper ground and rust-sepia palette with ember orange-red as the only accent, and the same head-and-shoulders framing and scale. Change only: the head thrown back and tilted upward in gloating laughter, the long narrow jaw hanging wide open, ember fire roaring out of both eye sockets in flickering flame-like wisps, and a web of cracks across the dome glowing bright ember orange from within. No frame, no text, no scanlines.

### `hollow/defeated.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `f01cda6c-acdd-403a-820a-d10b1017782a`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144857_f01cda6c-acdd-403a-820a-d10b1017782a.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `0d656a1edd40071ae7b5dad7fc57d77b9a39d8876a455ff70170158b6f3e1621`
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep everything else identical: the same elongated bulbous rust-red bone skull with domed cranium, side knob, deep eye sockets and narrow tapering jaw; the same sinew neck and shoulders; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter; the same off-white paper ground and rust-sepia palette; the same head-and-shoulders framing and scale. Change only: the head bowed low and forward, the eye sockets completely dark and empty with the embers gone out, no glow anywhere, flakes of grey ash drifting off the skull, the cracks dark and cold. No frame, no text, no scanlines.

## Alternates: Vanguard pilot

### `vanguard-pilot/alternates/focused-nano-banana-2-1.png`

- **Model:** Nano Banana 2.1 (`nano_banana_2_1`, Google) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, **seed `41017`**, output PNG 2048x2048
- **Reference image:** uploaded media `6d0d1c30-ddac-4ae1-a556-023d43e68316` = `art/reference/concept/pilot-ink-young-man.jpg`, role `image_references`
- **Job ID:** `5b6a670b-bcc3-429e-90e0-f52274fdff6c`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144323_5b6a670b-bcc3-429e-90e0-f52274fdff6c.png
- **Credits:** 2
- **SHA-256 of saved file:** `bb6e8e366c9ef1eabb37654a2d7ff289d6b6b08101e413b266e4ef0d13c50f3f`
- **Note:** Style-test runner-up: framed too wide (face ~30% of frame).
- **Prompt (verbatim):**

  > Character portrait in the style of Yoji Shinkawa's Metal Gear Solid codec portraits and concept art: loose sumi-e ink brushwork, dry-brush strokes, ink splatter and drips, bold gestural linework, high contrast. Near-monochrome palette: warm ink black on an off-white rice-paper ground, with one restrained accent of cold steel blue. Subject: the same young man as in the reference image, keep his likeness: stern, short dark tousled hair, square jaw, intense heavy brows, straight nose. He wears organic biomechanical pilot armour with ribbed cockpit tubing at the collar. Head-and-shoulders bust, facing the viewer straight on, face centred and filling about 60% of the square frame. Expression: focused, calm and determined, eyes forward, mouth set. Plain empty background. No frame, no border, no text, no signature, no scanlines.

### `vanguard-pilot/alternates/desperate-take1.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `4646bf5d-5ee4-4e9c-9a34-f82c59d05c5d`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144538_4646bf5d-5ee4-4e9c-9a34-f82c59d05c5d.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `276c26a3ea7f33aa135c6b1bf937e1f0fbe858c1ea18720043fd02efb900f353`
- **Note:** Too mild at HUD size.
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale, head position and straight-on angle, face centred. Change only his expression to: desperate and afraid, eyes wide open, brows raised and drawn together, beads of sweat on his forehead and temples, lips parted, breathing hard. No frame, no text, no scanlines.

### `vanguard-pilot/alternates/triumphant-take1.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `bd24faed-80a6-4bce-8cb1-94800e135917`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144635_bd24faed-80a6-4bce-8cb1-94800e135917.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `3d7ecaf860e9a4cc7dac7d130fc3365d98c7765c5878ce054b6e2012da52f989`
- **Note:** Reads as a friendly smile.
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale, head position and straight-on angle, face centred. Change only his expression to: triumphant, a fierce wolfish grin showing his teeth, eyes narrowed with hard confidence. No frame, no text, no scanlines.

### `vanguard-pilot/alternates/defeated-take1.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `3a37f8ac-48e9-4477-9333-ba81d865e7da` (the kept `vanguard-pilot/focused.png`) as `image_references`
- **Job ID:** `8bc68e93-0152-43fd-950f-ad34c95ce54e`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144632_8bc68e93-0152-43fd-950f-ad34c95ce54e.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `3029fdd488b617c2f0e19ff2f98c4df357efdbf5b8ef14f38b820b462e78fe08`
- **Note:** Eyes look down rather than closed; less bowed.
- **Prompt (verbatim):**

  > Edit this ink portrait. Keep everything else identical: the same young pilot with the same face, short dark hair, square jaw and heavy brows; the same biomechanical armour, ribbed cockpit tubing and small steel-blue accent; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale and shoulders, face centred. Change only his expression and pose to: defeated, eyes closed, head bowed forward and down, exhausted, a thin trickle of blood from his hairline. No frame, no text, no scanlines.

## Alternates: The Hollow

### `hollow/alternates/focused-gpt-image-2-6.png`

- **Model:** GPT Image 2.6 (`gpt_image_2_6`, OpenAI) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, quality `high`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** uploaded media `1236bbcd-d3b2-4fbb-bb1a-f9902846108f` = `art/reference/concept/mech-hollow-skull-biomech.jpg`, role `image_references`
- **Job ID:** `4ec78776-df9a-433e-bb19-c843820c81e7`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144324_4ec78776-df9a-433e-bb19-c843820c81e7.png
- **Credits:** 2
- **SHA-256 of saved file:** `238453288bc8dc6b4a57d006ca6d352cc6eb157e493783a5a4a4ea0139e04eee`
- **Note:** Style-test runner-up: the loosest, most Shinkawa-like dry-brush, but the head sits small and off-centre.
- **Prompt (verbatim):**

  > Creature portrait in the style of Yoji Shinkawa's Metal Gear Solid concept art: loose sumi-e ink brushwork, dry-brush strokes, ink splatter and drips, bold gestural linework, high contrast. Near-monochrome palette: warm ink black on an off-white rice-paper ground, the bone touched with a thin rust-sepia wash, and one accent colour: ember orange-red glowing deep in the eye sockets and in a few fine cracks. Subject: the head of the creature in the reference image, redrawn in ink. It has no human face: an elongated, bulbous alien skull of rust-red bone and sinew, a smooth domed cranium swept back, deep dark eye sockets, a long narrow tapering jaw, a sinewy neck and shoulders of exposed sinew and bone plates. Head-and-shoulders bust, head turned slightly three-quarter toward the viewer, skull centred and filling about 60% of the square frame. Expression: focused, tiny ember pinpoints deep in the sockets, jaw shut. Plain empty background. No wings, no frame, no border, no text, no signature, no scanlines.

### `hollow/alternates/focused-nano-banana-2-1.png`

- **Model:** Nano Banana 2.1 (`nano_banana_2_1`, Google) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, **seed `52023`**, output PNG 2048x2048
- **Reference image:** uploaded media `1236bbcd-d3b2-4fbb-bb1a-f9902846108f` = `art/reference/concept/mech-hollow-skull-biomech.jpg`, role `image_references`
- **Job ID:** `709591c0-fa34-4a78-90c8-186993335dbd`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144320_709591c0-fa34-4a78-90c8-186993335dbd.png
- **Credits:** 2
- **SHA-256 of saved file:** `9442650ad576d61563554acbc7cb371200e0dd13a7387f7cc5e9be11426d6d00`
- **Note:** Style-test runner-up: xenomorph-like crest and teeth, less like the original skull.
- **Prompt (verbatim):**

  > Creature portrait in the style of Yoji Shinkawa's Metal Gear Solid concept art: loose sumi-e ink brushwork, dry-brush strokes, ink splatter and drips, bold gestural linework, high contrast. Near-monochrome palette: warm ink black on an off-white rice-paper ground, the bone touched with a thin rust-sepia wash, and one accent colour: ember orange-red glowing deep in the eye sockets and in a few fine cracks. Subject: the head of the creature in the reference image, redrawn in ink. It has no human face: an elongated, bulbous alien skull of rust-red bone and sinew, a smooth domed cranium swept back, deep dark eye sockets, a long narrow tapering jaw, a sinewy neck and shoulders of exposed sinew and bone plates. Head-and-shoulders bust, head turned slightly three-quarter toward the viewer, skull centred and filling about 60% of the square frame. Expression: focused, tiny ember pinpoints deep in the sockets, jaw shut. Plain empty background. No wings, no frame, no border, no text, no signature, no scanlines.

### `hollow/alternates/shocked-take1-humanlike.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `a195c11b-79e8-4835-95dc-64fef4326d46`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144747_a195c11b-79e8-4835-95dc-64fef4326d46.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `43a734cb0f59628b70e32178789b9795931399462781d876bbfdfeaff7864304`
- **Note:** Drifted off-model toward a human skull.
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep everything else identical: the same elongated bulbous rust-red bone skull with domed cranium, side knob, deep eye sockets and narrow tapering jaw; the same sinew neck and shoulders; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter; the same off-white paper ground and rust-sepia palette with ember orange-red as the only accent; the same head-and-shoulders framing and scale. Change only: the head snapped back in shock, the narrow jaw falling open, the eye sockets flaring wide with bright ember light. No frame, no text, no scanlines.

### `hollow/alternates/triumphant-take1-humanlike.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `12988c53-50f7-478a-962d-f8cd530e5c69`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_144823_12988c53-50f7-478a-962d-f8cd530e5c69.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `8a974593029c0ec550b9e063714289fdcbb24b0ec7facdf5752992ab3c5174f7`
- **Note:** Drifted off-model toward a human skull.
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep everything else identical: the same elongated bulbous rust-red bone skull with domed cranium, side knob, deep eye sockets and narrow tapering jaw; the same sinew neck and shoulders; the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter; the same off-white paper ground and rust-sepia palette with ember orange-red as the only accent; the same head-and-shoulders framing and scale. Change only: the narrow jaw thrown open as if cackling with laughter, head tilted slightly back, the embers roaring bright in the eye sockets and glowing through fine cracks in the skull. No frame, no text, no scanlines.

### `hollow/alternates/triumphant-take2-close-to-fierce.png`

- **Model:** Seedream 5.5 (`seedream_5_5`, ByteDance) via Higgsfield `generate_image_batch`
- **Settings:** resolution `2k`, aspect_ratio `1:1`, output PNG 2048x2048; no seed parameter exposed
- **Reference image:** Higgsfield job `f8604225-6143-4a8c-a3b8-3a8cba603351` (the kept `hollow/focused.png`) as `image_references`
- **Job ID:** `d7b80a1f-dd8a-4daf-b79e-3a2e20a5644d`
- **Result URL:** https://d8j0ntlcm91z4.cloudfront.net/user_3BtbOMYjGNJBqi7UnnYo91s8x9v/hf_20261208_145017_d7b80a1f-dd8a-4daf-b79e-3a2e20a5644d.png
- **Credits:** 1.5
- **SHA-256 of saved file:** `41ac516bd5fa85606cb9365f15f9bd8bab6fe6183765d52b36fc3362c58e4061`
- **Note:** On-model, but nearly identical to `fierce`. Use it if open-jawed laughter matters more than telling the two apart.
- **Prompt (verbatim):**

  > Edit this ink portrait of the alien skull creature. Keep the skull's exact shape unchanged: the long, elongated alien skull, NOT a human skull, with the high bulbous domed cranium, the knob on the side of the head, almond-shaped deep eye sockets and the long narrow tapering beak-like jaw. Keep the same sinew neck and shoulders, the same Yoji Shinkawa sumi-e ink style with dry-brush strokes and splatter, the same off-white paper ground and rust-sepia palette with ember orange-red as the only accent, and the same head-and-shoulders framing and scale and three-quarter angle. Change only: the long narrow jaw thrown open as if cackling with laughter, thin bone teeth showing, the embers roaring bright in both eye sockets and glowing through fine cracks in the cranium. No frame, no text, no scanlines.

## Credit check

The 25 saved files (16 kept, 9 alternates) account for 39 credits. The GPT pilot job's net cost was 0. The total matches the account balance change of 270 → 231 = 39.

## What is committed

The repository holds 1024 px JPEG copies (quality 90) of the 16 kept portraits, `<character>/<expression>.jpg`, made with Pillow's Lanczos filter. The 2048 px PNG originals and the alternates are kept locally and ignored by git (see `.gitignore`); the result URLs and SHA-256 hashes above identify them. The game uses 256 px crops of the kept portraits in `apps/game-web/public/assets/pilots/`.

## Kept: the Abyssal's pilot (added 2026-12-09)

James chose the heavyset pilot from the concept document as the Abyssal's pilot on 2026-12-09. Higgsfield's sign-in had expired, so this set was made with the ElevenLabs MCP (`creative_generate_image`, the same Seedream 5.5 model). Everything is on the flow "Gravity Well – opening cutscene storyboard" (`7HEStLnaCAybJG3V2EB4`).

### Method

- **Settings:** `bytedance-seedream-5.5`, aspect ratio 1:1, resolution 2K, giving 2048 × 2048 PNGs. Each call made four variations; the kept one is listed and the rest are in `abyssal-pilot/alternates/` as `<expression>-take<n>.png`.
- **`focused`:** two references, wired to node `n9QTwh9MYhAGSzxihypo`:
  - for the likeness, `art/reference/concept/pilot-heavy-bald-man.jpg`;
  - for the style, framing and scale only, `vanguard-pilot/focused.png`, re-saved as a 1536 px JPEG.
- **The other seven:** each is an edit of the kept `focused` image. That image was pinned as asset node `mLeJJFWT60FnIsPqvJWS` and passed as the only reference.
- **Style wording:** these prompts describe the ink style without naming an artist. The style reference is the Vanguard portrait, whose prompt did name Yoji Shinkawa, so the licensing note above applies to this set too.

### Cost

- `focused`: 156.348 credits an image (two references), so 625.4 for the call.
- Each expression: 127.26 an image (one reference), so 509.0 a call and 3,563.3 for all seven.
- In total, 4,188.7 credits at list price. The account counter went from 36,707 to 42,411. That 5,704 also covers 1,527.1 for the opening's oil-lake keyframes, which leaves a measured 4,177 for the portraits.

### Kept portraits

| Expression | Node | Kept take | Generation | SHA-256 of `abyssal-pilot/<expression>.png` |
|---|---|---|---|---|
| focused | `n9QTwh9MYhAGSzxihypo` | 3 | `kyAVcRbJG8odtjlZsD2f` | `c0156208f0abd2c7fbb86c0fd5a0ccfe3a6a88b760c5717bad12baab69a971cc` |
| straining | `HyKsRks1wb19NtPwvclM` | 4 | `joAu7GoyZwNaRdfbHsgS` | `849729ff6297b10601793674fba4ef38975e68b6b359ec3e8c548b6a1f886a3b` |
| fierce | `WV02ZdI36cYqMbOVkqey` | 2 | `sND5Hkm6DV0nAV8xK2tL` | `646ee0081f2af1c44095155639fc5204a51603fc9da44994b5310e9275ebde41` |
| hurt | `BIpNzWdTSLxdLKKQ0MoT` | 2 | `fcAUCyNBXeXGo2TmfWS9` | `dd4cdc669e2e33ee79436f92adddaa29d94f585fc53f2538b76f982966d1e86f` |
| desperate | `nAXw5den2JAR4Ox4kLCU` | 1 | `YI0HiUbJZlYKkiTPnmJk` | `dbac84eb0bc9731bfc8c43fedf0b21da8587b31c5228cb2d9ff50088d03fe86e` |
| shocked | `oEVJPAStmdarN0060VFO` | 2 | `U7vrARtuvYkmWtMMYIq7` | `eb1a6bef9eb38d1caf32385a2a47428f36dc09f1755298cbdfbf86a4a4d2b261` |
| triumphant | `F3VnpLBhl5Qdk9OyaPkW` | 4 | `URLS7dmfPZozN5mFzh1t` | `10a9b9ad9df5ea4c2d091950bc485f3e1c1cc6782da472c37c939b7295b48a1a` |
| defeated | `EV9adtzQU13UAgJnXDPZ` | 1 | `wWEdEElLQC53fnU6LEda` | `ab7913122a39b82144d7ae25c45ea0fa578e602ebffa75b4a044d2297703b0d3` |

The alternates' generation IDs can be read from each node's history on the flow.

### Prompts (verbatim)

**`focused`:**

> Use the first reference image only for the man's face, head and build, and keep his likeness. Use the second reference image only for the drawing style, the paper, the framing and the scale. Character portrait in loose sumi-e ink brushwork: dry-brush strokes, ink splatter and drips, bold gestural linework, high contrast. Near-monochrome palette: warm ink black on an off-white rice-paper ground, with one restrained accent of sea-green. Subject: the same massively obese, bald man as in the first reference: a huge pale bald head, heavy brow ridge, small hooded heavy-lidded eyes, broad flat nose, thick sagging jowls and a double chin, a downturned mouth. He wears a dark ribbed biomechanical pilot suit with thick segmented cables coiled at the collar and a round port at the centre of the chest. Head-and-shoulders bust, facing the viewer straight on, face centred and filling about 60% of the square frame. Expression: focused, cold and contemptuous, heavy-lidded eyes forward, mouth set. Plain empty background. No frame, no border, no text, no signature, no scanlines.

**The expression edits** all begin:

> Edit this ink portrait. Keep everything else identical: the same massively obese bald man with the same face, heavy brow, hooded eyes, broad flat nose and sagging jowls; the same dark ribbed biomechanical suit, coiled cables and round chest port with its small sea-green accent; the same loose sumi-e ink style with dry-brush strokes and ink splatter; the same off-white paper ground; the same head-and-shoulders framing, scale, head position and straight-on angle, face centred. Change only his expression to: …

and end "No frame, no text, no scanlines." Two prompts shorten the framing clause:
- `hurt` drops "and straight-on angle".
- `defeated` ends the keep list at "the same head-and-shoulders framing, scale and shoulders" and opens its change with "Change only:".

The changes:
- **straining:** straining with effort, teeth gritted and bared, jowls trembling, brows knotted hard, veins standing out on his bald scalp and temples.
- **fierce:** a fierce, cruel roar mid-attack, mouth wide open, brows driven down, eyes blazing, jowls shaking.
- **hurt:** hurt and flinching from a hit, eyes squeezed shut, face screwed up in pain, teeth clenched, head tilted only slightly aside, a small cut on his bald scalp.
- **desperate:** desperate fear, his small eyes stretched wide with whites showing all round, brows pushed up and pinched together, heavy streaks of sweat running down his bald scalp, jowls and cheeks, mouth open gasping.
- **shocked:** stunned shock, eyes wide open, brows shot up high, mouth hanging open, jowls slack.
- **triumphant:** a slow, cruel, self-satisfied smile, thick lips curled up at one corner, heavy-lidded eyes narrowed with contempt and pleasure, chin raised slightly, gloating and not friendly.
- **defeated:** his head bowed forward and down in defeat, both eyes fully closed, face slack and exhausted, a dark trickle of ink-black blood running from his bald scalp down his temple.

### What is committed

As for the other sets:
- 1024 px JPEG copies (quality 90, Lanczos) are in `abyssal-pilot/<expression>.jpg`.
- The 2048 px originals and the alternates stay local.
- The game's 256 px crops (quality 85) are in `apps/game-web/public/assets/pilots/abyssal/`. Each is the 1536 px square at (256, 128). The exception is `focused`, cut from the 1328 px square at (352, 160) so its scale matches the edits, which came out slightly closer in.
