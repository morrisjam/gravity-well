# Opening cinematic, segment 1: Vanguard, "The Vigil" (layout)

Phase 1 layout animatic and look frames for the Vanguard segment of the opening (treatment: `art/reference/cutscenes/opening/README.md`, James's direction of 2026-12-09). Nothing here is approved or loaded by the game.

A roofless gothic abbey church on a sea cliff on a sunny day. The pilot walks in and kneels before a huge gnarled tree growing in the nave. As he stands, the Vanguard stands up in the same pose beyond the cliff edge, seen through the breach in the seaward wall. The camera pulls out and up as he turns to look over his left shoulder, the machine mirroring him, and the Well, a violet vortex, opens high in the sky over the sea.

## Files

| File | What it does |
|---|---|
| `opening_vanguard.py` | Story clock, the nine shots and their cameras, lights, render settings, the mech-hidden and clipping check, Cycles look frames, sound bed, encoding, contact sheet. |
| `opening_vanguard_env.py` | The abbey, terrain, cliff, ocean, tree, grass, sky, sun and vortex. |
| `opening_vanguard_cast.py` | The pilot (contract rig or proxy), the Vanguard at 18 m, the shared performance and the retargeting. |

The scene is rebuilt from scratch on every run, deterministically (seeded randomness, no simulation caches), in about 10–15 s.

## The shot list (v2)

24 fps, 494 frames, 20.571 s, conformed to the opening score (take 3 edit, on take 2's bar grid), section "The Vigil" (10.286–30.857 s): 12 bars at 140 BPM, one bar is 41.14 frames. Every cut sits on a bar line except the last, on bar 10½. The Vanguard is fully up as shot 8 opens on its eyes (frame 412), which flare on that frame.

Story time is continuous: cuts skip story time (elisions in the walk) but never repeat it, and shots 7–9 are continuous.

**Screen geography (v2).** Every camera stands on the land (south) side of the nave, looking north to north-east (the 180° rule).
- He walks screen-left to screen-right into the nave.
- The sea, the cliff edge and the breach are always behind him or screen-left; the tree is always screen-right of him.
- The mech rises behind him from the sea side, through the breach.
- `--check` asserts this for every shot (see Checks).

| # | Shot | Frames | Bars | Duration | Framing | Camera move | Action |
|---|---|---|---|---|---|---|---|
| 1 | The ruin | 1–82 | 0–2 | 3.42 s | Wide, high, from the land side; 30 mm | Slow crane down, drifting right with him | The ruin on its headland: churchyard, footpath, dry-stone walls, gorse, the sea and distant headlands behind; he walks in through the west door, tiny |
| 2 | Stride | 83–123 | 2 | 1.71 s | Low insert at ankle height; 35 mm | Tracking alongside | Boots on the flagstones, grass and wildflowers blowing |
| 3 | Approach | 124–165 | 3 | 1.75 s | Wide, behind him; 26 mm | Slow push | He walks toward the windswept tree; the broken chancel arch beyond |
| 4 | The tree | 166–206 | 4 | 1.71 s | Low angle from the land side; 20 mm | Locked off, tilts up with his look | He stops and looks up; the tree's buttress roots and bark screen-right |
| 5 | The kneel | 207–247 | 5 | 1.71 s | Medium, side profile; 42 mm | Slow push | He kneels on his right knee; the empty breach behind him |
| 6 | The vigil | 248–329 | 6–7 | 3.42 s | Close-up, his right profile; 85 mm, f/2.2 | Slow push | Head bowed and turned a little to the lens, eyes closed; drums enter |
| 7 | The mirror | 330–411 | 8–9 | 3.42 s | Low, 5.5 m off him, the tree beside him; 30 mm | Rises 0.3 → 0.7 m and tilts up 14° | He stands; straight behind him, through the breach and beyond the cliff, the Vanguard rises into frame until it fills most of the frame height, towering over him |
| 8 | The eyes | 412–432 | 10 | 0.88 s | Long lens on the mech's helmet; 95–105 mm | Slow push (zoom) | Its eyes flare on the bar; the Well faint behind it |
| 9 | The call | 433–494 | 10½–12 | 2.58 s | Medium two-shot to a low wide; 30 → 18 mm | Pulls straight back and up along the reveal's line, tilting up | He turns to look over his left shoulder, then lifts his head to the Well; the Vanguard mirrors him a beat later. They end small beneath the Well, the mech still framed in the breach |

## Staging

- **The nave** runs east–west on the cliff top (+Y is the sea). The near (south) wall is gone except a few courses of foundation.
- **The seaward wall** stands about 17 m, with tall lancets, hood moulds, buttresses and engaged shafts. One bay has collapsed to a few courses. The great breach (about 7.8 m) is an old window whose pointed head still spans a hole down to a knee-high sill of rubble.
- **The ends:** the gables rise to 28 m (west: the door and a great window) and 30 m (east: three lancets). A broken chancel arch crosses the east end.
- **He enters** by the west door, walks east and kneels facing the windswept tree. His left shoulder is then toward the sea, so "over his left shoulder" looks back over the sea, where the Well opens.
  - James suggested he walk screen-right to screen-left. With the sea behind him, that would turn his left shoulder away from the sea, so he walks left to right instead. The rest of the suggestion holds: the sea is always behind or screen-left, and the breach always opens toward it.
- **The Vanguard** waits 30 m behind him as seen from the reveal camera, about 9 m beyond the cliff edge. It kneels hidden 24 m below its standing height (hips at 10 m). As he stands it rises 24 m in 2.5 s into the breach behind him. The breach is cut where that line crosses the wall, and the final wide pulls back along the same line, so the breach frames it in both.
- **The Well** opens on their final eyeline, high over the sea, 28–42° up and north to north-north-west. It glows faintly from the first frame, at 0.12 of full strength, rises to 0.3 on the swell, and swells to 3.8 as they look up, so it reads clearly by the last frame. At the cut into the call the mech hovers 10.5 m lower (a cut cheat), so the call camera sees it from the chest up over the cliff lip, framed in the breach.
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
2. His legs are IK with planted feet: a procedural walk along a spline path (stride from speed, heel strike, roll, heel-off pivoting on the ball, toe-off, swing arc), the pelvis height limited by leg reach (which gives the walk's bob), then the kneel. The kneel's pelvis height is solved so the knee just touches the flagstones, for whatever proportions the rig has.
3. The evaluated pilot is baked to plain FK quaternions; the IK targets are removed.
4. The mech is retargeted from the baked pilot frame by frame, 3 frames late (the head 5), then run through the Vanguard's own damped springs at 0.8 stiffness. It gets the weight of a colossal body but keeps the same pose. Its hips follow his hips' offsets scaled ×9.6, plus a 2.3 s rise up past the cliff edge and a slow hover bob. The cape-wing lifts a little in the surge and opens slightly as it turns to the sky; the lance hangs in the game's idle grip.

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
python3 $S --sheets                                                     # contact sheet

# On the desktop GPU (frames come back under <local>/frames, stills under <local>/cycles):
art/source/blender/cinematic/desk_render.sh vanguard_k1 /home/james/gwrev-render/vanguard/desk $S --flat --frames 1-70   # ... to 494
art/source/blender/cinematic/desk_render.sh vanguard_look /home/james/gwrev-render/vanguard/look $S --flat --cycles-stills --samples 128
```

Options:
- `--out DIR`: deliverables (default `/tmp/gwrev/opening/vanguard`).
- `--work DIR`: frames and scratch (default `/home/james/gwrev-render/vanguard`).
- `--flat`: work = out, for desktop jobs.
- `--res PCT`, `--samples N`, `--stills 12,300`, `--threads N`, `--save-blend`.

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
  - the vortex, a log-spiral cloud swirl, additive over the daylight.
- **Wind:** displace modifiers read a cloud texture through an empty drifting downwind, weighted from root (0) to tip (1), so the grass and leaves move without any simulation.
- **Sea:** Blender's ocean modifier (displace mode) on a 2 m grid, with its foam on the crests plus a churned surf band against the cliff, from a per-vertex distance-to-cliff attribute.
- **Aerial perspective:** a camera-distance haze in the terrain, cliff, stone and sea shaders. A mist-pass haze haloed every edge against the sky, so it was dropped.
- **Mech materials:** cinematic CG versions of the palette: lacquered deep blue with clearcoat and edge wear, gilded trim with a faint glow, amber eyes and lance energy. Render-time subdivision is raised to 2.
- **Grade and finish:** AgX Medium High Contrast; soft bloom, vignette and fine grain in the compositor.
- **Animatic settings:** EEVEE at 1280×720, 16 TAA samples, no ray tracing, no motion blur.
- **Look frames:** Cycles on the desktop at 1920×1080, 128 samples, denoised, with motion blur.

## Checks

`--check` writes `check.json`:
- **The mech is hidden before he stands.** For every third frame until he is well up off his knee, about 40 surface samples per mech part are projected into the active camera, and each in-frame sample is ray-cast from the lens. The result was **0 visible samples** in every shot before the rise.
- **Pilot clipping** against the tree, rubble, walls and masonry at the middle and last frame of every shot: **no overlaps**.
- **Screen geography (v2):** for every shot's first, middle and last frame, the sea, the breach, the pilot and the tree are projected to screen x (his head stands for him, since the close-ups crop his hips). The check requires the tree right of him, the breach left of the tree, and the sea left of him or behind him.
- **Feet:** the lowest point of each boot, every other frame. **Nothing is more than 1.5 cm under the flagstones.** The real pilot's boots reach well behind the ankle and ahead of the ball, so the walk lifts the ankle by about 3 cm at heel strike and toe-off. The kneeling foot keeps its toe flat whenever its ball is down.

## Known limitations

- **Hands:** his fingers stay at the rig's rest (straight). The shared pose language has no fingers, because the Vanguard's hands are fists. `gw_pilots.hand_pose()` could relax them.
- **The lance** is unchanged until James decides: the mech's right arm mirrors his relaxed hang, with the lance in the game's idle grip, pointing forward-down.
- **The mech hovers.** The game's canon is that it never touches ground. Its legs copy his kneel and stand in mid-air.
- **The tree** is procedural: NURBS strands and roots turned into a displaced mesh, with leaf cards. It is not a scanned or CC0 tree; its leaves are flat cards.
- **The surroundings** are layout-grade: gravestones are extruded slabs and crosses; gorse and heather are noise-shaded blobs; the dry-stone wall is blocks with copings.
- **The mech hovers** in the final wide: from the land side its legs hang above the cliff top, beyond the edge.
- **Grass** is placed densely only near the action. The far hills rely on the texture and the haze.
- **Wind** is texture displacement, not a simulation: blades sway, but nothing reacts to his feet.
- **Sound:** the temp bed is the opening score, take 3 edit (`/home/james/gwrev-render/music_opening/opening_score_take3_edit.mp3`), 10.286–30.857 s. Under it:
  - a whisper of wind and surf, with footsteps and the knee, all filtered noise made in the script (DSP, not generated by a model);
  - the game's own SFX, kept low: `vanguard_servo` and `vanguard_metal` slowed, a low `thruster_loop`, `engage_1` on the swell and `vortex_ambience_1` under the call.

## Render times (2026-12-09)

- **Scene build:** 7–15 s on either machine (the pilot's IK is recorded in about 1 s).
- **EEVEE animatic, 1280×720, 16 samples:**
  - with the contract proxy pilot: 0.85 s a frame on the desktop's RTX 3070;
  - with the real pilot at full settings: about 5 s a frame on either machine. Profiling showed his hair, body and shape keys barely matter. The cost is render-time subdivision on his boots and collar, about 3 s a frame (0.7 s with it off).
  - The animatic therefore caps the pilot's subdivision at one level (`SUBSURF_LEVELS` keeps the originals), and the Cycles look frames restore it.
  - The animatic renders only on the desktop (the EEVEE slot), in two jobs of 247 frames.
- **Local Blender** on homebox runs only through `/home/james/gwrev-render/bin/hb_blender`: builds, checks and a few stills.
- **Cycles look frames** (desktop): see `/tmp/gwrev/opening/vanguard/cycles/times.txt`.
