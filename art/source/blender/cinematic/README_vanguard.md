# Opening cinematic, segment 1: Vanguard, "The Vigil" (layout)

Phase 1 layout animatic and look frames for the Vanguard segment of the opening (treatment: `art/reference/cutscenes/opening/README.md`, James's direction of 2026-12-09). James approved the v3 edit on 2026-12-10, and it was rendered as a Cycles final (see Render times). Nothing here is loaded by the game.

A roofless gothic abbey church on a sea cliff on a sunny day. The pilot stands before a huge gnarled tree growing in the nave, then kneels. Unseen, the Vanguard lands beyond the breach in the seaward wall; the reveal opens on it kneeling in his pose, and as he stands it pushes up with him, heavy, shaking the ground. He turns over his left shoulder and looks up; the machine mirrors him a beat later, and the Well, a violet vortex, opens high in the sky over the sea.

## Files

| File | What it does |
|---|---|
| `opening_vanguard.py` | Story clock, the six shots and their cameras, lights, render settings, the mech-hidden, clipping and screen-geography check, Cycles look frames, sound bed, encoding, contact and cut sheets. |
| `opening_vanguard_env.py` | The abbey, terrain, cliff, ocean, tree, grass, sky, sun and vortex. |
| `opening_vanguard_cast.py` | The pilot (contract rig or proxy), the Vanguard (scaled to about 28 m for the cinematic, ×15), the shared performance and the retargeting. |
| `opening_vanguard_fx.py` | v2: the weight of the rise. Grit and sand shaken off the armour, clods and stones where its knee leaves the turf, dust at the foot plant, the settle and the landing. Analytic particles written by a frame-change handler: no cache, so any frame range renders on its own. |

The scene is rebuilt from scratch on every run, deterministically (seeded randomness, no simulation caches), in about 10–15 s.

## The shot list (v3)

24 fps, 494 frames, 20.571 s, conformed to the opening score (take 3 edit, on take 2's bar grid), section "The Vigil" (10.286–30.857 s): 12 bars at 140 BPM, one bar is 41.14 frames.

v3 answers James's note on v2 ("new cuts feel like it jumps all over the place") with a calmer edit of the same story, music and staging:
- **Six shots instead of nine.** Camera moves do what cuts did: the opening crane comes down and in to find him (absorbing "approach"), and one move rises from his boots to his face looking up into the tree (replacing "boots" and "the tree"). The kneel and the vigil are one shot.
- **The shot sizes step steadily:** wide → full → medium → close through the vigil. Then the reveal (low wide) pushes in to the machine's head, the eyes close-up, and the call pulls back out to the ending.
- **The geography holds:** the tree is screen right in every shot it is in, and the breach is behind him or screen left. The kneel opens with the trunk on the right edge, where v2 swung away to rubble and a wall. `--check` now asserts this across every cut.
- **The eyes beat is a real helmet close-up.** It is taken from the machine's right front, at its own eye height, from the land side (south-east). v2's insert was taken from below beside him, and the lance and the back spines hid the helmet.
  - Why a close-up rather than landing the flare inside the reveal or the call: the Vanguard stands 20 m north of him facing east, so every camera near him sees its right side or its back, and its eyes never read there.
  - The reveal now ends by tilting up and pushing in to its head as it settles, so the cut to the eyes continues the move. The call opens on him in the foreground, not on the angle the reveal ended on.
- **Story time is one continuous take:** no cut skips or repeats any, and the reveal is the anchor. It opens 0.3 s before he starts to rise (v2: 0.5 s), so the vigil's last frames hold his head lifting and the call opens as he turns. The mech's performance, effects and sound events are v2's, 5 frames sooner on screen: knee lift 338, foot plant 383, full height 386.
- **Cuts:** on bars 3, 5, 8 and 10. The eyes-to-call cut stays on bar 10½ (beat 3), as in v2: on a whole bar the call would have only 1.7 s for his turn, the machine's mirrored look a beat later, and the hold under the Well.

| # | Shot | Frames | Bars | Duration | Framing | Camera move | Action |
|---|---|---|---|---|---|---|---|
| 1 | The ruin | 1–123 | 0–3 | 5.12 s | Wide, high, from the land side (south-south-west), to a full shot of him from the south-west at 1.7 m; 30 mm | Crane down and in: one move, the distance shrinking geometrically so the push reads at an even rate, levelling off at the end | The ruin on its headland, the sea and the headlands behind; the camera comes down and finds him standing still before the windswept tree, its trunk and roots screen right (weight shift, breathing) |
| 2 | The tree | 124–206 | 3–5 | 3.46 s | Low (0.2 m) on his planted boots from the south, 30 mm, to a low-angle medium of his right profile, trunk and canopy screen right, 20 mm | Holds on the boots, then tilts up his body as his head lifts and follows his look up into the canopy, rising to 0.5 m and easing back | His boots on the flagstones among the grass; he looks up into the tree (frame 151), holds, then lowers his head as he starts to kneel: the cut is on that action |
| 3 | The vigil | 207–329 | 5–8 | 5.12 s | Medium of the kneel from the south-south-west, trunk and roots on the right edge, the breach behind, 35 mm, to v2's close-up of his right profile, 85 mm, f/2.2 | Holds through the kneel, then a slow push in arcing round to his profile (distance and lens eased geometrically, frames 216–305), then a slow creep | He kneels on his right knee (down by frame 230), bows his head, eyes closed; the drums enter (bar 6, frame 248). A far thud and a ground rumble (it lands, unseen, frame 316); his head starts to lift and the cut lands on it |
| 4 | The mirror | 330–411 | 8–10 | 3.42 s | v2's reveal: low, 5.5 m off him, the tree beside him, 16 mm; ends on its head and shoulders, 34 mm | Rises 0.3 → 0.7 m, tilts up 14° → 24°, arcs 2.4 m to screen left as it stands; at full height tilts on up and pushes in to its head as it settles (frames 387–411); shakes with its weight | Opens on the 28 m Vanguard kneeling beyond the breach in his pose, landing dust still drifting; his head lifts and its head follows. They rise together: it pushes off its knee (clods, stones and dust, frame 338), its rear foot plants (383), grit pours off the armour, and it settles at full height (386) with an overshoot. He stands small at its foot until the camera lifts away to its head |
| 5 | The eyes | 412–432 | 10–10½ | 0.88 s | Close-up of its helmet, three-quarter front, at its own eye height (about 19 m up), from the land side to the south-east; 85 → 95 mm | Slow push (zoom), following the head | Its eyes flare on the swell (frame 412); the last grit still falling |
| 6 | The call | 433–494 | 10½–12 | 2.58 s | Worm's-eye behind his left shoulder, both heads against the sky, 18 mm, to a low wide 22 m back, 16 mm | Holds as he turns, then a slow pull back from frame 440 (geometric, easing out; v2 flew 29 m in 1.4 s), rising to 2.5 m and easing the tilt from 29° to 14° | He turns over his left shoulder (from frame 431) and lifts his head to the Well (451); the Vanguard mirrors him a beat later, head and chest tipped right back (by 479). They end beneath the Well (upper left, over the sea): him tiny at its foot, the mech clear of the tree against the sky in the breach |

The cuts:

| Cut | Frame | Bar | From → to | What carries it |
|---|---|---|---|---|
| 1 → 2 | 124 | 3 | Full shot of him (south-west, 1.7 m up) → low on his boots (south) | A cut in on the same side; he is still |
| 2 → 3 | 207 | 5 | Low-angle medium, looking up → eye-level medium | On action: he lowers his head and starts to kneel |
| 3 → 4 | 330 | 8 | Close-up of his face → the reveal | On action: his head lifting, after the thud |
| 4 → 5 | 412 | 10 | The camera has tilted up to its head → its face and eyes | The swell; the eyes flare on the cut |
| 5 → 6 | 433 | 10½ | Its helmet → him in the foreground, the machine above | He starts to turn |

**Screen geography.** Every camera stands on the land (south) side of the nave's centre line (the 180° rule), so the east, where the tree is and where he and the machine face, is screen right.
- He faces screen right, toward the tree.
- The sea, the cliff edge and the breach are always behind him or screen left; the tree is always screen right of him and never left of frame centre.
- The mech kneels and rises behind him, a little to the sea side, through the breach; it is always left of the tree.
- `--check` asserts all of this for every shot and across every cut (see Checks).

## Staging

- **The nave** runs east–west on the cliff top (+Y is the sea). The near (south) wall is gone except a few courses of foundation.
- **The seaward wall** stands about 17 m, with tall lancets, hood moulds, buttresses and engaged shafts. One bay has collapsed to a few courses. The great breach (about 9.2 m) is open to the sky, stepped down to a knee-high sill of rubble, and the two bays east of it are broken down to about 10 m, so the machine stands clear above them.
- **The ends:** the gables rise to 28 m (west: the door and a great window) and 30 m (east: three lancets). A broken chancel arch crosses the east end.
- **He stands** facing the windswept tree (east), then kneels. His left shoulder is toward the sea, so "over his left shoulder" looks back over the sea, where the Well opens. v2 cut the walk on James's note: no walk on screen; the opening crane finds him already in place.
- **The Vanguard** (v2, about 28 m) kneels on a turf promontory beyond the breach, 25 m from the reveal camera and a little to the sea side of him. It lands unseen at the end of the vigil (heard, not seen), so it is never in shots 1–3. It mirrors his kneel and rise a few frames late (more while it pushes up), its front foot pinned and its lowest contact (foot, toe or knee) resting on the turf every frame: no sliding, no float. At full height a slow overshoot and recoil run through its torso and the cape-wing springs. The breach is cut where the reveal camera's line to it crosses the wall.
- **The Well** opens on their final eyeline, high over the sea, 30–40° up and north to north-north-west. It glows faintly from the first frame, at 0.12 of full strength, rises to 0.3 on the swell, and swells to 3.8 as they look up, so it reads clearly by the last frame.
- **The surroundings:**
  - uneven, rolling turf (the nave and his threshold stay level);
  - a worn footpath from the west door across the headland;
  - a churchyard of leaning gravestones and crosses, and fallen stones in the grass;
  - a dry-stone precinct wall with a gap for the path;
  - gorse (yellow flowers) and heather clumps along the walls and toward the cliff;
  - wildflower specks in the turf and on some grass blades;
  - bare rock breaking through the turf at the lip, and boulders and slabs along the edge;
  - three distant headlands in the haze.
- **The tree** is windswept toward the east: no limb reaches back over the kneeling spot, so the canopy stays clear of the reveal's sightline. Its trunk and roots are a mesh with real relief: displaced vertical bark ridges and knotted hollows, render-time subdivision, and buttress roots that climb the trunk before they meet the ground.
- **The terrain seam** in v1's wide is gone. The detailed ground now runs about ±110 m (coarser beyond the core), so its join with the far ground lies outside every shot.

## The shared performance (mirroring)

One performance drives both bodies.

1. His upper body is authored once in the Vanguard rig's own pose language (`gw_rig_common` Euler poses), evaluated by forward kinematics on the Vanguard's rest skeleton, and retargeted onto the pilot by bone direction, with the twist carried from the source's change from rest. Any rig that follows the pilots contract works.
2. His legs are IK with planted feet: a procedural walk along a spline path (stride from speed, heel strike, roll, heel-off pivoting on the ball, toe-off, swing arc), the pelvis height limited by leg reach (which gives the walk's bob), then the kneel. (v2: the walk still drives his arrival, but it ends before the first frame on screen.) The kneel's pelvis height is solved so the knee just touches the flagstones, for whatever proportions the rig has.
3. The evaluated pilot is baked to plain FK quaternions; the IK targets are removed.
4. The mech is retargeted from the baked pilot frame by frame, 3 frames late (8 while it pushes up off the knee; the head 2 more; in the call 9, about a beat), then run through the Vanguard's own damped springs at 0.8 stiffness. Its hips height follows his scaled ×15; then a contact solve shifts it so its front foot stays pinned and its lowest point rests on the turf. In the call its head and chest tip back further than his, so the look-up reads on the far silhouette. The cape-wing lifts a little in the surge and opens slightly as it turns to the sky; the lance hangs in the game's idle grip.

## The pilot

`opening_vanguard_cast.load_pilot()` uses `pilots/gw_pilots.py` whenever it exists: `load_pilot("vanguard")` appends `pilots/pilot_vanguard.blend` when present, else the helper builds its proxy. Only if the helper is missing or fails does this file build its own proxy with the contract's bones. Swapping in the real pilot needs no code change. It did exactly that mid-build: `pilots/pilot_vanguard.blend` landed, and this layout renders **the real pilot**. Face keys `expr_contemplative` (lowered lids in the vigil, opening as he rises) and `expr_blink` are keyed through the helper.

- **Hair:** his hair, brows and lashes are curves on the body (Deform Curves on Surface). This shot moves him by his root bone, inside the armature, so `load_pilot()` turns on the body's `add_rest_position_attribute`. Without it the hair stays where the rig was built.
- **Evaluation:** while the IK is recorded, the pilot's meshes and hair are hidden from the depsgraph, so 576 story frames take about 1 s.

## How to run it

Blender 5.2, from the repository root.

```bash
BL=/home/james/gwrev-render/bin/hb_blender    # on homebox, never the blender binary directly
S=art/source/blender/cinematic/opening_vanguard.py
$BL -b --factory-startup --python $S -- --layout --res 50 --samples 8   # one still per shot
$BL -b --factory-startup --python $S -- --check                         # mech hidden? clipping? feet?
# animatic frames (EEVEE, 1280x720): render them on the desktop, in short jobs (below)
$BL -b --factory-startup --python $S -- --cycles-stills --samples 128   # three look frames (use the desktop)
$BL -b --factory-startup --python $S -- --encode --work /home/james/gwrev-render/vanguard/desk   # score bed + review and share MP4s
python3 $S --sheets --work <dir> --out <dir>                            # contact sheet and cut sheet (frames either side of every cut)

# On the desktop GPU (frames come back under <local>/frames, stills under <local>/cycles):
art/source/blender/cinematic/desk_render.sh vanguard_a /home/james/gwrev-render/vanguard/desk_a $S --flat --frames 1-206     # then 207-494 as a second job
art/source/blender/cinematic/desk_render.sh vanguard_look /home/james/gwrev-render/vanguard/look $S --flat --cycles-stills --samples 128
# Cycles final, 1920x1080 (slot 1), two jobs; then merge both frames/ folders into one and --encode / --sheets it:
art/source/blender/cinematic/desk_render.sh vanguard_c1 /home/james/gwrev-render/vanguard/v3cyc/a $S --flat --cycles-final --samples 128 --frames 1-206
art/source/blender/cinematic/desk_render.sh vanguard_c2 /home/james/gwrev-render/vanguard/v3cyc/b $S --flat --cycles-final --samples 128 --frames 207-494
```

Options:
- `--out DIR`: deliverables (default `/tmp/gwrev/opening/vanguard`).
- `--work DIR`: frames and scratch (default `/home/james/gwrev-render/vanguard`).
- `--flat`: work = out, for desktop jobs.
- `--res PCT`, `--samples N`, `--stills 12,300`, `--threads N`, `--save-blend`.
- `--cycles-final`: render `--frames` (and `--stills`) with the look frames' Cycles settings (see Look). It is not called `--cycles`: Blender's Cycles add-on parses the arguments after `--` too, and rejects `--cycles` as an ambiguous abbreviation of its own `--cycles-device` and `--cycles-print-stats`.
- `--encode` reads the frames' width, so it takes either the 1280×720 animatic or the 1920×1080 final. It turns off the sequencer's cache and removes each encode scene when done. Otherwise the two 1080p encodes together outgrow hb_blender's 6 GB cap; with these settings they peak at 1.6 GB.

## Look

- **Sky and sun:** the CC0 Poly Haven HDRI `kloofendal_48d_partly_cloudy_puresky` (4K), rotated so its sun matches a sun lamp at 45° from the landward south-west. Its own sun disk is clamped out so the lamp owns the shadows in both engines.
- **Textures** (CC0, Poly Haven, 2K, all from the shared cache `gw-cine-assets/vanguard_vigil/`, listed in `gw-cine-assets/LICENSES.md`):
  - `medieval_blocks_03`, box-projected, greyed toward buff sandstone, with moss on the tops and damp at the foot;
  - `stone_tiles_02` for the nave's flagstones, mixed with `leafy_grass` by a painted mask (grass creeps in through the joints first);
  - `rock_face_03` for the cliff.
- **Procedural:**
  - the bark, with vertical furrows, knots and moss;
  - leaf cards with a cut-out pointed oval and translucency;
  - 63,000 grass blades;
  - the vortex, a log-spiral cloud swirl in the Well's violets (the look test's ramp: deep violet arms, mid violet, a pale lavender core), filtering the blue sky toward violet so it reads purple in daylight.
- **Wind:** displace modifiers read a cloud texture through an empty drifting downwind, weighted from root (0) to tip (1), so the grass and leaves move without any simulation.
- **Sea:** Blender's ocean modifier (displace mode) on a 2 m grid, with its foam on the crests plus a churned surf band against the cliff, from a per-vertex distance-to-cliff attribute.
- **Aerial perspective:** a camera-distance haze in the terrain, cliff, stone and sea shaders. A mist-pass haze haloed every edge against the sky, so it was dropped.
- **Mech materials:** cinematic CG versions of the palette: lacquered deep blue with clearcoat and edge wear, gilded trim with a faint glow, amber eyes and lance energy. Render-time subdivision is raised to 2.
- **Grade and finish:** AgX Medium High Contrast; soft bloom, vignette and fine grain in the compositor.
- **Animatic settings:** EEVEE at 1280×720, 16 TAA samples, no ray tracing, no motion blur.
- **Look frames:** Cycles on the desktop at 1920×1080, 128 samples, denoised, with motion blur.
- **Cycles final (v3):** the same settings for every frame (`--cycles-final --samples 128`): adaptive sampling (threshold 0.02), OpenImageDenoise, a 180° shutter (0.5), the pilot's full render subdivision, 6 bounces. Persistent data stays off, because the FX handler rewrites the grit and dust meshes every frame and subframe.
  - **Transparent bounces: 128.** The dust is dozens of overlapping alpha-blended icospheres, two surfaces each. At the look frames' old cap of 16, rays through the knee-lift and foot-plant clouds ran out of transparent bounces and went black, and the dust rendered as a dark, opaque mound at its knee and foot (first final pass, frames 345–460). At 128 it renders as the layout's soft tan puffs, for about 9% more time on dusty frames.
  - **Differences from the layout that are not faults:**
    - his boots show the asset's folded cuff at full subdivision, as in the pilot's own review renders;
    - his face and hair shade properly, without EEVEE's light patches;
    - the haze is a touch stronger.
  - **Not motion-blurred:** the falling grit. The handler moves its vertices directly, so Cycles sees no deformation to blur. At its size it reads as crisp specks; the camera, the mech and the pilot blur.

## Checks

`--check` writes `check.json`:
- **The mech is never seen before the reveal.** For every third frame of shots 1–3, about 40 surface samples per mech part are projected into the active camera, and each in-frame sample is ray-cast from the lens. **0 visible samples.** (It is hidden until the reveal opens, so this mostly guards against a cheat creeping back.)
- **Pilot clipping** against the tree, rubble, walls and masonry at the middle and last frame of every shot: **no overlaps**.
- **Screen geography (v3):** for every shot's first, middle and last frame, the sea, the breach, the tree, his head (it stands for him, since the close-ups crop his hips), the machine's helmet (from the reveal on) and the Well are projected to screen x and y. The check requires:
  - every camera on the land side of the nave's centre line, with east reading screen right;
  - the tree right of him, and never left of frame centre wherever it is ahead of the lens;
  - the breach left of the tree, and behind him or left of him;
  - the sea left of him or behind him, wherever he is in or near frame;
  - the machine left of the tree wherever both are in view;
  - the Well on the sea side (left of him or above him), and never in the right half of the frame.
  - Across every cut (the outgoing shot's last frame against the incoming shot's first), the tree keeps its side, and any landmark in view on both sides moves less than 0.9 in screen x.
  - All pass. The table is printed as `GEO` and `CUT` lines.
- **Feet:** the lowest point of each boot, every other frame. **Nothing is more than 1.5 cm under the flagstones.** The real pilot's boots reach well behind the ankle and ahead of the ball, so the walk lifts the ankle by about 3 cm at heel strike and toe-off. The kneeling foot keeps its toe flat whenever its ball is down.

## Known limitations

- **Hands:** his fingers stay at the rig's rest (straight). The shared pose language has no fingers, because the Vanguard's hands are fists. `gw_pilots.hand_pose()` could relax them.
- **The lance** is unchanged until James decides: the mech's right arm mirrors his relaxed hang, with the lance in the game's idle grip, pointing forward-down.
- **The mech stands on the turf** in v2 (the game's canon is that it never touches ground); the kneel and push-up need ground. It is about 28 m, larger than the 15–20 m of the brief, so it dwarfs the ruin.
- **The tree** is procedural: NURBS strands and roots turned into a displaced mesh, with leaf cards. It is not a scanned or CC0 tree; its leaves are flat cards.
- **The surroundings** are layout-grade: gravestones are extruded slabs and crosses; gorse and heather are noise-shaded blobs; the dry-stone wall is blocks with copings.
- **Grass** is placed densely only near the action. The far hills rely on the texture and the haze.
- **Wind** is texture displacement, not a simulation: blades sway, but nothing reacts to his feet.
- **Sound:** the temp bed is the opening score, take 3 edit (`/home/james/gwrev-render/music_opening/opening_score_take3_edit.mp3`), 10.286–30.857 s. Under it:
  - a whisper of wind and surf, the knee, and v2's landing rumble, all filtered noise made in the script (DSP, not generated by a model);
  - the game's own SFX, kept low: `dunk_slam` slowed for the unseen landing and the foot plant, `break_1` for the knee tearing out of the turf, `vanguard_servo` and `vanguard_metal` slowed for the rise and settle, `engage_1` on the swell and `vortex_ambience_1` under the call.

## Render times (2026-12-10)

- **Scene build:** 7–15 s on either machine (the pilot's IK is recorded in about 1 s).
- **EEVEE animatic, 1280×720, 16 samples:**
  - with the contract proxy pilot: 0.85 s a frame on the desktop's RTX 3070;
  - with the real pilot at full settings: about 5 s a frame on either machine. Profiling showed his hair, body and shape keys barely matter. The cost is render-time subdivision on his boots and collar, about 3 s a frame (0.7 s with it off).
  - The animatic therefore caps the pilot's subdivision at one level (`SUBSURF_LEVELS` keeps the originals), and the Cycles look frames restore it.
  - The animatic renders only on the desktop (the EEVEE slot), in two jobs: v3 runs about 2.9 s a frame for frames 1–206 and 3.0 s for 207–494 (grit, dust and the 28 m mech in most of shots 4–6). With both slots free, the whole animatic takes about 15 minutes.
- **Local Blender** on homebox runs only through `/home/james/gwrev-render/bin/hb_blender`: builds, checks and a few stills.
- **Cycles look frames** (desktop): see `/tmp/gwrev/opening/vanguard/cycles/times.txt`.
- **Cycles final (v3), 1920×1080, 128 samples, on the desktop's RTX 3070 (slot 1):**
  - frames 1–206: 22.0 s a frame, 76 min;
  - frames 207–494: 24.1 s a frame, 116 min;
  - shots 4–6 re-rendered after the transparent-bounce fix (frames 330–494): 25.7 s a frame, 71 min. The cap costs nothing on frames without dust.
  - The slowest frames are the vigil's f/2.2 close-up (about 31 s) and the plant (about 33 s). The whole film at the fixed settings would take about 3.3 hours.
  - Each job adds about 11 s of scene build and a minute of sync and pull-back.
- **Encoding** 1080p and 720p from the final's PNGs: 30 s and 25 s on homebox.
