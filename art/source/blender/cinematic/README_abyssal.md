# Opening cinematic, beat 2: the Abyssal, "The Oil Lake" (layout v4)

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

**v4** (2026-12-11) applies James's notes from watching the full opening cut:
1. **No cut as he rises.** 2A (58 mm low insert) and 2B (55 mm low front) were nearly the same framing, so the cut at f166 read as a glitch: the image jumped a little smaller and to the left. They are now **one shot, 2A rise, f124–247**. It opens on 2A's frame, the lens a hand's height off the oil, and pushes in all the way, gathering into 2B's push and tilt as he rises. The tilt follows the top of his head, which holds at about half frame height from f150 to f200 and then rises to v3's end framing. The move is one monotone spline per channel (`sample_spline_plan`), so it never slows at an inner key. It keeps one lens, 58 mm, and the f-stop opens from f/2 to f/2.4. It ends about 5% tighter than v3's 2B, head to belly, still cutting to 3A on the bar line at f248. All the action keeps its frames. Its drift is 2A's.
   - His lids now lift (and the brow lowers) while his eyes are still under the oil: they are lifted by f144, and his eyes clear the oil at f147. v3 snapped them open on 2B's first frame, which would now land mid-shot. From f166 on they are exactly v3's.
2. **The ring-out.** James approved letting the Oil Lake's music end naturally. The score is now `rework/opening_score_E_ringout.mp3`, in which take 3's bar-28 downbeat (48.074 s) is a final hit that rings out for 82 frames before the Bell's music starts at 51.4167 s. The segment grows by those **82 frames to 493** (30.857–51.399 s of the score), all of them shot 3D:
   - The eyes' flare (`M_FLARE`, v3 f392) now **peaks on f414, the frame on screen at the hit** (`score_frame(SCORE_HIT)`). It rises over two frames from f412, and the afterglow eases down with the ring-out (22 → 12 by f422 → 9 by f444 → 8 at the end). They never go out.
   - 3D carries on to f493: it towers and settles a degree or two lower (a new machine key at END + 8, and an 8 cm sink); he holds the strings, the claw drifting a touch higher; both keep breathing. The push carries on and slows to rest by the end, while the tilt eases out by f411 so his head and claw stay at the bottom of frame. Nothing new happens.
   - The oil keeps pouring off. Past each part's v3 wet life, the machine's emitters trickle on through 3D, thinning out (463 more drops). The lake's swell, the Well's spin and the drying of the coat carry on after f411 (`carry_on`).
   - **Sound:** the slam under the flare now lands its attack on the score's hit. From the hit, the drone sinks with the ring-out, staying 6–9 dB under it, and is gone by the end. Under it the lake carries on, quietly: the flares' roar slowed and darkened to a heavy rush of oil pouring off the machine, and drops falling back into the lake (low plops, thinning out, about 10 dB under the score). The segment ends near silence, ready for the Bell.
   - **An SFX-only stem** (`abyssal_oil_lake_sfx_only.wav`) is written beside the bed, in the score's units (see Sound).
3. **Continuity with the reused shots.** Every key that v3 put at `END` stays on v3's frame (`V3_END = 411`), with new keys after it, so frames up to 411 animate exactly as v3's. That was checked frame by frame against a build of the v3 script: 1A, 1B, 3A, 3B and 3C match in camera, pilot, machine, drops, ripples, drains and time channels. The only change inside 3C is the eye light, 1.4% brighter at f370. The pilot is pinned to the one v3 rendered with (see Pilot).

Only 2A rise (124–247) and 3D (371–493) were re-rendered. `--encode --base-video <v3 no-card review> --frames-dir <v4>` lays them over v3 for 1A, 1B, 3A, 3B and 3C.

## Shot list

The segment runs at 24 fps for **493 frames (20.54 s)**: 10 bars of the opening score at 140 BPM, then the 82-frame ring-out of the Oil Lake's last hit. That is 30.857–51.399 s of the score (v2: `opening_score_take2.mp3`; v3: `opening_score_take3_edit.mp3`; v4: `rework/opening_score_E_ringout.mp3`, whose Bell music starts at 51.4167 s), and a bar is 41.14 frames. Every cut is a separate camera, switched by timeline markers, and every cut lands on a bar line.

| Shot | Frames | Bars | Framing | Camera move | Action | Notes |
|---|---|---|---|---|---|---|
| 1A wide | 1–82 | 2 | Extreme wide, low over the oil, 22 mm | Slow dolly in | The still lake of crude. Black spires frame it; gothic rigs with flares and sea-green light rows stand in the distance; the Well glows on the horizon | Matches keyframe 2a. Every camera has a faint operator drift. |
| 1B rig | 83–123 | 1 | Telephoto 120 mm on the nearest rig | Tilt up from the keep to the derrick | Heraldic shields, green ports, pipes plunging into the oil, flares | |
| 2A rise | 124–247 | 3 | Opens as a low insert, the lens a hand's height off the oil, and ends medium close, low front, head to belly; 58 mm throughout, f/2 → f/2.4 | One continuous push in that gathers into a tilt and crane up with him as he rises | A ring on the still oil (f126), the surface domes (f132), the bald crown breaks it (f142), crude sheeting off the scalp; he rises head first to the belly, oil sheeting off him, eyes open (clear of the oil at f147), one slow blink (f192–204) | James's shots 3 and 4 as one take (v4; v3 cut at f166). The rise eases out at f232. |
| 3A break | 248–288 | 1 | Wide, low front, 22 mm | Slight push in | The whip arms burst out of the oil behind him on the cut; the short arms follow (f258); he lifts his right hand out of the oil, dripping, and holds it out palm down (f256–280) | He never looks back. |
| 3B puppeteer | 289–329 | 1 | Low, in front of him on the line from his hand to the arms, 40 mm, f/4 | Slight push in; focus racks from his hand to the arms (f318–328) | He fans his fingers (f291), the arms fan; each finger dips in turn as if working a string, and each pair of arms answers a beat later (f299–316); the fingers hook into a claw and the arms curl over (f316) | Shot 6. His face stays clear beside the hand. |
| 3C tower | 330–370 | 1 | Low side wide, 20 mm | Tilt and crane up with the mantle | The mantle rears out of the oil; the crown of eyes surfaces (f348); the eyes light one by one (from f352); oil pours off every plate | He raises his claw as it rises, pulling the strings. |
| 3D crown | 371–493 | 1 + ring-out | Low front, his head and claw at the bottom of frame, 32 mm | Slow push in, slowing to rest by the end | It towers over him; the eyes flare on the score's last hit (f414); as the hit rings out it settles, the eyes glowing, oil still pouring off it | Shot 8. No name card (James). v4 added f412–493. |

## The name card: off by default

James (2026-12-09): "I don't think we want the text names in the video." `NAME_CARD = False` is now the default. The encode writes `*_v4_nocard_*`, and `--card` brings the card back. The card design below is kept for reference.

### The card (temporary, unused)

- The fighter's name is undecided, so the card reads **THE ABYSSAL** in Syncopate 700 (`apps/game-web/public/assets/fonts`), in the Event Horizon text colour `#f3e8ff`.
- Above it is a sea-green **NAME TBC / TEMP CARD** tag (`#8ef0c4`), so nobody mistakes it for final.
- Beneath it are a thin orchid rule and **GRAPPLER** in Syncopate 400, in the muted `#cdb8ee`.
- It fades and slides in from f378 and holds to the cut.
- It is laid over the picture in Blender's sequencer when encoding (`add_card`), and over the shot-8 look frame with `--card-still`. That keeps it sharp whatever the shot's depth of field.

## How it is built

The scene is rebuilt deterministically on every run (seeded randomness, no caches).

- **Timing.**
  - `bar(k)` gives each bar's first frame, and the shot table is built from it. `score_frame(t)` gives the frame on screen at score time t.
  - The pilot's and the machine's beats are constants at the top of the script. `M_FLARE` is `score_frame(SCORE_HIT)`, so it follows the score.
  - `V3_END = 411` and `RINGOUT = 82`: keys that v3 put on its last frame stay there, and v4's ring-out keys follow at `END`. `carry_on()` extends a keyed socket past f411 without touching v3's curve before it.
- **The machine.**
  - It is `abyssal_model_v1.py`, executed without its trailing `main()`. That file is never modified or re-saved.
  - It is scaled 9×. Poses use the model's own curve solver and its damped springs, slowed to half speed for the scale.
  - During the gesture, each pair of short arms is driven by one finger: index to the dorsal pair, middle to the middle pair, ring to the ventral pair. The fingers' spread fans them all. They follow 4 frames behind.
  - **Hero pass** (`hero_pass`, cinematic only):
    - Every part gets a small angle-limited bevel and a render subdivision: level 2 on the arms, clubs, lenses, head, crown and mantle.
    - The plate shader adds panel seams and rivet lines on the plates.
- **The pilot.**
  - `load_pilot()` takes `pilots/pilot_abyssal.blend` through `gw_pilots`, or `--pilot-blend PATH`.
  - **v4 is pinned to the pilot v3 rendered with**, saved 2026-12-09 21:31 (LFS oid `2daf97ac…`, copied to `/home/james/gwrev-render/abyssal/v4/pilot/pilot_abyssal_v3era.blend` and, for desktop jobs, `C:/Users/jmorr/gw-render/abyssal_v4/`). The pilots agent's round 2b (2026-12-10) re-skinned him: a warmer, sallow skin with stronger pores, stubble shadow and finer brows. Rendering 2A rise and 3D with it would change his skin between them and the reused 3A–3C. A full re-render should drop `--pilot-blend` to pick the new skin up everywhere.
  - Its heights and waterline cross-sections are measured from the mesh.
  - Its own materials are kept, and the crude coat is layered over every material once (`wrap_with_coat`). The eyes, corneas, glow, mouth and port hole are left alone.
  - The right arm uses two-bone IK. The palm-down wrist is solved numerically against the baked IK forearm (`solve_palm_down`), then the pilot is rebaked, so it fits whichever rig loads.
  - The fingers follow one shared curve set (`gesture()`), which also drives the arms. It uses `gw_pilots`' FIST and spread conventions.
  - He gets one slow blink and a growing touch of `expr_contempt`.
- **Oil.**
  - A polar-grid lake, displaced per frame by a numpy handler: the dome, the meniscus at his waterline, and ripple rings from breaches and falling drops.
  - The shader is glossy black with thin-film iridescence.
  - Sheeting is a shader mask. Drips are an analytic point cloud instanced by geometry nodes.
  - v4: drops planned up to f413 keep v3's random draws and order. Later drops, and the machine's trickle past each part's wet life (from 3D on, thinning from one drop every 11 frames per emitter to one every 22), come from a second seeded stream and go on the end of the list.
  - The drop shader is now near-black and rough, with no thin film or coat. Cycles stills render with motion blur, so falling drops streak.
- **Set, light and look:** unchanged from v1. Six gothic rigs, spires, basalt, the Well's disc on the horizon and the bruised violet sky, all as James approved; flare orange and sea green only; AgX, bloom, vignette and grain.
- **Sound.**
  - The score's section sits under the effects, sample-exact from 30.857 s.
  - On top are the game's SFX, slowed and filtered: a drone, a flare roar, a glug for the head, surges for the arms, a servo whine and four string ticks for the puppeteer's fingers, a metal flex for the curl, a slam for the crown, and a tone and hit for the eyes. The eyes' slam lands its attack on the score's last hit.
  - The ring-out (v4): the drone sinks with the ring-out (`DRONE_SINK`) and is gone by the end. The pour is `thruster_loop_1` low-passed at 650 Hz and slowed to 0.42, at `POUR_VOL`. The drips are `countdown_tick_2` and `countdown_tick_1` slowed to 0.42–0.7, with a few `ui_back_1` plops, panned a little, at `DRIP_VOL`, fading `DRIP_FADE_DB` across the ring-out. All of it stays 7–10 dB under the score.
  - The mix is bed = g · (s · SFX + k · score): the SFX are normalised to 0.8 peak (s), the score's section to 0.55 peak (k), and the sum to −1 dBFS (g). The **SFX-only stem** is s / k · SFX, the effects in the score's units with no g and no normalisation of its own, so laid under the score at unity it sits exactly as in this mix. v4: s / k = 2.125965 (0.8 / SFX peak 0.6804, over 0.55 / score peak 0.9944), g = 0.9740, and bed = 0.538682 · (score + stem), matching to the 16-bit floor (−101 dB residual). The stem peaks at 1.446, so it is 32-bit float.
  - Both WAVs are written by `write_wav`, exactly 986,000 samples (493 frames at 48 kHz). `aud`'s writer ran a few hundred samples long with stale data: v3's bed ended in 752 samples peaking at 0.51, a pop on the cut to the Bell. It also clamps floats to 1.0.
  - v4 low-passes the layers with `lowpass()`, an RBJ biquad in numpy run from zero state, not `aud`'s `Sound.lowpass`. `aud`'s filter starts from uninitialised state: its output differed on every run and sometimes blew up (`reel_catch_2` most runs, so v3 played that layer unfiltered or dropped it). As a result, the SFX peak, and with it every level in the mix, changed from run to run. Now two runs give byte-identical WAVs, and `reel_catch_2` plays low-passed as designed.

## How to run it

```bash
BL=~/opt/blender-5.2.0-linux-x64/blender
S=art/source/blender/cinematic/opening_abyssal.py
$BL -b --factory-startup --python $S -- --stills [--res 50]          # EEVEE stills
$BL -b --factory-startup --python $S -- --frames 1-493               # animatic frames (1280x720)
$BL -b --factory-startup --python $S -- --check                      # clipping report -> check.json
$BL -b --factory-startup --python $S -- --audio                      # sound bed + SFX-only stem -> FRAMES_DIR/audio
$BL -b --factory-startup --python $S -- --encode                     # the above + card + review/share MP4s
$BL -b --factory-startup --python $S -- --card-still IN.png OUT.png  # the card over a still
python3 $S --sheets [--sheet-range 150-200]                          # contact sheet (3 a shot, or a range)
art/source/blender/cinematic/desk_render.sh abyssal_look DIR $S --cycles-stills --samples 96
art/source/blender/cinematic/desk_render.sh abyssal_a DIR $S --frames 1-205   # EEVEE chunk on the 3070
```

- Frame sequences go to `/home/james/gwrev-render/abyssal/` (`--frames-dir`).
- Deliverables go to `/home/james/gwrev-render/abyssal/delivered/` (`--out`).
- Any run builds with `--pilot-blend PATH` to pin the pilot (v4 uses the v3-era one, above).

v4 as delivered (`hb_blender` is the homebox wrapper, `V=/home/james/gwrev-render/abyssal`):

```bash
PB=C:/Users/jmorr/gw-render/abyssal_v4/pilot_abyssal_v3era.blend
art/source/blender/cinematic/desk_render.sh abyssal_v4_124-247 $V/v4 $S --frames 124-247 --pilot-blend $PB
art/source/blender/cinematic/desk_render.sh abyssal_v4_371-493 $V/v4 $S --frames 371-493 --pilot-blend $PB
hb_blender -b --factory-startup --python $S -- --encode --frames-dir $V/v4 \
    --base-video $V/delivered/abyssal_oil_lake_layout_v3_nocard_review_1080p.mp4
python3 $S --sheets --frames-dir $V/v4 --sheet-range 150-200
python3 $S --sheets --frames-dir $V/v4 --sheet-range 371-493
```

## Render times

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

**v4:** both ranges went to the desktop's EEVEE slot (slot 2) with no queue wait, at 1280×720 in the v3 look, through `desk_render.sh` one after the other. 124–247 took 551 s for the job (537 s of rendering, 4.33 s a frame). 371–493 took 644 s (625 s, 5.08 s a frame). The scene build is about 9 s. Encoding over the v3 no-card base took 22 s for the review and 15 s for the share copy, 40 s in all with the sound bed and stem.

From now on, local Blender runs only through `/home/james/gwrev-render/bin/hb_blender`, and frame ranges render on the desktop.

## Known limitations

- **Clipping (`check.json`):** nothing beyond the rest-pose baseline from the hand lift to the end, sampled every 4 frames. The real pilot's A-posed arms touch his body at rest, and that is the baseline. The machine never touches him.
- **His eyes.** The real pilot's heavy baked-in lids make the eyes read as nearly closed in the Cycles look frames, which is calm but not clearly "eyes open". In EEVEE they catch big highlights from the cheat lights. Both want a look with the pilots agent: lid shape or an `expr_*` key to open them a touch, and light linking for the catchlights.
- **Oil:** sheeting is a mask and drips are points, with no fluid sim. The animatic has no motion blur. In Cycles the drops are now dark and soft, but under the eye glow they still show bright rims and read as small rings.
- **The machine** is still the game model under the hero pass: no new geometry, such as crest etching or eye bezels, yet.
- **The answering arms in 3B** are dark against dark oil and read mostly in silhouette. A rim light, or a lighter oil sheen behind them, would help in finals.
- **The card** is a placeholder in the game's type and colours, not a designed card.
- **The camera drift** is procedural.
- **v4 mixes two renders of one cut.** 2A rise and 3D are fresh EEVEE frames, and 1A, 1B, 3A, 3B and 3C come out of the v3 review MP4 (an H.264 encode), so those shots have been through one more encode. Their animation is v3's frame for frame (see v4), and v4 pins the v3-era pilot. A full re-render would use the round-2b pilot everywhere.
- **The ring-out's lake sounds** are built from the game's SFX: a slowed thruster loop for the pour, and slowed countdown ticks and a UI blip for the drips. They are not liquid recordings, and the levels were set by measurement, not by ear. `POUR_VOL`, `DRIP_VOL`, `DRIP_FADE_DB` and `DRONE_SINK` are the knobs.
