# Third fighter: concept images

Concept images for Gravity Well's third fighter, made on 2026-12-08 from James's brief: "I'd like to explore less humanoid designs: a squid-like design, or maybe something like a large head with projectiles, or anything else a bit unique." There are five directions. These are explorations, not approved designs; nothing here is canon until James picks a direction.

`third_fighter_sheet.png` shows every chosen take, one row per direction.

| File | Direction | Take |
|---|---|---|
| `abyssal_a.png` | 1. The Abyssal: squid, grappler | A: helm mantle, arms reaching forward |
| `abyssal_b.png` | 1. The Abyssal | B: lance-shaped ramming hunter |
| `oracle_a.png` | 2. The Oracle: giant head, zoner | A: cathedral-bell reliquary, violet |
| `oracle_b.png` | 2. The Oracle | B: crowned great-helm with a split visor, gold |
| `leviathan_a.png` | 3. The Leviathan: serpent, grappler or controller | A |
| `lantern_a.png` | 4. The Lantern: jellyfish, area control | A |
| `legion_a.png` | 5. The Legion: swarm, zoner or trapper | A |

## How they were made

- **Tool:** the ElevenLabs MCP `creative_generate_image`, all on one flow, "Gravity Well – third fighter concepts" (`KyYp7X3LrtmYu2Eg7gyV`, https://elevenlabs.io/app/flows/KyYp7X3LrtmYu2Eg7gyV).
- **Model:** `bytedance-seedream-5.5` with its defaults: 16:9 at 2K, giving 2720 × 1536 PNGs.
- **Variations:** each call ran at the server's default of four variations. One was picked per call and the other three are kept in `_variations/`.
- **Cost:** 98.172 credits per variation, so 392.688 per call. Seven calls cost 2,748.8 credits at list price. The account counter went from 30,849 to 33,593, a measured 2,744. The cap was 3,000.
- **Why seven takes, not ten:** at four variations per call, the stronger models were priced at 603–4,872 credits per call (`krea-3` 604, `gpt-image-2.6-sunburst` 762, `gemini-nano-banana-3` 814, `gemini-3-pro-image` 4,872). Seedream 5.5 was the cheapest model suited to detailed character art, and ten calls would still have cost about 3,927. So every direction got one take, and the two directions James named in his brief (the squid and the giant head) got a second, clearly different take.
- **Flow clutter:** the twelve price checks (`estimate_only`) each left an empty, never-run node on the flow. They cost nothing.
- **Style wording:** the prompts describe styles only. They name no artists, games or franchises.

## Images

### `abyssal_a.png`: the Abyssal, take A

- Model: `bytedance-seedream-5.5`
- Flow node: `axduVGmvTvDI8Il2mzKG`
- Chosen generation: `S9qOa3s7pXMOyI8O9YnE` (variation 3)
- Other variations: `tAYr24CDJ3ryWehVcwXM`, `RRZbQxiI7Di1WaKlmL33`, `I79lecZaANjB0KFx0cSg`
- Credits: 98.172 for this image, 392.688 for the run
- Date: 2026-12-08

Prompt:

> Character concept art of the Abyssal, an armoured cephalopod war-machine fighter, pulse-jetting forward with its mantle tilted toward the viewer. Its mantle is a hard gunmetal shell shaped like a knight's great helm, its medieval armour plates engraved with a heraldic house crest, with a row of jet vents along both flanks breathing teal light. Just below the mantle a single ring of glowing bioluminescent teal sensor slits circles the body. A cluster of eight segmented armoured tentacles streams behind like a cloak, and two much longer grappling arms reach forward, each ending in a hooked, spiked club. A deep sea-green energy core glows through the plate seams. Muted gunmetal and dark steel, with bioluminescent teal as the only accent colour. Rendered as a production concept painting in a bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, scratched and worn metal. Full figure in a dynamic three-quarter view, floating in zero gravity against a dark starfield with a faint swirling purple vortex glow behind it. Strong, instantly readable silhouette, centered with space around it. Gritty, biomechanical, sleek but imposing.

### `abyssal_b.png`: the Abyssal, take B

- Model: `bytedance-seedream-5.5`
- Flow node: `JhDvk3NVEvVuivlkaB3B`
- Chosen generation: `2bKy1TUaaauTSB9Meu9w` (variation 4)
- Other variations: `G7FdWdZ4OcRYGZLv1yMa`, `MC9aWkaAkZ4n7qcBvjKc`, `bcF0lyaP5v8LExw058vO`
- Credits: 98.172 for this image, 392.688 for the run
- Date: 2026-12-08

Prompt:

> Character concept art of the Abyssal, an armoured cephalopod war-machine shown as a ramming hunter, streaking diagonally across the frame like a thrown lance. Its mantle is long, narrow and pointed like a jousting helm, built from overlapping medieval armour plates engraved with a heraldic house crest, with two blade-like armoured fins swept back at its tip. A crown of round glowing sea-green eye lenses rings the base of the mantle. Jet vents along the mantle flare with sea-green exhaust. Behind, its segmented armoured tentacles are bundled tight into a long trailing streamer, and two much longer grappling arms whip forward and outward to snare, each ending in a hooked, barbed club. A sea-green energy core glows through the plate seams. Muted gunmetal and blackened steel, with deep sea-green as the only accent colour. Rendered as a production concept painting in a bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, scratched and worn metal. Full figure in a dynamic three-quarter view, floating in zero gravity against a dark starfield with a faint swirling purple vortex glow behind it. Strong, instantly readable silhouette, the whole body in frame. Gritty, biomechanical, sleek but imposing.

### `oracle_a.png`: the Oracle, take A

- Model: `bytedance-seedream-5.5`
- Flow node: `bRHhmKQgknHR9yQwbBcp`
- Chosen generation: `SVDVZ6GuYjjCrpZFPm8s` (variation 1)
- Other variations: `9C1JUjNCKVBuZiXvhzCh`, `O5FbqIbEa8WPbkZ43Czl`, `CJUyOaHvwttlrR6BIdlq`
- Credits: 98.172 for this image, 392.688 for the run
- Date: 2026-12-08

Prompt:

> Character concept art of the Oracle, a giant floating head with almost no body, hovering in a slow regal tilt. It is a huge reliquary helm shaped like a cathedral bell, crowned with a ring of tall gothic spires, its blackened iron surface built from medieval armour plates engraved with a heraldic house crest and gothic tracery. One great void eye fills its face: a deep black pupil ringed by glowing violet light, the only feature. Beneath the bell hang tangled cables, a short vestigial armoured spine and three swinging lantern-like censers trailing violet smoke. Four sharp violet crystal shards orbit around the helm at different distances, glowing, their points turned outward, ready to fire. Ominous, regal and uncanny. Tarnished iron and pewter, with violet as the only accent colour. Rendered as a production concept painting in a bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, scratched and worn metal. Full figure in a dynamic three-quarter view, floating in zero gravity against a dark starfield with a faint swirling purple vortex glow behind it. Strong, instantly readable silhouette, centered with space around it. Gritty, biomechanical, imposing.

### `oracle_b.png`: the Oracle, take B

- Model: `bytedance-seedream-5.5`
- Flow node: `qiFRYMrltv8cba1nUTrZ`
- Chosen generation: `ny2d212jPR357iS7yhGn` (variation 1)
- Other variations: `5WVVU7LHMtZcmQVxkcDM`, `f4gEi9Rl7WOYii8R2sHF`, `hwvgqG3H1dg9Yfs50XCm`
- Credits: 98.172 for this image, 392.688 for the run
- Date: 2026-12-08

Prompt:

> Character concept art of the Oracle, a giant floating head with almost no body, looming toward the viewer and tilted down. It is a colossal crowned great-helm reliquary of dark iron, wearing a crown of gilded blades, its medieval armour plates engraved with a heraldic house crest. The faceplate is split down the middle and swung open like the doors of a reliquary, revealing one great void eye inside: a black pupil ringed by burning gold light. Beneath the helm hangs a vestigial spine of armoured vertebrae draped with chains and small lantern censers, like a broken chandelier. Five long gold crystal shards orbit the helm in a ring like a halo, glowing and pointed outward, ready to fire. Ominous, regal and uncanny. Blackened iron and tarnished pewter, with gold as the only accent colour. Rendered as a production concept painting in a bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, scratched and worn metal. Full figure in a dynamic three-quarter view, floating in zero gravity against a dark starfield with a faint swirling purple vortex glow behind it. Strong, instantly readable silhouette, centered with space around it. Gritty, biomechanical, imposing.

### `leviathan_a.png`: the Leviathan, take A

- Model: `bytedance-seedream-5.5`
- Flow node: `4TwuPS27o0ens8REX6ZR`
- Chosen generation: `Az5SASNvDGZVpWUWxYhv` (variation 3)
- Other variations: `Ui3lcrrlSJ5U71VQPqF7`, `ujtXzbpCw4rFfJcoS9ri`, `1qRxORwDagI4wqGrAGG9`
- Credits: 98.172 for this image, 392.688 for the run
- Date: 2026-12-08

Prompt:

> Character concept art of the Leviathan, a long armoured space serpent coiling through zero gravity in a tight S-curve, its head lunging toward the viewer. Its body is a chain of overlapping gunmetal plate segments like a knight's articulated armour, each plate edged in bronze and engraved with a heraldic house crest, with paired thruster fins down its whole length venting ember-orange flame. A heavy horned head with swept-back horns and a split mandible clamp jaw opened wide, an ember-orange furnace glow inside the throat. Glowing ember-orange energy seams between the segments, and a burning energy core in its chest. Muted gunmetal and bronze, with ember orange as the only accent colour. Rendered as a production concept painting in a bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, scratched and worn metal. Full figure in a dynamic three-quarter view, floating against a dark starfield with a faint swirling purple vortex glow behind it. Strong, instantly readable silhouette, the whole coil in frame with space around it. Gritty, biomechanical, sleek but imposing.

### `lantern_a.png`: the Lantern, take A

- Model: `bytedance-seedream-5.5`
- Flow node: `Viy02gFkreSl0IaZehoF`
- Chosen generation: `WnPohWoMSGRGj5KyW6no` (variation 3)
- Other variations: `TIUPSD2o5gwEvVopO7MH`, `VLCYtWmQa5Ffkohc31TD`, `DstESdywmoY9gCuvEe3n`
- Credits: 98.172 for this image, 392.688 for the run
- Date: 2026-12-08

Prompt:

> Character concept art of the Lantern, an armoured jellyfish war-machine drifting upward. Its bell is a dome of ribbed dark steel with panes of smoky glass set between the ribs, like a cathedral lantern, its crown plate engraved with a heraldic house crest. A cold cyan light burns at its core and shines out through the glass. Below the bell hang dozens of long, fine stinging filaments glowing cyan and white-violet, drifting in curling lines, and four heavier segmented armoured tendrils tipped with hooked barbs. Small thruster vents ring the bell's rim. Eerie, beautiful and alien. Muted steel and smoked glass, with cold cyan as the only accent colour. Rendered as a production concept painting in a bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, scratched and worn metal. Full figure in a dynamic three-quarter view, floating in zero gravity against a dark starfield with a faint swirling purple vortex glow behind it. Strong, instantly readable silhouette, the whole length of the filaments in frame. Gritty, biomechanical, sleek but imposing.

### `legion_a.png`: the Legion, take A

- Model: `bytedance-seedream-5.5`
- Flow node: `kwTsenjJw2SNeOdfSlOU`
- Chosen generation: `yXKxRS7lLge4sqiHCOoZ` (variation 3)
- Other variations: `JjvqHu2XVxNBkg6ALM0Q`, `hwhEiz8ZblFif4415WZQ`, `VT2W0wVj5PXJ1jlyrdHJ`
- Credits: 98.172 for this image, 392.688 for the run
- Date: 2026-12-08

Prompt:

> Character concept art of the Legion, a swarm-bodied war-machine. At its centre floats an armoured reactor core shaped like a crowned heart, banded in tarnished brass, its plates engraved with a heraldic house crest, a crimson energy core glowing through vertical slits. Around it a halo of dozens of detached blade segments hovers in a loose ring, shaped like sword blades and armour plates. Some segments lock together into the rough shape of broad shoulders and two long clawed arms; others break away as small drones on crimson thruster trails, ready to fly out and re-form. Muted gunmetal and tarnished brass, with crimson as the only accent colour. Rendered as a production concept painting in a bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, scratched and worn metal. Full figure in a dynamic three-quarter view, floating in zero gravity against a dark starfield with a faint swirling purple vortex glow behind it. Strong, instantly readable silhouette, centered with space around it. Gritty, biomechanical, sleek but imposing.

## How each take reads

- **Abyssal A:** the knight's-helm mantle (visor slits, engraved crest) and the two hooked clubs read instantly, and the tentacles stream behind like a cloak. The "ring of eyes" came out as a visor slit, and the vent pods either side sit like pauldrons, so from the front it edges towards a hunched, helmeted figure.
- **Abyssal B:** the most original silhouette in the set: an arrowhead mantle with fins, a cluster of sea-green eye lenses, bundled tentacles and two whip arms with barbed hooks. The three big exhaust plumes make it read partly as a ship or torpedo rather than a creature, and there is some asteroid debris at lower left.
- **Oracle A:** the most faithful to its brief: a cathedral bell crowned with gothic spires, one violet void eye, a crest, cables, a vestigial spine, censers and four shards. The silhouette is unmistakable. It is front-on and static rather than a dynamic three-quarter view, the seam under the eye reads a little like a nose, and violet against the purple Well is low-contrast.
- **Oracle B:** a crowned great-helm with a hinged, part-open visor, a gold eye glowing in the dark inside and a lion crest. Five gold shards sit on a halo ring, with chains and censers hanging from a vertebral spine. Gold separates well from the Well. The opening reads as a raised visor rather than reliquary doors, the knightly helm brushes against Vanguard's motifs, and the spine runs off the bottom of the frame.
- **Leviathan A:** a strong, imposing coil: a horned head, a jaw open on a furnace glow, a chest core, bronze-edged crest plates and ember thrusters. It reads as a wyrm or dragon more than an eel, the jaw is a toothed maw rather than a mandible clamp, and the "fins" are mostly rocket nozzles.
- **Lantern A:** a clean, faithful design: a ribbed steel and glass dome with a cyan core, a crest medallion on the crown, rim vents, four barbed armoured tendrils and fine filaments. It is the least threatening of the set and reads as an elegant lamp more than a fighter. The filaments are mostly cyan-white, with little violet, and the dome echoes Oracle A's bell.
- **Legion A:** a crowned, crested heart with crimson slits, shoulders and clawed arms assembled from segments, a halo of swords and drones on red trails. It reads as a single figure even at thumbnail size. The assembled shoulders and arms make it the most humanoid of the set (a headless torso), and brass competes with crimson as a second accent.

## Variations worth a second look

All 28 generations are in `_variations/` as JPEG (quality 90), named `<direction>_<take>_<variation>_<generation id>.jpg`. The full-resolution PNGs are still on the flow.

- `legion_a_1`: the least humanoid Legion, a small heart floating in a storm of blades with detached claw arms. It is truer to "split off and re-form" but reads as debris at small scale.
- `leviathan_a_2`: the same design with more length and a clearer coil.
- `lantern_a_1`: a more dynamic, drifting three-quarter view with stronger white-violet filaments.
- `abyssal_a_2`: a sleeker mantle, more squid-like, with one club arm and one mace arm.
- `abyssal_b_3`: the ramming hunter with the crest engraving most visible.
- `oracle_a_2`: the bell with a bronze-trimmed faceplate shroud, more menacing.
