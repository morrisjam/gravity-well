# Opening cinematic, beat 2: the Abyssal, "The Oil Lake" (layout v2)

`opening_abyssal.py` builds James's Oil Lake segment (treatment: `art/reference/cutscenes/opening/README.md`; reference keyframes `2a`–`2c`). This is phase 1: a layout animatic plus Cycles look frames. Nothing here is final, and the game loads none of it.

**v2** (2026-12-09) applies James's notes on v1:
1. The gesture is now a puppeteer's: palm down, the fingers spreading, working the strings one by one, then curling. The arms answer behind and below.
2. A temporary name card goes over shot 8.
3. The sky and the Well's glow are kept as they were.
4. The segment is cut to the score: exactly 411 frames, with every cut on a bar line.
5. The real pilot replaces the proxy.
6. The machine gets a hero pass, and the drops are no longer glassy in Cycles.

**v3** applies James's notes on v2:
1. **Lids.** From 2B on, his lids open a touch (`expr_blink` at −0.3) under a slight scowl (`expr_brow_down` at 0.2): awake and menacing, still hooded. This lives in `key_lids()`, with `LID_LIFT` and `BROW_SCOWL` at the top of that block; set both to 0 once the pilots agent's reworked face carries the look.
2. **Arm kicker.** A cool sea-green area light from behind and to the left of the machine (`build_arm_kicker`). It is light-linked to the whips, clubs and short arms only, and keyed on for shot 3B only, so their wet silhouettes and segment highlights read against the dark oil.
3. **Drops.** Rougher (0.38), with specular at 0.12, so they no longer show bright rims under the eye glow.

Only the affected shots were re-rendered: 2B, 3A, 3B and 3D. `--encode --base-video <v2 review> --frames-dir <v3>` lays those ranges over the v2 review video for 1A, 1B, 2A and 3C, then adds the card and the sound bed. Deliveries go to `/home/james/gwrev-render/abyssal/delivered/`.

## Shot list

The segment runs at 24 fps for **411 frames (17.125 s)**: 10 bars of the opening score at 140 BPM. That is 30.857–48.000 s of the score (v2: `opening_score_take2.mp3`; v3: the new master `opening_score_take3_edit.mp3`), and a bar is 41.14 frames. Every cut is a separate camera, switched by timeline markers, and every cut lands on a bar line.

| Shot | Frames | Bars | Framing | Camera move | Action | Notes |
|---|---|---|---|---|---|---|
| 1A wide | 1–82 | 2 | Extreme wide, low over the oil, 22 mm | Slow dolly in | The still lake of crude. Black spires frame it; gothic rigs with flares and sea-green light rows stand in the distance; the Well glows on the horizon | Matches keyframe 2a. Every camera has a faint operator drift. |
| 1B rig | 83–123 | 1 | Telephoto 120 mm on the nearest rig | Tilt up from the keep to the derrick | Heraldic shields, green ports, pipes plunging into the oil, flares | |
| 2A surface | 124–165 | 1 | Low insert, the lens a hand's height off the oil, 58 mm, f/2 | Slow push in | A ring on the still oil (f126), the surface domes (f132), the bald crown breaks it (f142), crude sheeting off the scalp | Shot 3 in James's numbering. |
| 2B rise | 166–247 | 2 | Medium close, low front, 55 mm, f/2.4 | Slow push in, tilting up with him | He rises head first to the belly, oil sheeting off him, eyes open, one slow blink (f192–204) | Shot 4. The rise eases out at f232. |
| 3A break | 248–288 | 1 | Wide, low front, 22 mm | Slight push in | The whip arms burst out of the oil behind him on the cut; the short arms follow (f258); he lifts his right hand out of the oil, dripping, and holds it out palm down (f256–280) | He never looks back. |
| 3B puppeteer | 289–329 | 1 | Low, in front of him on the line from his hand to the arms, 40 mm, f/4 | Slight push in; focus racks from his hand to the arms (f318–328) | He fans his fingers (f291), the arms fan; each finger dips in turn as if working a string, and each pair of arms answers a beat later (f299–316); the fingers hook into a claw and the arms curl over (f316) | Shot 6. His face stays clear beside the hand. |
| 3C tower | 330–370 | 1 | Low side wide, 20 mm | Tilt and crane up with the mantle | The mantle rears out of the oil; the crown of eyes surfaces (f348); the eyes light one by one (from f352); oil pours off every plate | He raises his claw as it rises, pulling the strings. |
| 3D crown | 371–411 | 1 | Low front, his head and claw at the bottom of frame, 32 mm | Slow push in | It towers over him; the eyes flare (f392) | Shot 8. No name card (James). |

## The name card: off by default

James (2026-12-09): "I don't think we want the text names in the video." `NAME_CARD = False` is now the default. The encode writes `*_v3_nocard_*`, and `--card` brings the card back. The v3 no-card videos reuse the v3 frames, so nothing else changed. The card design below is kept for reference.

### The card (temporary, unused)

- The fighter's name is undecided, so the card reads **THE ABYSSAL** in Syncopate 700 (`apps/game-web/public/assets/fonts`), in the Event Horizon text colour `#f3e8ff`.
- Above it is a sea-green **NAME TBC / TEMP CARD** tag (`#8ef0c4`), so nobody mistakes it for final.
- Beneath it are a thin orchid rule and **GRAPPLER** in Syncopate 400, in the muted `#cdb8ee`.
- It fades and slides in from f378 and holds to the cut.
- It is laid over the picture in Blender's sequencer when encoding (`add_card`), and over the shot-8 look frame with `--card-still`. That keeps it sharp whatever the shot's depth of field.

## How it is built

The scene is rebuilt deterministically on every run (seeded randomness, no caches).

- **Timing.**
  - `bar(k)` gives each bar's first frame, and the shot table is built from it.
  - The pilot's and the machine's beats are constants at the top of the script.
- **The machine.**
  - It is `abyssal_model_v1.py`, executed without its trailing `main()`. That file is never modified or re-saved.
  - It is scaled 9×. Poses use the model's own curve solver and its damped springs, slowed to half speed for the scale.
  - During the gesture, each pair of short arms is driven by one finger: index to the dorsal pair, middle to the middle pair, ring to the ventral pair. The fingers' spread fans them all. They follow 4 frames behind.
  - **Hero pass** (`hero_pass`, cinematic only):
    - Every part gets a small angle-limited bevel and a render subdivision: level 2 on the arms, clubs, lenses, head, crown and mantle.
    - The plate shader adds panel seams and rivet lines on the plates.
- **The pilot.**
  - `load_pilot()` takes `pilots/pilot_abyssal.blend` through `gw_pilots`. This run used it.
  - Its heights and waterline cross-sections are measured from the mesh.
  - Its own materials are kept, and the crude coat is layered over every material once (`wrap_with_coat`). The eyes, corneas, glow, mouth and port hole are left alone.
  - The right arm uses two-bone IK. The palm-down wrist is solved numerically against the baked IK forearm (`solve_palm_down`), then the pilot is rebaked, so it fits whichever rig loads.
  - The fingers follow one shared curve set (`gesture()`), which also drives the arms. It uses `gw_pilots`' FIST and spread conventions.
  - He gets one slow blink and a growing touch of `expr_contempt`.
- **Oil.**
  - A polar-grid lake, displaced per frame by a numpy handler: the dome, the meniscus at his waterline, and ripple rings from breaches and falling drops.
  - The shader is glossy black with thin-film iridescence.
  - Sheeting is a shader mask. Drips are an analytic point cloud instanced by geometry nodes.
  - The drop shader is now near-black and rough, with no thin film or coat. Cycles stills render with motion blur, so falling drops streak.
- **Set, light and look:** unchanged from v1. Six gothic rigs, spires, basalt, the Well's disc on the horizon and the bruised violet sky, all as James approved; flare orange and sea green only; AgX, bloom, vignette and grain.
- **Sound.**
  - The score's section sits under the effects, sample-exact from 30.857 s.
  - On top are the game's SFX, slowed and filtered: a drone, a flare roar, a glug for the head, surges for the arms, a servo whine and four string ticks for the puppeteer's fingers, a metal flex for the curl, a slam for the crown, and a tone and hit for the eyes.
  - `aud`'s low pass sometimes goes unstable on these files, so each layer is checked and retried. One layer, `reel_catch_2`, gets dropped.

## How to run it

```bash
BL=~/opt/blender-5.2.0-linux-x64/blender
S=art/source/blender/cinematic/opening_abyssal.py
$BL -b --factory-startup --python $S -- --stills [--res 50]          # EEVEE stills
$BL -b --factory-startup --python $S -- --frames 1-411               # animatic frames (1280x720)
$BL -b --factory-startup --python $S -- --check                      # clipping report -> check.json
$BL -b --factory-startup --python $S -- --encode                     # sound bed + card + review/share MP4s
$BL -b --factory-startup --python $S -- --card-still IN.png OUT.png  # the card over a still
python3 $S --sheets                                                  # contact sheet
art/source/blender/cinematic/desk_render.sh abyssal_look DIR $S --cycles-stills --samples 96
art/source/blender/cinematic/desk_render.sh abyssal_a DIR $S --frames 1-205   # EEVEE chunk on the 3070
```

- Frame sequences go to `/home/james/gwrev-render/abyssal/` (`--frames-dir`).
- Deliverables go to `/tmp/gwrev/opening/abyssal/` (`--out`).

## Render times (v2)

Several restarts and a homebox out-of-memory rule interrupted v2. Its frames came from four places.

| Pass | Where | Settings | Time |
|---|---|---|---|
| Scene build | homebox / desktop | Real pilot, drip planning, the palm-down solve and a double pilot bake | about 8 s / 5 s |
| Animatic 1–96, 97–192, 193–289 | desktop RTX 3070, EEVEE (`desk_render.sh`, slot 2) | 1280×720, 16 samples, raytracing, haze, no motion blur | 431 s, 504 s and 547 s per chunk, build included: about 4.5–5.6 s a frame with the real pilot and the hero pass, sharing the desktop with other agents |
| Animatic 290–329, 330–374, 375–411 | homebox 780M, before the out-of-memory rule | as above | 5.2–6.2 s a frame |
| Look frames, shots 4, 6, 8 | desktop RTX 3070, Cycles (slot 1) | 1920×1080, 96 samples, adaptive, OIDN, motion blur | 22.3 s, 26.1 s, 24.3 s (83 s for the job) |
| Card over the shot-8 look frame | homebox, `hb_blender --card-still` | VSE text strips | a few seconds |
| Encode | homebox, `hb_blender --encode` | H.264 + AAC, score plus SFX, card strips | review 24 s, share 15 s |

**v3:** the re-rendered shots went to the desktop's EEVEE slot in three chunks: 166–247 in 449 s, 248–329 in 470 s, and 371–411. Each waited 10–40 minutes in the shared queue first. Encoding over the v2 base took 26 s for the review and 15 s for the share copy, with the take 3 master (`opening_score_take3_edit.mp3`, 30.857–47.982 s) under the effects.

From now on, local Blender runs only through `/home/james/gwrev-render/bin/hb_blender`, and frame ranges render on the desktop.

## Known limitations

- **Clipping (`check.json`):** nothing beyond the rest-pose baseline from the hand lift to the end, sampled every 4 frames. The real pilot's A-posed arms touch his body at rest, and that is the baseline. The machine never touches him.
- **His eyes.** The real pilot's heavy baked-in lids make the eyes read as nearly closed in the Cycles look frames, which is calm but not clearly "eyes open". In EEVEE they catch big highlights from the cheat lights. Both want a look with the pilots agent: lid shape or an `expr_*` key to open them a touch, and light linking for the catchlights.
- **Oil:** sheeting is a mask and drips are points, with no fluid sim. The animatic has no motion blur. In Cycles the drops are now dark and soft, but under the eye glow they still show bright rims and read as small rings.
- **The machine** is still the game model under the hero pass: no new geometry, such as crest etching or eye bezels, yet.
- **The answering arms in 3B** are dark against dark oil and read mostly in silhouette. A rim light, or a lighter oil sheen behind them, would help in finals.
- **The card** is a placeholder in the game's type and colours, not a designed card.
- **The camera drift** is procedural.
