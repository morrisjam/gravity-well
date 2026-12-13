# Opening cinematic, phase 1 (layout): the RITE segment

This covers beats 0 (the cold open), 4 (the Rite) and 6 (the logo) of the treatment in `art/reference/cutscenes/opening/README.md`. It is a layout pass: real cameras and cuts, rough animation, mood lighting, and a temp bed made of the temp score with the game's SFX. There are Cycles look frames for three key moments. Nothing here is loaded by the game, and none of it is final.

**Version 5 (2026-12-10, late): the face-off emotes.** James on v4: "The face-off looks good but I wish they'd emote a bit." The look, the lighting, the framing, the alpha-over and the fades are v4's. Only the two heads' performance changed. Delivered to `~/gwrev-render/rite/delivered/` as:
- `opening_rite_beats_0-4-6_v5_faceoff-emote_review_1080p.mp4` / `_share_720p.mp4`;
- `contact_rite_v5.jpg`;
- `opening_rite_v5_faceoff_preview_720p.mp4`;
- the before/after sheets `rite_v5_faceoff_before_after.jpg` (8 frames, composited) and `rite_v5_faceoff_faces.jpg` (face detail).

The faces now play the fight's beats (`arcs()` in `opening_rite_faceoff.py`) and react to each other:
- **The clash flash (165.5) and R05's flash (187):**
  - He flinches. His eyes screw shut, his head snaps back and away, and a sharp intake lifts his chest.
  - Her glow flares above its steady level, and her head lifts and tilts into the light.
  - The first flash lands while the heads are only starting to fade in, so its reactions die away slowly. The second hits at full opacity.
- **The grind (186–207):**
  - His brows drive down and his jaw sets: the near corner of his mouth is dragged back. His neck pushes his head forward into her.
  - Her cold calm (`calm`) gives way to thin, pressed lips (`flinch`) and a brow knitted above the band (`focus`).
- **The lock (207–224):**
  - She breathes in (209).
  - As his push lands, her calm cracks into a sneer (211–218): the near corner lifts, the cheek creases, her head tips toward him and her glow flares again.
  - He narrows his eyes against her flare, then strains into a snarl at the peak (216). His brows go fully down, his near cheek is drawn up and his nasolabial line deepens. The strain surges rather than holding.
  - The shudder through both necks is strongest at the peak.
- **The release (225–232):**
  - Both pull back about a centimetre.
  - His brows lift off and he breathes out.
  - Her sneer half-holds as her chin rises.
- **Breathing and motion:** both breathe throughout (his faster as he strains, hers slower), with small eye corrections. They're never frozen.
- **How it's done:** only the pilots' own `expr_*` keys and bones are used.
  - The scene opens the key sliders to 3, because in near-profile his mouth keys read only when pushed to 2–3.
  - His `contempt` and `smile_cruel` also raise the cheeks round the eyes. Pushed that far, his far lower lid jutted out past his nose bridge, and her lower lid showed through the band.
  - So the scene masks those two keys to the mouth and lower cheeks with vertex groups. His near side keeps its full `contempt`, so his cheek still draws up into his eye.
  - Her `brow_down` stays at 0.3 or below, because past that the brow dents the band.
  - The pilot `.blend` files are untouched.
- **The fight under it** is v4's picture (`~/gwrev-render/rite/v4/frames`). The v5 face-off passes are in `~/gwrev-render/rite/faceoff_v5/frames_vg|se`; v4's stay in `faceoff/`.

**Version 4 (2026-12-10): the pilots' face-off.** James, after the full animatic: "when they clash, fade in the two pilots' heads facing each other." It is delivered to `~/gwrev-render/rite/delivered/` as `opening_rite_beats_0-4-6_v4_faceoff_review_1080p.mp4` / `_share_720p.mp4`, with `contact_rite_v4.jpg`, the face-off excerpt `opening_rite_v4_faceoff_preview_720p.mp4` and the before/after sheet `rite_v4_faceoff_before_after.jpg`.
- **The shot.** `opening_rite_faceoff.py` renders the two pilots' heads in near-profile, large, facing each other across the centre of frame. They are the real `pilot_vanguard.blend` (Vigil) and the round-3 `pilot_seer.blend` (lean V face, short choppy black hair, the narrow cloth blindfold with its knot and tails).
  - His head is on screen left facing right, and hers is on the right facing left, the mechs' screen direction. Each is turned a little toward the lens: his 20°, hers 35°.
  - The heads are 3D and stylised, not realistic (James): a pre-rendered-CG face-off in the Soulcalibur / FF manner.
- **Vigil: intense but alive.** It's done with his own expression keys:
  - the brows are set hard and lower through the lock (`brow_down`);
  - the lids are narrowed (`blink` 0.04–0.11 over his baked neutral), the upper lid on the iris;
  - he squints as the flash hits, the corner of his mouth pulls (`contempt`), and his eyes make small corrections in the lock.
  - His chin is a touch up, so his eyes clear the fringe.
  - The flash shows as a catchlight on each cornea. This scene's copy of his eye material is darkened, so the whites don't glare: under the flash they had rendered as a glowing slit.
  - His glass corneas, which render black in EEVEE, are swapped for a clear coat. The soft key is kept off them.
- **The Seer: her glow dominates.** Her eyes burn through the dark cloth:
  - the band's own two almond glows burn hotter, and its broad wash across the whole front is cut back, so they don't read as a lit visor;
  - hot almond cores sit on the cloth over each eye;
  - a small violet light just off each eye lights her cheekbones and brow;
  - her key, her fill and the eye lights are light-linked off the cloth, so the band stays dark around the glow.
  - Her `focus` key knits her brow, and her chin lifts a little.
- **Contrast.** Each face is lit only in its own colour, amber or violet, from the flash between them:
  - a hard key on the face front;
  - a rim from high behind, a kicker down the profile, and a hair-only rim on his black hair;
  - almost no fill, under AgX High Contrast.
  - They are rendered as two transparent passes per frame (`faceoff/frames_vg`, `faceoff/frames_se`), so neither light touches the other face.
  - Each pass's compositor blooms the hot eyes. It keeps the bloom as glow (alpha is its brightness), so the bloom lands on the fight as light past the silhouette. It also fades the neck and shoulders out below the jaw, so the heads float.
- **The edit lays them alpha-over at 100%.** The blocking used Screen at 75%, which can't hold a shadow; now the heads read solid, and the flash and the lock show in the gap between them and above.
  - They fade in on the clash flash (Rite frames 164–182), hold through the grind and R06, and fade out as the grind breaks (224–237, the break's impact in R07).
  - The shots under them are R04 clash, R05 grind, R06 and R07 break.
- **R06 is mech action again: the lock.** It's side-on, wide and low from R04's side, with the pair in the centre and the flash between them, leaving room either side for the faces. The cockpit insert is off (`PILOT_INSERT = False`). The face-off is now the one pilot moment in the fight and shows them together, so **R12 stays the Seer itself recoiling**, and no separate pilot cuts are needed.
- Everything outside R04–R07 is v3's picture unchanged.

**Version 3 (2026-12-09, evening) swaps in the real Void Seer.** James approved it ("yes we have to": the bat-winged placeholder read too much like the Hollow).
- The Seer is now `void_seer_model_v1.py`, executed without its `main()` as Vanguard is.
- Its side of the fight is re-animated around its assassin kit, keeping every cut and beat time (shot list below):
  - the Talon Lunge into the lance;
  - the Void Step, in place of the old violet bolts;
  - the Tail Lash against his wing wall;
  - its recoil from the strike;
  - the Execution, parried, then raised again for the dunk.
- Its fin-vanes and tail follow through on the fast moves via its own springs.
- Violet is its only accent.
- James's answers on v2: the crescendo pacing (R12–R17) stays, and the game's slam and the Well flash stay on the white-out.
- v3 is delivered to `~/gwrev-render/rite/delivered/`.
- v3's bed uses the new music master, `opening_score_smooth_edit.mp3`. It is identical to the take 3 edit up to bar 54 (92.571 s), so every cut stays where it was. After that it plays on (take 4's tail) instead of hard-stopping, so the fall plays under the music, and the Rite's excerpt fades out over its last quarter-second into the logo's black.
- No text in the opening except the logo (James): v3's videos have no burned-in shot names or captions. The contact sheets keep the labels.

**Version 2 (2026-12-09) applies James's notes on v1:**
- No dialogue, ever: nothing in the cold open is held for a spoken line.
- The fall is a silhouette against the white flash, still unreadable as to which fighter it is.
- The logo's 1.5 s ring bloom stays.
- The Void Seer stays a placeholder until it has been through character design.
- R12 is now the Seer itself recoiling. Her flinch insert had gone because the woman pilot was briefly assigned to a new bell character.
- **Later news from James (20:45):** the Void Seer gets its own intro before the Rite. **Its pilot is a dark-haired young woman in a space station who wears a violet-glowing blindfold.** R12 can become her flinch, with the glow through the blindfold flickering, once `pilots/pilot_seer.blend` exists. It doesn't yet, so R12 stays the Seer recoiling.
- Everything is cut to the temp score.

## Files

| File | What it does |
|---|---|
| `opening_rite_timing.py` | The beat grid (140 BPM: a beat is 10.286 frames and a bar 41.14) and every shot's start, length, action time and speed. Pure Python, shared by the scripts below. |
| `opening_rite_common.py` | Shared code. It imports the approved Hollow look test (`opening_hollow_lookdev.py`) as a module and uses its Well builder unchanged, scaled up to the arena: the 2 m pool becomes a throat about 30 m across. It also executes `vanguard_model_v2.py` without its `main()` to get the game's rig, parts and pose library, and swaps in cinematic materials. It holds the shot, camera and bake machinery and the render settings. |
| `opening_coldopen.py` | Beat 0: four shots across the Well. |
| `opening_rite.py` | Beat 4: the fight in 19 cuts. It holds the Void Seer's choreography (from its own pose library), Vanguard's pilot insert, the effects, the faller and a contact check. |
| `opening_logo.py` | Beat 6: the white flash and the Event Horizon logo over the Well. |
| `opening_rite_faceoff.py` | The pilots' face-off overlay (v4; v5 makes the faces emote on the fight's beats, `arcs()`): two transparent passes per frame (Vigil's in amber, the Seer's in violet), numbered in Rite frames 160–240, each finished in its own compositor (eye bloom kept as glow, neck fade). |
| `opening_rite_edit.py` | Cuts the three beats into one animatic over the score and stinger, lays the game's SFX under the music, and encodes the review and share copies, with no text burned in. Since v4 it lays the face-off over R04–R07 alpha-over. Also makes the labelled contact sheets; the Rite's composites the face-off the way the edit does. |
| `opening_full_animatic.py` | The first full opening animatic (2026-12-10): every segment's latest delivered picture on `opening_score_smooth_edit.mp3`, with each segment's SFX recovered from its bed and laid under the score at that segment's own balance (the Rite's from `opening_rite_edit.py --fx-stem`). The Hollow slides 2 frames (its first frame held over the gap) so its eyes flare at 106.4 s; the logo lands at 108.083 s on the score's hit, after 0.75 s of black. Also checks the joins (`--seams`) and makes a one-frame-per-segment contact sheet (`--sheet`). Output goes to `~/gwrev-render/opening/delivered/`. |

No game source file, model script, `.blend`, music file or other agent's file was modified.

## How to run (Blender 5.2, from the repository root)

```bash
BL=~/opt/blender-5.2.0-linux-x64/blender
D=art/source/blender/cinematic
$BL -b --factory-startup --python $D/opening_coldopen.py -- --frames 1-226
$D/desk_render.sh rite_a ~/gwrev-render/rite/rite $D/opening_rite.py --frames 1-247     # EEVEE on the desktop GPU,
$D/desk_render.sh rite_b ~/gwrev-render/rite/rite $D/opening_rite.py --frames 248-494   # in chunks under 10 min
$BL -b --factory-startup --python $D/opening_logo.py     -- --frames 1-120
$BL -b --factory-startup --python $D/opening_rite.py     -- --check            # fighter interpenetration report -> check.json
# The face-off (v5): two passes per frame, EEVEE on the desktop, under 10 min per job
$D/desk_render.sh rite_fo5_a ~/gwrev-render/rite/faceoff_v5 $D/opening_rite_faceoff.py --frames 160-200
$D/desk_render.sh rite_fo5_b ~/gwrev-render/rite/faceoff_v5 $D/opening_rite_faceoff.py --frames 201-240
$D/desk_render.sh rite_fo5_s ~/gwrev-render/rite/fo5/s3 $D/opening_rite_faceoff.py --stills 170,178,188,200,209,214,219,229   # test stills -> stills_vg|se
$BL -b --factory-startup --python $D/opening_rite_edit.py                      # bed + both MP4s
$BL -b --factory-startup --python $D/opening_rite_edit.py -- --preview         # just the face-off span (Rite 130-250), 720p
python3 $D/opening_rite_edit.py --sheets rite                                  # contact sheet(s) (Pillow); no names = all three
# Cycles look frames on the desktop's RTX 3070:
$D/desk_render.sh rite_coldopen ~/gwrev-render/rite/desk $D/opening_coldopen.py --cycles-stills
$D/desk_render.sh rite_clash    ~/gwrev-render/rite/desk $D/opening_rite.py --cycles-stills
GW_DESK_SYNC="apps/game-web/public/assets/brand apps/game-web/public/assets/fonts" \
  $D/desk_render.sh rite_logo ~/gwrev-render/rite/desk $D/opening_logo.py --cycles-stills
```

On homebox, call Blender through `/home/james/gwrev-render/bin/hb_blender` (it caps memory and concurrency), and send frame ranges to the desktop through `desk_render.sh`. Local runs are for builds, checks, a few stills and the encode.

The other options are `--out DIR`, `--stills 30,90`, `--res PCT`, `--samples N`, `--every N` and `--save-blend`.
- Frame sequences go to `~/gwrev-render/rite/<beat>/frames/`.
- Deliverables go to `~/gwrev-render/rite/delivered/` (v2 to v5; v1 is in `/tmp/gwrev/opening/rite/`). The v4 and v5 Rite's fight frames are `~/gwrev-render/rite/v4/frames` (v3's, with R06 re-rendered as the lock). The face-off passes are `~/gwrev-render/rite/faceoff_v5/frames_vg|se` (v5; the edit's `FACEOFF`) and `~/gwrev-render/rite/faceoff/frames_vg|se` (v4).
- The music is read from `~/gwrev-render/music_opening/` (`opening_score_smooth_edit.mp3`, `logo_stinger_take2.mp3`).

## The edit and the music (24 fps, 925 frames, 38.5 s; score: `opening_score_smooth_edit.mp3`)

| Edit frames | Picture | Sound |
|---|---|---|
| 1–21 | Black (the first half-bar) | The score's cold open (take 3's) from 0.000 s, rising out of silence, with the Well's hum |
| 22–247 | Beat 0, the cold open (fades up over 16 frames) | Score to 10.286 s (6 bars), fading out over 0.25 s |
| 248–271 | Black (1 s) | — |
| 272–765 | Beat 4, the Rite | Score 75.429–96.000 s (12 bars; take 2's Rite bit for bit, moved 13.714 s). Bar 54's downbeat (92.571 s) lands on edit frame 683, the white-out and the first frame of R18, with the slam and the Well flash. The smooth edit plays on under the fall, with the hum, and fades out over the last 0.28 s. |
| 766–793 | Black: the stinger's pre-roll | `logo_stinger_take2.mp3` from its start |
| 794–913 | Beat 6, the logo | The stinger's hit (measured at 1.17 s, not 1.0) lands on the flash, frame 794 |
| 914–925 | Black | The stinger's tail |

The game's SFX sit under the score at half level: thrusters, servos, clashes, bolts, the wall hits, the strike, the parry, the slam and the Well's flash on bar 54's downbeat, the fall, and the splash. Their times come from the shots' action times, so they follow the cut.

## Shot list

### Beat 0: the cold open (10.3 s, score bars 1–6, take 3)

| Shot | Beats | Duration | Framing | Camera move | Action | Notes |
|---|---|---|---|---|---|---|
| — | 0–2 | 0.86 s | Black | — | The score and the hum rise out of silence | |
| C01 the deep | 2–6 | 1.71 s | Extreme wide, high | Slow descending orbit (9°) | The whole vortex turning, the throat at the centre | Fades up from black. No longer held for a line. |
| C02 across the bands | 6–12 | 2.54 s | Wide, low over the swirl | Glide toward the throat, slight drift | The bands stream past; the throat glows ahead | |
| C03 the lip | 12–16 | 1.75 s | Medium, eye level on the lip | Slow lateral creep | The dark lip, edge-lit, with mist curling over it | Ends on the score's dip at bar 4; f/8 depth of field |
| C04 the throat | 16–24 | 3.42 s | Top-down over the throat | Push down, rolling with the spin | Rides the score's second swell; ends on the white-violet core | A low swell (`well_fall_2`) under it |

### Beat 4: the Rite (20.6 s, take 3 edit bars 45–56, 19 cuts)

The fight is authored once in continuous action time. Each shot maps its frames onto a stretch of it, so shots can overlap (parallel action) and run in slow motion (speed below 1). Cuts sit on beat lines; the opening shots fall on half-bars.

| Shot | Beats | Duration | Framing | Camera move | Action | Notes |
|---|---|---|---|---|---|---|
| R01 overture | 0–6 | 2.58 s | Extreme wide, high, over the Well | Crane down, slow orbit | Vanguard and the Seer face off over the turning Well | |
| R02 Vanguard charges | 6–10 | 1.71 s | Medium, low three-quarter | Handheld; the shake builds | The boost charges: thrusters and lance flare amber, and he couches the lance | 0.62× |
| R03 Seer ignites | 10–14 | 1.71 s | Medium, low on its talon side | Slow drift | The talon ignites violet, the fin-vanes snap open, and it sinks into a low coil | Parallel action |
| R04 clash | 14–18 | 1.71 s | Wide, side-on | Slow truck; impact shake | Its Talon Lunge (the game clip's coil, then the straight thrust) drives into his lance on beat 16 (bar 4): flash, gold and violet shock rings, sparks | 0.55× slow motion. The pilots' face-off fades in on the flash (v4). |
| R05 grind | 18–20 | 0.88 s | Insert, tight | Drift in, shake | Lance point and talon point locked, grinding, the Seer shuddering into it | Repeats the clash from another angle; f/16 |
| R06 the lock | 20–22 | 0.83 s | Wide, side-on, low | Slow creep; grind shake | Lance and talon grinding at the flash, the pair small in the centre | 0.5×. Under the pilots' face-off (R04–R07). |
| R07 break | 22–24 | 0.88 s | Over the Seer's shoulder | Impact shake | They break apart | The face-off fades out on the break (v4). |
| R08 Void Step | 24–27 | 1.29 s | Wide | Whip pan after the smear | The Void Step: it crouches (eye flaring), collapses into a violet smear and reappears behind him in a ring of light, vanes flaring | The score's new section starts here. He turns after it rather than snapping round. |
| R09 wall | 27–30 | 1.29 s | Low two-shot across them | Jolt on the hit | His wing comes up as a wall; its Tail Lash whips round and the barb cracks on the wall (beat 28.5) | The game's Wall, Bastion and Tail Lash poses |
| R10 boost | 30–32 | 0.83 s | Tight, behind and beside him | The shake builds | The super boost charges, then he launches | f/11 |
| R11 strike | 32–34 | 0.88 s | Wide | Whips to the hit | The lance lands on the Seer's shoulder on beat 33 | |
| R12 Seer recoils | 34–35 | 0.42 s | Tight, the Seer's upper body | Impact jolt | The Seer folds round the hit (the game's gut-hit pose), vanes flung, its eye flaring | Stays the Seer itself since v4: the face-off is the fight's one pilot moment. |
| R13 parry | 35–36 | 0.42 s | Medium two-shot, low | Impact shake | Its Execution comes down from above; his wing guard takes the talon | |
| R14 climb | 36–37 | 0.46 s | Straight up from below | Rolls with the spiral | They spiral up together | |
| R15 lance up | 37–38 | 0.42 s | Tight, low | Locked | Vanguard raises the lance point-down | Matched to R16, so either could be the one above |
| R16 blade up | 38–39 | 0.42 s | Tight, low | Locked | The Execution's raise: the talon held point up, the eye flaring | |
| R17 dunk | 39–40 | 0.42 s | Medium-wide | Shake into white | His dunk and its Execution both drive down; the white-out lands on bar 54's downbeat, with the game's slam and the Well flash | We never see the blow land |
| R18 silhouette | 40–44 | 1.75 s | Low, on the line through the flash | Drifts down with the fall | Out of the white, a dark tumbling figure crosses the white-hot flash and drops below it | The faller is generic: a body and limbs with no helm, crest, lance or eye, and one ragged flap that could be either fighter's wing. 0.6× |
| R19 the fall | 44–48 | 1.71 s | Extreme wide, high, top-down | Slow descent and roll | The speck falls into the throat; the Well flares (beat 46.6) | Under the score's continuing bars (the smooth edit) |

### Beat 6: the logo (5 s after a 1.17 s stinger pre-roll)

| Shot | Duration | Framing | Camera move | Action | Notes |
|---|---|---|---|---|---|
| L01 logo | 5.0 s | The logo centred over the Well's glow | A slow push toward the Well; the logo rides the camera | The white flash on the stinger's hit (frames 1–12). The rings bloom out from the core 3 frames apart over about 1.5 s, the glints start orbiting and the wordmark tracks in (frames 20–42). At frame 62 the core pulses and the light climbs the rings. Then it holds. | Unchanged from v1. Cycles look frame f100. |

## Characters and assets

- **Vanguard.** The game's v2 model and rig, posed only from its own pose library, with the lance hand on IK throughout. Poses are splined, layered with the game's hover and run through the rig's damped springs. The cinematic materials are new.
- **The Void Seer is `void_seer_model_v1`.** It's built in the scene by the model's own `build_model()` and `build_clips()`, with cinematic materials: bottle-green plate with worn edges, chitin, steel claws, and violet seams, eye, talon and translucent vanes.
  - **Its choreography** (`seer_keys`) uses the model's own poses. It rebuilds the clips' intermediate poses with its `compose` / `vanes` / `tail` / `spun` solvers, and keeps the game clips' spacing and eases, shifted onto the fight's beats. Its springs give the vanes and tail their follow-through.
  - **Two rigs, one shared state.** `gw_rig_common` keeps a single character state, so each character's state is saved after it is built (`save_state`) and swapped back in before it is posed, simulated or baked (`use_state`).
  - **Its pilot** is the dark-haired young woman with the violet-glowing blindfold, who gets her own intro.
- **The pilots** come from `pilots/gw_pilots.py` (`load_pilot("vanguard")`, `load_pilot("seer")`), the real `.blend` files, unmodified. Since v4 they appear only in the face-off (`opening_rite_faceoff.py`), rendered apart from the fight (about 4.5–5 s per pass per frame on the desktop). The v3 cockpit insert in R06 is off.
  - The face-off changes only its own scene's copies of the pilots: Vigil's cornea, eye and EEVEE hair materials (a clear-coat cornea, darker whites, hair lifted from near-black to very dark brown so it takes a rim), and the Seer's blindfold glow (the almond eyes hotter, the broad wash cut). It also adds glow beads, lights and light links. Since v5 it also opens the expression keys' sliders to 3 and masks `contempt` and `smile_cruel` to the mouth with vertex groups (`mouth_masks`). Neither `.blend` file is written.
- **The logo.** The rings, strokes, opacities and core are parsed from `public/assets/brand/gravity-well-mark.svg`. The animation follows `src/view/brand.ts` and `styles.css`. The wordmark is set in `Syncopate-700.woff2`.
- **Effects** use the game's colour language: amber and gold for Vanguard, violet for the Seer.

## Checks

- `--check` places both fighters exactly as rendered on every other frame of R04–R17. It counts triangle overlaps for body against body, lance against the Seer, blade against Vanguard, and weapon against weapon.
- **v3 result: zero contacts** with the real Seer: talon against Vanguard, lance against the Seer, and body against body, including through the Void Step's arrival and the Tail Lash.
- The contact points are solved:
  - **The clash:** the lance tip and the middle of the blade stop 7.5 cm either side of the clash point.
  - **The strike:** the lance tip lands 10 cm short of its left shoulder, on the pauldron rather than in it.
  - **The Tail Lash:** the barb stops 12 cm short of the middle of his wing wall.
  - **The parry:** the Execution's talon comes down 14 cm above his wing guard.
  - While a contact is being solved, each fighter's facing is locked, so the solve converges.

## Render times

| Pass | Where | Settings | Time |
|---|---|---|---|
| Cold open, 226 frames | Homebox, EEVEE | 1280×720, 16 samples, motion blur, volumes | 0.56 s/frame, 127 s |
| Logo, 120 frames | Homebox, EEVEE | the same | 0.64 s/frame, 77 s |
| Rite, 494 frames | Desktop RTX 3070, EEVEE slot 2, short chunks of 80–100 frames (frames 1–51 on homebox before the OOM rule) | the same | 0.90–0.98 s/frame; 1.85 s/frame for the chunk holding R06 and the real pilot. About 2–4 min per job, plus queue waits. |
| Rite v3 (real Void Seer), 494 frames | Desktop RTX 3070, EEVEE, chunks 1–62, 63–278, 279–360, 361–494 | the same | 1.08–1.17 s/frame (361–494 in 157 s); the R06 chunk is slower because of the pilot |
| v3 encode (both MP4s + bed) | Homebox, Blender VSE | review CRF 15, share CRF 28 | 70 s |
| v4 face-off, Rite frames 160–240, two passes per frame | Desktop RTX 3070, EEVEE, jobs 160–200 and 201–240 (slots 2 and 1 at once) | 1280×720, 24 samples, transparent film, its own compositor | 4.4–5.7 s per pass per frame; 418 s and 407 s per job, plus about 1–2 min of sync each |
| v4 face-off test stills (4 frames × 2 passes) | Desktop, EEVEE slot 2 | the same | about 42 s per job (r1, r2, r3, r3c) |
| v4 encode (both MP4s + bed) | Homebox, Blender VSE, sequencer cache off | review CRF 15, share CRF 28 | 70 s (41 s + 28 s); peak 1.1 GB. With the cache on, the second encode was killed at homebox's 6 GB cap. |
| v5 face-off (emote), Rite frames 160–240, two passes per frame | Desktop RTX 3070, EEVEE slot 2, jobs 160–200 then 201–240 | the same as v4 | 4.2–5.6 s per pass per frame; 370 s and 368 s of rendering, 457 s and 424 s per job with the sync |
| v5 test stills (8 frames × 2 passes), three rounds | Desktop, EEVEE slot 2 | the same | about 5.5 min per job with the sync (about 75 s of rendering) |
| v5 expression calibration (cropped face renders) | Homebox, EEVEE | 360×300, 12 samples | about 1.5–2 min per render |
| v5 encode (both MP4s + bed, then the preview) | Homebox, Blender VSE, sequencer cache off | review CRF 15, share CRF 28 | 72 s (42 s + 28 s), preview 7 s |
| Look frame: cold-open wide (C01, v1) | Desktop, Cycles OptiX | 1920×1080, 64 samples, denoised | 12.2 s |
| Look frame: clash (R04, v1 f182) | Desktop, Cycles OptiX | the same | 105.1 s |
| Look frame: logo (L01 f100) | Desktop, Cycles OptiX | the same | 17.7 s |

The look frames were not re-rendered for v2, as James asked for no finals yet. `--cycles-stills` now picks R04 f178, the same moment on the new grid.

## What works and what doesn't

**Works:**
- Cuts sit on the score's beats, and the clash and the strike land on beats.
- The white-out lands on bar 54's downbeat within half a frame.
- The silhouette never says whose body it is.
- The face-off: both heads read solid against the fight, each in its own colour with deep shadows and a rim. His eyes are narrowed and focused, with the flash's catchlight. Her violet glow is the brightest thing on her face.
- The face-off's performance (v5): his flinch on R05's flash, the push forward through the grind, and her sneer cracking the calm at the lock all read. Both heads breathe and are never still.

**Doesn't, yet:**
- The face-off, honestly:
  - In near-profile at 720p his eye is only about 30 px wide, so the life in it (the narrowing, the squint, the catchlight) is small on screen.
  - At her 35° turn her far eye shows only as a hot point at the nose bridge. The near eye's glow carries the "two eyes" read, which is clearer close up than at full frame.
  - Under opaque heads, the mechs in R05–R07 are hidden except in the gap between the faces.
  - The pilots' hair is rigid, so it doesn't move with the shudder.
  - (v5) His mouth barely changes in near-profile. His keys move only the near corner and cheek, and the lips can't part (pilot round-3 limit). So his snarl reads as gritted strain carried by the eyes, brows, cheek crease and head, not as bared teeth.
  - (v5) His reaction to the clash flash itself plays while the heads are still fading in (about 5–35%), so the flinch that reads is the one on R05's flash.
  - Through the grind and the lock the flash key flickers about ±15% frame to frame (`flick` in `build()`, kept from the blocking). It's most visible on his face; if it reads as strobing, that's the one constant to soften.
- The rushes read a little floaty in the wides.
- Vanguard's cobalt reads silver-blue under the flashes.
- The effects are keyed meshes.
- EEVEE sometimes warns "Shadow buffer full" (2051 of 2048).
- The late cuts are 10 frames each (R12–R17), quick enough that R13 and R14 barely register at full speed.

## Questions for James

1. The face-off is opaque at its peak (alpha-over at 100%), so the heads read solid and the fight shows only in the gap and above them. Would you rather it a touch translucent (say 85%), so the mechs ghost through the faces?
2. With the smooth edit there's no hard stop: the music runs on under the fall. Does the white-out still land hard enough, or should the bed dip under R18?
3. Should the hum carry over the black gaps, or should the black be silent?
