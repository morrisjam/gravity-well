# Cinematic look-dev: "The Hollow returns"

`opening_hollow_lookdev.py` builds the end of the opening (beat 5 in `art/reference/cutscenes/opening/README.md`, target composition `keyframes/5_hollow_returns.png`). It renders the same shot two ways, so James can choose the opening's look:

- **A, cel:** the game's cel materials and ink outlines, lit for cinema, with bloom.
- **B, CG:** pre-rendered CG materials, volumetric mist, depth of field, motion blur, AgX, grain and a vignette.

Exploration only: nothing here is loaded by the game.

## What the script does

Every run rebuilds the scene from scratch, deterministically (seeded randomness, no simulation caches):

- **The Hollow.**
  - `duelist_model_v1.py` is executed without its final `main()` call, so the model, its 41-bone rig and the shared `gw_rig_common.py` machinery are used as they are.
  - Neither file, nor any `.blend`, is modified or re-saved.
  - This shot's own copy of the rig gets IK on the right arm, so the gripping claw stays planted on the lip while the body rises.
- **The Well.** New close-range geometry centred 0.25 m behind the Hollow:
  - a funnel of log-polar swirl bands whose spin slows as the Well settles;
  - a rounded dark-matter lip the claw can grip;
  - a glowing pool. Geometry nodes give it ripple rings from the breach, the grip and the crown, plus a meniscus that rides up round whatever part of the body pierces it.
- **Animation.**
  - Keyed poses are eased with the rig's monotone splines.
  - Each channel then samples the track a few frames late (shoulders lead; neck, skull, free arm and wings trail).
  - Everything runs through the rig's damped springs, and a slow breath is layered on at the top.
  - The skull's final pitch and yaw are solved so the sockets look straight down the lens, chin slightly down.
- **Dark matter.**
  - About 70 drips gather on the claws, elbows, jaw and wing hooks as they leave the pool. They hang, stretch, fall and vanish into the pool.
  - Four strands stretch from the forearm, the jaw and the left hand until they snap.
  - A shader mask keeps a wet sheath near the pool, with streaks that slide down the body more slowly than it rises.
- **Timeline** (24 fps; picture runs frames 1–240, then 24 frames of black):

  | Frame | Beat |
  |---|---|
  | 1–60 | The Well settles. |
  | 60–86 | A beat too long. |
  | 86 | The claw breaks the light. |
  | 126 | It grips the lip (bone creak). |
  | 146 | The crown breaks the surface. |
  | 198 | The rise ends; settle and breath. The wings ride up from folded tight into the cloak fold. |
  | 206 | The skull lifts toward the lens. |
  | 222 | The eyes flare (low hit and ember). |
  | 241 | Smash to black. |

- **Sound.** The bed is mixed from the game's own SFX only (`apps/game-web/public/assets/audio/sfx/`); nothing is generated:
  - faint `vortex_ambience_1` sinking to near-silence;
  - `hollow_bone_2` and `hollow_bone_1` slowed for the creak;
  - for the eyes: `dunk_slam_2` slowed and low-passed under a quiet low swell from `well_fall_2`, plus `hollow_ember_3`;
  - a hard cut to silence on the black.

## How to run it

Blender 5.2, from the repository root. Output goes to `/tmp/gwrev/opening/hollow_lookdev/` unless `--out` says otherwise.

```bash
BL=~/opt/blender-5.2.0-linux-x64/blender
S=art/source/blender/cinematic/opening_hollow_lookdev.py
$BL -b --factory-startup --python $S -- --look cel --stills                 # key-frame stills
$BL -b --factory-startup --python $S -- --look cel --frames 1-240           # the animation, cel
$BL -b --factory-startup --python $S -- --look cg --frames 1-240            # the animation, CG
$BL -b --factory-startup --python $S -- --look cg --cycles-stills           # Cycles stills (CPU)
$BL -b --factory-startup --python $S -- --look cel --check                  # interpenetration report
$BL -b --factory-startup --python $S -- --look cg --save-blend              # writes opening_hollow_lookdev.blend here
$BL -b --factory-startup --python $S -- --encode                            # sound bed + four MP4s
python3 $S --sheets                                                         # contact sheets + A/B still
```

Other options:
- `--res PCT`: preview scale.
- `--samples N`: EEVEE TAA samples, or Cycles samples with `--cycles-stills`.
- `--stills-frames 1,86,126`: override the key-frame list.
- `--pose-views`: posing views with the pool hidden.
- `--diag`: per-still heights of the head, wings and claws above the pool.

Outputs:
- `cel/frames/`, `cg/frames/`: PNG frames.
- `cg/cycles/`: the Cycles stills.
- `audio/hollow_returns_bed.wav`
- `hollow_returns_{A_cel,B_cg}_{review_1080p,share_720p}.mp4`
- `contact_{cel,cg}.png`, `compare_eyes_lit.png`
- `check.json`

## Render times (homebox: Ryzen 9 8845HS, Radeon 780M)

All at 1920×1080. Building the scene takes 60–100 s before the first frame; most of that is the stare solver and the wing aims.

| Pass | Settings | Time |
|---|---|---|
| A cel, EEVEE | 48 TAA samples, bloom | **5.7 s/frame** mean on its own (3.6 s early on, 9–12 s once the whole body is out of the pool). 9.2 s/frame in the final pass, which shared the GPU with the CG render. |
| B CG, EEVEE | 48 samples; volumetric mist, ray tracing, DOF, 4-step motion blur, grain | **13.5 s/frame** mean (10.5–18 s), about 54 min for 240 frames. The machine was shared with the Cycles stills, then the cel pass, throughout. Single CG stills on their own took 15–19 s at 64 samples. |
| B CG, Cycles stills | CPU, 64 samples, adaptive, OpenImageDenoise, 12 threads, sharing the machine with the EEVEE render | claw grip (f134) **158 s**; rising (f180) **190 s**; eyes lit (f228) **247 s** |
| Encode | Blender sequencer, H.264 + AAC | about 12 s per review MP4 (CRF 15, AAC 320k); about 7 s per share MP4 (720p, CRF 28, AAC 128k) |

A full Cycles animation isn't worth it on this CPU: at around 3–4 min per frame, it would take 12–16 hours.

## Known limitations

- **The model at close range.**
  - The game mesh is low-poly. The CG look adds render-time subdivision on the skull, jaw, claws, pauldron and body lofts; the rig and the checks are unaffected.
  - The claws are a row of rigid blades, so the grip is a palm-down hook over the crest, not fingers wrapping the edge.
  - The chest core and its halo are the model's own and still read as a small orange disc.
- **Interpenetration.** `--check` samples every other frame from the breach and counts only faces above the pool surface (below it nothing can be seen). What remains in `check.json`:
  - the claw roots sit inside the knuckle housing by design (at most 8 triangles);
  - the right wing's scapula grazes a pauldron spike for two frames (162–164) as the shoulder clears the surface;
  - one or two triangles of arm against the ribs on the last three frames.
  - None of these is visible at the shot's framing.
- **Light.**
  - EEVEE doesn't light the scene from emissive surfaces, so the vortex's glow is faked with area lights: the pool disc, wall fills and a bounce behind the camera.
  - The Cycles stills light the scene from the emission itself as well, so they come out a little warmer and brighter. Finals would rebalance the lights for one engine.
  - In EEVEE the big pool light's specular is turned down for the CG look: at full strength it greys out every rough surface above it.
- **Cel ink lines.** These are the game's inverted hulls, scaled each frame for about 4 px at 1080p. Parts nearer the camera (the gripping claw) draw slightly heavier lines.
- **Dark matter.**
  - Drips are keyed objects and strands are keyed curves, not a fluid simulation: there is no splash where drips fall back in.
  - The cling mask is world-space by design (it slides down as the body rises), so it can read as stripes on the claws.
- **The Well is a cinematic cheat.** The pool is about 2 m across and the Well is centred behind the Hollow so its core lights the silhouette; the in-game Well is far larger.
- **Sound.** The game's SFX are slowed and filtered only; there is no music. The cut to black is a hard audio cut, by intent.


## Rendering on the desktop GPU

Homebox's Blender has no GPU device for Cycles, so final renders go to the desktop's RTX 3070 (Blender 5.2, OptiX). `desk_render.sh` does the round trip:

```bash
art/source/blender/cinematic/desk_render.sh <job> <local_out_dir> <script, repo-relative> [script args...]
```

1. **Sync:** it ships `art/source/blender` and the game's SFX (plus `GW_DESK_SYNC` paths) to `C:/Users/jmorr/gw-render/repo`.
2. **Render:** it runs the script there through `desk_gpu_boot.py`, which turns on OptiX and forces every Cycles render onto the GPU, passing `--out` to a job folder.
3. **Pull back:** it copies that folder into `<local_out_dir>`.

All jobs queue on `/tmp/gwrev/desk_gpu.lock`, so only one uses the GPU at a time. Scripts should take `--out`, resolve their own paths from `__file__`, and leave encoding to homebox (Blender's bundled Python on the desktop has no PIL or ffmpeg).

**Measured on 2026-12-09:** Cycles at 1920×1080, 64 samples, denoised, takes about 19 s a frame (the first render adds about 70 s of kernel warm-up), against 158–247 s on homebox's CPU. Scene build and baking still run on the desktop's CPU first.
