# Opening cinematic: keyframes v0

These are storyboard keyframes for the treatment in `../README.md`, made on 2026-12-09. Each one shows the recommended summoning idea. They are explorations, not approved designs.

| File | Beat | Chosen take |
|---|---|---|
| `1a_vanguard_ruin.png` | Vanguard, James's Vigil: the clifftop ruin, near wall gone | variation 1 |
| `1b_vanguard_vigil.png` | Vanguard: kneeling before the tree (all four takes add a stray second figure in the background) | variation 4 |
| `1c_vanguard_mirror.png` | Vanguard: the mech rises beyond the cliff, in his pose | variation 3 |
| `1d_vanguard_call.png` | Vanguard: both look up at the sky | variation 2 |
| `2a_abyssal_oil_lake.png` | The Abyssal, James's Oil Lake: the wide shot | variation 1 |
| `2b_abyssal_rises.png` | The Abyssal: the pilot rises out of the oil | variation 4 |
| `2c_abyssal_surfaces.png` | The Abyssal: the machine surfaces behind him | variation 4 |
| `3_seer_sight.png` | The Void Seer, The Sight | variation 3 |
| `4_rite_clash.png` | The Rite: Vanguard against the Void Seer over the Well | variation 1 |
| `5_hollow_returns.png` | The Hollow comes back out of the Well | variation 4 |

All 48 variations, four per shot, are in `_variations/` as `<shot>_<n>.png`. The first Abyssal frame ("The Ink", `abyssal_<n>`) was superseded the same day by James's Oil Lake (`oillake`, `oilrise`, `oilsurface`). Likewise Vanguard's "Arming" (`vanguard_<n>`) was superseded by his Vigil (`vruin`, `vvigil`, `vmirror`, `vcall`).

The Vigil frames were the last ones generated. On 2026-12-09 James said not to spend credits storyboarding further shots: they go straight to Blender.

## How they were made

- **Tool:** ElevenLabs MCP `creative_generate_image` on the flow "Gravity Well – opening cutscene storyboard" (`7HEStLnaCAybJG3V2EB4`). Each call made the default four variations.
- **Model:** `bytedance-seedream-5.5`, 16:9 at 2K, giving 2720 × 1536 PNGs.
- **References:** each shot was conditioned on concept art already in the repo:

| Shot | Flow node | References |
|---|---|---|
| Vanguard | `naGW7UMLSmUlGOtcDwHb` | `art/reference/portraits/generated/vanguard-pilot/focused.png` (as a 1536 px JPEG) and `art/reference/concept/mech-vanguard-early-blue-lancer.jpg` |
| Abyssal | `HdVLsJLuQqjUyuKZHZSX` | `art/reference/concept/pilot-heavy-bald-man.jpg` and `art/reference/abyssal/concept-abyssal-b.jpg` |
| Seer | `xnTOdxDCBhZdMT0TsAIY` | `art/reference/concept/pilot-young-woman-organic-cockpit.jpg` and `art/reference/concept/mech-violet-biomech-energy-talon.jpg` |
| Rite | `lOpqD41t1MCKsb4iqFMo` | `mech-vanguard-early-blue-lancer.jpg` and `mech-violet-biomech-energy-talon.jpg` |
| Hollow | `9E2pEIGY2gashL2tv6h9` | `art/reference/concept/mech-hollow-skull-biomech.jpg` |
| Oil lake | `42EVs9BjXumptOhhNtyB` | none |
| Oil rise | `BQtiY55TtfEyHT7qGgRP` | `pilot-heavy-bald-man.jpg` |
| Oil surface | `WwEeFlAs5dLMvez1kMnb` | `pilot-heavy-bald-man.jpg` and `concept-abyssal-b.jpg` |
| Vigil: ruin | `P7fLWjeGfzlK3zV7hIdc` | the Vanguard pilot portrait |
| Vigil: kneel | `xhVQX0SLgtipBWlj9u7F` | the Vanguard pilot portrait |
| Vigil: mirror | `u1tYzsXLIIyR3DBSUhlX` | the pilot portrait and `mech-vanguard-early-blue-lancer.jpg` |
| Vigil: call | `SoQOD32VBka5VaULvocp` | the pilot portrait and `mech-vanguard-early-blue-lancer.jpg` |

- **Cost:**
  - Two references cost 156.348 credits an image, so 625.4 a shot; the Hollow, with one reference, cost 127.26 an image, or 509.0 for the shot.
  - The total is 3,010.6 credits at list price. The account counter went from 33,703 to 36,707, a measured 3,004.
  - The oil-lake shots, made later, cost 392.7 (no reference), 509.0 and 625.4: 1,527.1 credits.
  - The Vigil shots cost 509.0, 509.0, 625.4 and 625.4: 2,268.8 credits.
- **Style wording:** the prompts describe styles only. They name no artists, games, films or franchises.

## Generation IDs (variations 1–4)

| Shot | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| vanguard | `jS3hLez3bsvXpMNQd5DS` | `2hMwBrxauK9U1l7KWghi` | `S4Vq2DmQ5qaan2dymU8z` | `juWBIgNwD040pwgBWTRv` |
| abyssal | `nwXHnyWqjh3KKVt6S1bS` | `EsMB8fXU2cfDr6hLJ9kH` | `9FqfV15lilBO9njQbEvJ` | `HPLMeKPTthqfyWVvEqEd` |
| seer | `V5pukOoUewJVyEhh2fOw` | `fCCVELoA2pcmtlsVOmQc` | `kKlURHK6vRs1ccOHSzqh` | `n9roD6f0ggFtVq6ovQR6` |
| rite | `TxPvQINdQyeLRgH7VxeC` | `nkK2UL9JC5UOnfRBRIhe` | `j4jWBH3oQR7zbmJWc4Ua` | `EDcVZqQlzQt0dXLDDjde` |
| hollow | `qpitS2761RaWGCZaqo5U` | `KNZeWJ0p7BGzUO5iJlVe` | `pJnzsIZ0lntRk0Z0fqTi` | `kjRL0V6CT8CWLQuL8bag` |
| oillake | `I3DzygKeklrz65lcVi61` | `bkTQPIQzPBj2VYcHTR0G` | `RrTIAdXd1ab5mYWADfjx` | `6wFcnk8xwfjJtYd6xgjY` |
| oilrise | `Hjlx0r0G7ENihAUtAgg1` | `QFGqb5rp1vz1jJ4lriG5` | `BcFzCGTHzGW3UnaTAKMM` | `4u5SU3G8k1AwON8MIIBM` |
| oilsurface | `BoR2C0gj7RvpjijLWfnU` | `Lb4A7yS913lSoOhUnj45` | `Q34FlPfKXMkWgsBNPdkb` | `uHbNOkLcOlmq6ltSFTzR` |
| vruin | `oSkRykE6dEEFWtziKzPK` | `XBvlF5SlV5SvyHwbdtOU` | `hXnkCRWh5AlWNezGNKlJ` | `P9NEFEdWBI62SGZfBrlm` |
| vvigil | `QdZxjffHdhnKWqMdjmb3` | `Se4ZKpwb3YMa3VUFc6QZ` | `n25L2Dr3RgfrdicEX6sz` | `X1H7J7fBNkLtjBCIlEjD` |
| vmirror | `KCxc3GpXSamOZcsdYhni` | `WU9RinEXP0AxazZNuhxi` | `avdbU9afgLr7tD12jUE3` | `wZO7CSVt9ZJYLbqvWQGc` |
| vcall | `kl9FuLXgYFjc0XAoXs59` | `ECaz2AukoqcgagN6Hc7b` | `u95BTwJeIShkVRhzmQ6y` | `WJbf8OvuvjTs8y2ztjXV` |

## Prompts

Every prompt began "Cinematic keyframe from a pre-rendered CG opening movie, widescreen film still." and ended with the shared style line: "Bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, …". The full prompts are below.

**Vanguard.** Use the first reference image for the pilot's face and build, and the second for the war-machine's design. The pilot, a lean young knight-pilot with dark tousled hair and a hard, scarred face, in a fitted dark flight suit with segmented steel armour and ribbed cables, kneels on one knee in a vast vaulted hangar built like a cathedral nave, head bowed, gripping the haft of a lance with both hands; its blade tip ignites in a burst of golden amber light. Around and behind him, his giant armoured war-machine assembles itself around his body: huge deep-blue segmented armour plates with golden amber trim fly in from the darkness and lock together around him like squires arming a knight, a horned helm with wide, bulging, sharp amber eyes looms above, and one great segmented plate wing sweeps around him like a cape. Low angle, the pilot small at the centre of the swirl of plates. Cold blue-grey light through tall gothic windows, warm amber from the lance. Bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, dramatic chiaroscuro, scratched and worn metal. Gritty, biomechanical, medieval knight meets mecha. No text.

**Abyssal.** Use the first reference image for the pilot's face and build, and the second for the war-machine's design. The pilot, a massively obese, bald, pale man with a heavy brow, sagging jowls and a cold, contemptuous stare, wired into a dark ribbed suit by thick segmented cables, with a round port in the centre of his chest, sits enthroned and immobile in a pitch-dark chamber, sunk to his chest in a still pool of glossy black ink. Segmented armoured cables rise out of the ink like eels and bite into ports on his neck and chest. He raises one heavy hand with its thick fingers spread wide, and behind him in the darkness the enormous segmented armoured tentacles of his squid-like war-machine uncurl out of the ink in mirror image of his fingers, barbed and glistening, beneath a crown of round sea-green eye lenses opening one by one. Sea-green bioluminescent light from below is the only colour, against gunmetal, bone-white skin and black. Medium close-up, slightly low angle, menacing and decadent. Bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, dramatic chiaroscuro, scratched and worn metal. Gritty, biomechanical. No text.

**Seer.** Use the first reference image for the pilot's face and build, and the second for the war-machine's design. The pilot, a young woman with dark shoulder-length hair and a calm, severe face, in dark organic armour, stands in a ruined star observatory open to space, tying a dark cloth blindfold over her eyes with both hands. Through the cloth a single eye-shaped glow of violet light burns at the centre of her brow. Far behind her, through the broken observatory dome, her war-machine hangs in the starfield: a dark green and violet winged bio-mech with bat-like membrane wings spread, clawed feet, a violet energy blade along one forearm, and one single great violet eye in its helm opening at the same moment. Cold starlight, violet glow, a faint swirling purple vortex on the horizon. Composition: her in profile in the right foreground, the war-machine distant but huge on the left. Bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, dramatic chiaroscuro. Eerie, calm, uncanny. No text.

**Rite.** Use the first reference image for the left war-machine's design and the second for the right one's. Two giant armoured war-machines clash in zero gravity above a vast swirling purple-and-black gravity well vortex. On the left, a heavy knightly mech in deep-blue segmented armour with golden amber trim, a horned helm with wide, bulging amber eyes, one great segmented plate wing flared behind it, drives a lance with a golden energy tip straight forward. On the right, a dark green and violet winged bio-mech with bat-like membrane wings and one single glowing violet eye catches the lance on a violet energy blade along its forearm. A white-gold shockwave bursts where they meet, shattering armour fragments and sparks. Below them the well glows and spirals inward. Dynamic diagonal composition, extreme motion, speed lines, both machines locked at full strength. Bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, scratched and worn metal. Gritty, biomechanical, medieval knight meets mecha. No text.

**Hollow.** Use the reference image for the creature's design. Seen from just above the churning surface of a vast purple-and-black gravity well vortex: a rust-red, skull-headed bio-mech rises slowly out of the vortex light toward the viewer. One long bone-clawed hand grips the edge of the light; ribbed bone and exposed sinew glisten; ragged bat-like membrane wings are still folded tight and drip dark matter. Only the bone skull is clearly lit, tilted up to stare straight at the viewer; its empty eye sockets have just flared with two small ember-red points of light. Medium close-up from slightly below, the skull large in frame, everything else falling into shadow. Almost no light except the cold violet vortex glow and the ember eyes. Silence, dread, something that should not have come back. Bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, deep black shadows. No text.

**Oil lake.** Extreme wide establishing shot of a vast, mirror-still lake of black crude oil stretching to the horizon under a low, bruised violet-black sky, a faint swirling purple vortex glowing on the horizon. Jagged black stalagmite spires and tall basalt towers rise straight out of the oil, slick and glistening, some broken, some leaning. Far in the distance, colossal science-fiction drilling rigs stand out on the oil like gothic cathedrals of blackened steel: spired derricks clad in riveted medieval armour plating engraved with heraldic crests, ribbed biomechanical pipes plunging into the oil like roots, rows of round sea-green lights and tall gas flares burning. The flares and green lights reflect in long streaks across the glossy black surface. Huge scale, enormous emptiness, utter stillness. Gunmetal, black and oily iridescence, with sea-green and flare orange as the only lights. (Shared style line.) Gritty, biomechanical, ominous. No text.

**Oil rise.** Use the reference image for the man's face and build. Low angle right at the surface of a vast lake of black crude oil: a massively obese, bald, pale man with a heavy brow, sagging jowls and a cold, contemptuous stare rises slowly up out of the oil, his bald head and heavy shoulders already clear, the oil now at his chest. Thick glossy crude sheets off his pale scalp and face in black ropes and streaks, running down over a dark ribbed suit with a round port in the centre of the chest. Ribbed segmented cables trail from his suit back down into the oil. His eyes are open, unblinking, utterly calm. Ripples spread out in rings across the mirror-black surface. Behind him, softly out of focus, slick black stalagmite spires rise from the oil and distant gothic science-fiction drilling rigs burn with gas flares and sea-green lights under a bruised violet-black sky. Sea-green light from below the surface and flare light catch the oil on his skin. Medium shot, menacing and decadent. (Shared style line.) Gritty, biomechanical. No text.

**Oil surface.** Use the first reference image for the man's face and build, and the second for the war-machine's design. A vast lake of black crude oil under a bruised violet-black sky. In the foreground, small in frame and seen from behind at a three-quarter angle, a massively obese, bald, pale man stands chest-deep in the oil, crude running off his scalp and shoulders, ribbed cables trailing from his suit into the oil. Behind and above him the oil bulges and breaks open as his colossal squid-like war-machine rises out of the lake: long segmented armoured tentacles with hooked barbs curl up out of the oil around him first, then the long pointed armoured mantle like a jousting helm, built from riveted medieval armour plates, with a crown of round sea-green eye lenses opening, black oil pouring off every plate and dripping from every tentacle in thick strands. The machine towers over him like a cathedral. Slick black stalagmite spires and distant gothic science-fiction drilling rigs with gas flares on the horizon. Sea-green glow from the eye lenses lights the oil. Low angle, huge scale, dread. (Shared style line, with scratched and worn metal.) Gritty, biomechanical. No text.

"Shared style line" is: Bold cel-shaded graphic-novel style: confident ink outlines of varying weight, flat two-to-three-step cel shading, hard rim light, dramatic chiaroscuro.

**Vigil prompts:** the full texts are stored on the flow nodes listed above. They described the clifftop ruin cutaway, the kneel before the gnarled tree in close-up, the mech rising beyond the cliff in his pose, and the pull-out with both looking up over the left shoulder at the vortex.
