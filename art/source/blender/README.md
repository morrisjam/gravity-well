# Blender Sources

## Stage sources

The V1 and V2 stage sources remain deterministic and pinned to Blender `2.92.0`. The separate V3 funnel candidate is pinned to Blender `5.2.0 LTS`; it does not migrate or overwrite either rollback source.

Generate either source scene, runtime GLB, review still, and metrics from the repository root:

```powershell
& "C:\Program Files\Blender Foundation\Blender 2.92\blender.exe" --background --python art/source/blender/wormhole_arena_lip_v1.py
& "C:\Program Files\Blender Foundation\Blender 2.92\blender.exe" --background --python art/source/blender/wormhole_arena_depth_v2.py
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --python art/source/blender/wormhole_arena_funnel_v3.py
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --python art/source/blender/wormhole_arena_rift_v4.py
```

The V1 source writes:

- `art/source/blender/wormhole_arena_lip_v1.blend`
- `apps/game-web/public/assets/stages/wormhole/wormhole-arena-lip-v1.glb`
- `art/review/wormhole_arena_lip_v1.png`
- `art/review/wormhole_arena_lip_v1.metrics.json`

The V2 depth source writes:

- `art/source/blender/wormhole_arena_depth_v2.blend`
- `apps/game-web/public/assets/stages/wormhole/wormhole-arena-depth-v2.glb`
- `art/review/wormhole_arena_depth_v2.png`
- `art/review/wormhole_arena_depth_v2.metrics.json`

The V3 funnel source writes:

- `art/source/blender/wormhole_arena_funnel_v3.blend`
- `apps/game-web/public/assets/stages/wormhole/wormhole-arena-funnel-v3.glb`
- `art/review/wormhole_arena_funnel_v3.png`
- `art/review/wormhole_arena_funnel_v3.metrics.json`

The V4 rift source writes:

- `art/source/blender/wormhole_arena_rift_v4.blend`
- `apps/game-web/public/assets/stages/wormhole/wormhole-arena-rift-v4.glb`
- `art/review/wormhole_arena_rift_v4.png`
- `art/review/wormhole_arena_rift_v4.metrics.json`

The checked-in Python sources are authoritative. The `.blend` files are retained for visual inspection and manual exploration, while the GLBs are the only Blender outputs loaded by the game. V2 imports the pinned V1 geometry helpers without modifying V1 output, so both presets remain independently reproducible. V3 is an isolated, low-poly open funnel with no centre cap. V4 preserves that rollback candidate and replaces its depth bands with converging longitudinal ribs, a three-part asymmetric combat shelf, and sparse flow shards. Both remain selectable prototypes until direct play and target-hardware review approve one.

## Character sprite sources

The Vanguard and Duelist sprite candidates use a separate Blender `5.2.0 LTS` lane. Each turns one controllable proxy into the existing eight-frame `4 x 2` runtime contract instead of asking an image model to redraw each pose independently. Vanguard uses deterministic Eevee supersampling; Duelist uses deterministic Workbench studio rendering because its thin diagonal lance exposed Eevee edge jitter on repeated headless runs.

Generate the source scene, transparent review frames, exact-size PNG candidates, and metrics from the repository root:

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --python art/source/blender/vanguard_sprite_v1.py
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --python art/source/blender/duelist_sprite_v1.py
npm run character:sprite-source-validate
```

The final command is the CI-safe verification path. It does not launch Blender; it checks the recorded source and helper hashes, concept provenance, review frames, runtime PNG hashes and dimensions, presentation links, and byte budgets.

The source writes:

- `art/source/blender/vanguard_sprite_v1.blend`
- `art/review/vanguard_sprite_v1_frames/*.png`
- `art/review/vanguard_sprite_v1_atlas.png`
- `art/review/vanguard_sprite_v1_portrait.png`
- `art/review/vanguard_sprite_v1.metrics.json`
- `apps/game-web/public/assets/characters/vanguard/vanguard-alpha-atlas-v2.png`
- `apps/game-web/public/assets/characters/vanguard/vanguard-alpha-portrait-v2.png`

The generated concept image is a visual reference, not runtime content. The Python source remains the authoritative model, pose, camera, palette, and export definition. The original Vanguard SVGs remain available for content-only rollback.

The Duelist source writes the corresponding files under `duelist_sprite_v1*` and `apps/game-web/public/assets/characters/duelist/duelist-alpha-*-v2.png`. It imports the checked-in deterministic render/export helpers from the Vanguard source but owns separate geometry, materials, posing, camera framing, and metrics. The original Duelist SVGs remain available for content-only rollback.

## Shared fighter machinery

`gw_rig_common.py` holds what the rigged fighters share: cel materials and ink outlines, the lofted, sculpted, plated and projected part builders, keyed poses run through damped springs, baking, the clipping check, review rendering, glTF export and metrics. Each character script fills in its state object `S` (palette, bones, springs, IK arms, clips, effect cues, output paths) and calls the helpers. It isn't run on its own.

## Vanguard model v2 (rigged 3D)

`vanguard_model_v2.py` builds the approved v2 Vanguard (see "Design amendments v2" in `art/reference/vanguard/README.md`). A continuous, smoothly weighted bodysuit carries rigid armour plates on a 30-bone armature. The right arm can switch to IK, so lance thrusts travel in a straight line along the lance's own axis. Key poses are interpolated with monotone splines. Every bone except the hips, root and lance target then chases its pose through a damped spring, which gives follow-through and settle. Effect anchors (`fx_lance_tip`, `fx_wing_tip`, `fx_wing_mid`, `fx_back`, `fx_chest`, `fx_foot_*`, `fx_eye_*`) are empties parented to bones, so real-time effects follow the animation.

The script bakes these clips into the `.blend`:

- movement and attacks: `idle` (the fighting hover, a floating squat), `rest` (the upright hover kept for the round's countdown), `glide`, `boost`, `launch`, `parry`, `dunk`, `bastion` (the Guard Bastion special);
- reactions: `break`, `helpless`, `dunked`, `recover`;
- review: `wing_cycle`.

The default review look is cel shaded (`--style toon`): flat key-light bands with cool shadows, one hard highlight band on metal, a rim, and inverted-hull ink outlines. `--style plain` renders the untextured look.

```bash
blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py
blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py -- --poses glide,launch_extend --no-save
blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py -- --check --clips dunk --no-save
blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py -- --export-glb --no-save
python3 art/source/blender/vanguard_model_v2_review.py
```

The first command writes `art/source/blender/vanguard_model_v2.blend`, runs the clipping check and renders stills, key poses and clip frames under `art/review/vanguard_model_v2/`. `--check` reports frames where the wing, lance, limbs and torso interpenetrate beyond the rest pose and writes `vanguard_model_v2.clipping.json`. The review script, run with the system Python and Pillow, composes the review sheets plus one GIF per clip.

`--export-glb` writes `apps/game-web/src/view/fighter3d/generated/vanguard-v2.glb`: a skinned glTF with every action baked, including the IK, plus the effect anchors. It always exports the plain materials. Alongside it, `vanguard-v2.fx.json` lists each clip's effect cues in clip frames (`FX_EVENTS` in the script).

All five game exports add two armour meshes in the rest pose. Both share the existing skin and material palette. Combat uses the original body and `field_armour`. The introduction, victory and 3D workshop also draw `close_armour`. The loader separates mesh nodes prefixed `close_` before merging by material. Keeping both sets in one GLB avoids a second request when the camera cuts.

| Fighter | Blender source for the additional geometry | Attachment |
| --- | --- | --- |
| Vigil | `vanguard_detail.py` | The fingers hold a closed grip and follow the hand bones. Each quill moves with its wing plate. |
| Void Seer | `void_seer_detail.py` | The crest and cheek plates follow the head. Each claw retains its own joint. |
| The Hollow | `duelist_detail.py` | The mandible follows the jaw separately from the skull. Only the right shoulder carries the iron plate. |
| The Abyssal | `abyssal_detail.py` | Lens surrounds turn with the eyes. Strakes break at each mantle joint. |
| Carillon | `bell_detail.py` | The socket frame and tracery stay on the bell body, clear of the moving lids. |

For an armour check, run the fighter's model script with `-- --export-glb --check --no-save`. The model builds the extra parts before any scale correction. `gw_armour.py` marks their layers and keeps the pieces separate through the clipping check so their body regions remain available. The GLB export joins each layer just before writing. Check the resulting report in `art/review/<asset-id>/` and inspect the close-ups from both sides in the game. The region tests do not cover details attached to the same bone.

To inspect the detailed model in Blender, run the export command without `--no-save` in a scratch checkout. It writes the detailed version to the same blend path as the base model. The opening scenes call the base character builders with the game detail disabled. Regenerating the game GLBs leaves the opening movie intact.

The game loads these through `src/view/fighter3d/`:

- `fighterGlb.ts`: a constrained skinned-GLB parser, so no general-purpose loader enters the bundle.
- `fighterRig.ts`: samples and blends the baked clips and skins the meshes in its own cel shader (`toonMaterials.ts`), with outline shells a fixed screen width.
- `clipMapping.ts`: maps each snapshot state to clip segments timed to the move's frame data.
- `fighterFx.ts`: drives shields, the Bastion diamond wall, thrust streaks, impacts and boost trails from the anchors and cues.
- `palettes.ts`: six colourways.

The renderer is opt-in through Settings → "Fighters: 3D (experimental)", or `?fighters3d=1`. The 3D code and the GLB load lazily, so sprite players download neither. `apps/game-web/character-3d-workshop.html`, a workshop-only page, plays any clip freely on the game's stage with per-fighter palettes.

## Duelist model v1 (rigged 3D, the Hollow)

`duelist_model_v1.py` builds the Duelist as the Hollow (proposal v2 in `art/reference/duelist/README.md`, with its recommended answers). A thin sinew bodysuit carries rigid parts: a skull helm with ember pinpoints and a hinged jaw, a bone ribcage round a burning core, rust sinew bands with ember cracks between them, one relic iron pauldron on the right shoulder, four claws per hand and taloned feet. Each wing is a bat arm (arm, forearm, three fingers) whose membranes are thin closed solids skinned across the fingers, with torn hems and holes cut in the geometry. The rig has 41 bones, Vanguard's 20 body bone names plus a jaw, eight claws and six bones per wing, and only the root is a control bone.

Wing states are posed by aiming: each wing bone points along a direction given in the chest's frame (`aim_pose`), so the cloak, snapped-shut, flared and glide states ride the body's hunch. Clips bake as `DU_<name>`:

- movement and attacks: `idle`, `glide`, `boost`, `launch` (a rake), `dunk` (a pounce), `dash` (the Pressure Dash), `parry`;
- reactions: `break`, `helpless`, `dunked`, `recover`;
- review: `wing_cycle`.

Effect cues reuse Vanguard's cue types, and the runtime's anchor names map onto the Hollow: `fx_lance_tip` / `fx_lance_butt` on the right claw and wrist, `fx_wing_*` on the far wing, `fx_back` between the wing roots, `fx_chest` on the core, `fx_foot_*` on the talons and `fx_eye_*` on the pinpoints.

```bash
blender --background --factory-startup --python art/source/blender/duelist_model_v1.py -- --stills --no-save
blender --background --factory-startup --python art/source/blender/duelist_model_v1.py -- --check --export-glb --no-save
```

## Abyssal model v1 (rigged 3D, the third fighter)

`abyssal_model_v1.py` builds the Abyssal, concept Abyssal B (`art/reference/abyssal/README.md`): an armoured cephalopod war-machine that hunts mantle-first. Rigid plates ride smoothly skinned cores:

- the mantle is three faceted armour segments that step out over each other like stacked cones, crest-etched on both flanks, ending in a harpoon head: two canted, swept fins plus fixed dorsal and ventral barbs;
- a cluster of seven sea-green eyes sits on each flank of the head, between the mantle's rim and the crown collar;
- three jet nozzles emerge from a spiked dorsal shroud, each with a glowing core and a translucent pilot flame;
- two whip arms (eight bones and a club) end in grapnel hook-clubs;
- six tentacles (four bones each) carry two overlapping armour collars per bone.

Parts carry no subdivision, so the whole fighter is about 12,600 triangles (the shared budget allows about 16,000). The rig has 53 bones: `root`, `body` at the eye cluster, `eyes`, `mantle_1`–`3`, `fin.L` / `fin.R`, `jet.C` / `jet.L` / `jet.R`, `whip.L_1`–`8` and `club.L` (mirrored for `.R`), and `tentacle_1_1`–`tentacle_6_4`. Tentacles 1–3 are the left side (dorsal to ventral), 4–6 the right.

Chains are posed with a curve-following solver: each bone aims at the point one bone length along a curve given in the body's own space, so the arms keep their shape whatever the body's pitch. The whip arms telescope for the Reel. `_reach.L` / `_reach.R` slide each whip bone along its parent, opening the collars over the core, and bake as bone translation (the runtime already samples translation tracks). The script points the shared module's `apply_pose` at its own version so the clipping check and baking see the slide. Springs run stiff at the roots and loose at the tips.

Clips bake as `AB_<name>`:

- movement: `idle`, `boost`, `move_forward`, `move_back`, `move_up`, `move_down`;
- attacks: `launch` (the Lash), `dunk` (the Embrace), `reel` (the Abyssal Reel), `parry` (Ink Shroud);
- reactions: `break` (Jet Burst), `helpless`, `dunked`, `recover`;
- review: `tentacle_cycle`.

Effect cues reuse Vanguard's cue types. The runtime's anchor names map onto the squid:

- `fx_lance_tip` / `fx_lance_butt`: the near (right) club's hook and the whip root;
- `fx_back`: the central jet;
- `fx_foot_l` / `fx_foot_r`: the flank jets;
- `fx_wing_*`: the near fin;
- `fx_chest`: the eye-cluster core;
- `fx_eye_*`: each cluster's big lens.

`fx_club_l`, `fx_whip_root_l` and `fx_mantle_tip` are extras.

`--check` samples every frame. It ignores the first 12 cm of each chain, which sit inside the body by design, and takes its baseline from the rest pose with the whips parted. It lists hero frames per clip in `abyssal_model_v1.clipping.json`, which must stay clean. `--stills` also imports the Vanguard and Hollow GLBs (read-only) for the size comparison and writes `abyssal_model_v1.sizes.json`.

```bash
blender --background --factory-startup --python art/source/blender/abyssal_model_v1.py
blender --background --factory-startup --python art/source/blender/abyssal_model_v1.py -- --poses bud,reel_shoot --no-save
blender --background --factory-startup --python art/source/blender/abyssal_model_v1.py -- --check --clips reel --no-save
blender --background --factory-startup --python art/source/blender/abyssal_model_v1.py -- --export-glb --no-save
python3 art/source/blender/abyssal_model_v1_review.py
```

The first command writes `art/source/blender/abyssal_model_v1.blend`, runs the clipping check and renders everything under `art/review/abyssal_model_v1/`. The review script composes:

- `concept.png`, `views.png`, `rest.png`, `details.png`, `silhouette.png`, `sizes.png`, `poses.png` and `clip_strips.png`;
- `clips/<clip>.gif` and `clips/<clip>_strip.png`.

`--export-glb` writes `apps/game-web/src/view/fighter3d/generated/abyssal-v1.glb` and `abyssal-v1.fx.json`, which the game runtime loads (`fighterRig.ts`), with its clip segments in `clipMapping.ts` and its six colourways in `palettes.ts`.

## Void Seer model v1 (rigged 3D, the purple cyclops)

`void_seer_model_v1.py` builds the purple cyclops, working name "Void Seer" (`art/reference/void_seer/README.md`, refined concept take 2 `concept-refined.png`; James: "keep to A but more slender, with a hint of C's insect-lizardness, assassin for sure"). Its name, house and pilot are James's call. It is a whip-thin, dark bottle-green knight with violet seams:

- a narrow helm leaning back like an insect's: a blunt cranium whose front carries **one great violet eye** in a dark visor, a reptilian snout and jaw under it, and a blade crest sweeping far back;
- a cuirass with violet seams, a chest core under its rim, chitin ribs with glowing seams round a wasp waist;
- rounded pauldrons with engraved crests, overlapping chitin scales on the forearms and shins;
- a violet energy **talon** out of an emitter on the outside of the right forearm (0.85 m, two barbs raking back);
- **digitigrade** legs (knee forward, hock back, the long metatarsal on the ball of the foot) with taloned toes;
- **two pairs of fin-vanes** on the shoulder blades: long, narrow, translucent violet blades with a dark leading spar, a glowing vein and trailing edge (not bat wings: no fingers or hem);
- a **thin segmented tail** of eight bones under chitin collars, ending in a sickle **barb**.

Parts carry no subdivision: about 14,300 triangles (the shared budget allows about 16,000). The rig has 51 bones, Vanguard's body names plus `toe.*`, three `claw_*` per hand, `talon.R`, `wing_root.L/R` with `fin_upper_1-3` and `fin_lower_1-3` per side, and `tail_1`–`tail_8`. Only the root is a control bone.

The body uses the Hollow's FK conventions. The vanes and tail are posed with the Abyssal's curve-following solver:

- `vanes` aims each vane's three bones along directions given as seen at the pose's own chest pitch, so a key reads the same however far the body leans. It can feather a vane about its span (the Fin Veil uses this).
- `tail` lays the tail along a curve in the root's or the hips' frame.

Springs run the vanes and tail looser toward the tips, the talon arm stiff (so the blade lands on its frame) and the lower vanes damped harder (they close round the arms).

Clips bake as `VS_<name>` at 24 fps. Frame ranges, with the gameplay segments for `clipMapping.ts`:

| Clip | Frames | Segments / cues |
|---|---|---|
| `idle` | 48, loop | crouched low and coiled, talon cocked forward-down |
| `glide` | 48, loop | fin glide: level, vanes trailing flat (workshop) |
| `boost` | 24, loop | |
| `move_forward`, `move_back`, `move_up`, `move_down` | 24 each, loop | |
| `launch` (Talon Lunge) | 32 | startup 3–8, active 8–12, recovery 12–32; impact 10 |
| `dunk` (Execution) | 48 | startup 2–18, active 18–22, recovery 22–48; impact 20 |
| `void_step` (special, Void Step) | 40 | startup 1–10 (crouch, eye flare), active 10–16 (the smear: hide or afterimage the model here and move it), recovery 16–40 (the reappearance behind the target, talon drawn; `unfurl` at 16) |
| `parry` (Fin Veil) | 26 | active 1–12, hold 12–26 |
| `break` (Tail Lash) | 22 | active 1–14 |
| `helpless` | 48, loop | |
| `dunked` | 17 | range 1–17 |
| `recover` | 18 | range 1–18 |
| `fin_cycle` | 72 | review only |
| `taichi` | 200 | review only: the forms for the opening (below) |

Measured as `fighterRig.ts` measures them (the fx_lance_butt-to-tip angle at the impact frame, in the model turned 62 degrees), the thrust angles are -1.9 degrees for the launch (level ahead) and -84.7 for the dunk (straight down). The metrics file records them, with the segments and the anchor map.

Effect cues reuse the existing cue types. The runtime's anchor names map onto the Seer:

| Anchor | On the Seer |
|---|---|
| `fx_lance_tip`, `fx_lance_butt` | talon tip; talon base at the wrist |
| `fx_wing_tip`, `fx_wing_mid`, `fx_wing_root` | the far (left) upper vane: tip, middle, root |
| `fx_wing_tip_r` | the near (right) upper vane's tip |
| `fx_eye_l`, `fx_eye_r` | both in the one great eye, 16 mm either side of its centre, so their glows merge |
| `fx_chest` | the chest core |
| `fx_back` | between the vane mounts |
| `fx_foot_l`, `fx_foot_r` | under the ball of each foot |

`fx_eye`, `fx_wing_tip_lower` / `_r`, `fx_tail_barb`, `fx_claw_l` and `fx_wrist_l` are extras.

`--check` samples every frame of every clip and every key pose. It ignores the first 12 cm of the vanes, tail, arms and legs at their roots, which sit in the body by design. It lists hero frames per clip in `art/review/void_seer_model_v1/void_seer_model_v1.clipping.json`; at v1 every clip and pose is clean.

```bash
blender --background --factory-startup --python art/source/blender/void_seer_model_v1.py -- --check
blender --background --factory-startup --python art/source/blender/void_seer_model_v1.py -- --check-only parry,taichi --no-save
blender --background --factory-startup --python art/source/blender/void_seer_model_v1.py -- --export-glb --no-save
GW_DESK_SYNC=apps/game-web/src/view/fighter3d/generated art/source/blender/cinematic/desk_render.sh vs_stills OUT art/source/blender/void_seer_model_v1.py --stills --lineup --poses --no-save
art/source/blender/cinematic/desk_render.sh vs_clips OUT art/source/blender/void_seer_model_v1.py --clips launch,dunk --no-save
python3 art/source/blender/void_seer_model_v1_review.py --renders OUT --out /tmp/gwrev/void_seer --work ~/gwrev-render/void_seer
blender --background --factory-startup --python art/source/blender/void_seer_model_v1.py -- --encode --frames-dir ~/gwrev-render/void_seer/showcase_frames --video-dir /tmp/gwrev/void_seer
```

What each command does:
- With no options the script writes `void_seer_model_v1.blend` and runs the check and every render. On homebox, run builds and checks only, and render on the desktop.
- `--out DIR` sends the renders elsewhere.
- `--stills` renders the turnaround, the idle views, details and the far game camera.
- `--lineup` imports the other three fighters' GLBs (read-only) and renders all four at the game camera, at match size (about 60 px a metre) and 4x, and from the front. It records sizes and every fighter's thrust angles in `void_seer_model_v1.sizes.json`.
- `--clips` renders every frame at showcase quality: the clip camera at 1080 square, plus a second view at 540.
- The review script composes the sheets, strips, GIFs and the showcase frames.
- `--encode` makes the 1080p review and 720p share MP4s.

`--export-glb` writes `apps/game-web/src/view/fighter3d/generated/void-seer-v1.glb` and `void-seer-v1.fx.json`, which the game loads (`fighterRig.ts`, `clipMapping.ts` `VOID_SEER_SEGMENTS`, `palettes.ts`). In the game the Void Step's `active` segment (10-16) plays through the void with the body hidden, and its reappearance is split: 16-26 over the arrival and 26-40 over the recovery.

### Posing from a pilot (the opening's mirrored t'ai chi)

The v1 bone names, clip names and the functions below are stable; the Rite and the Seer's t'ai chi segment use them. The script's docstring has a short "using it from another script" note.

For cinematics, load the script as a module; its `main()` only runs as a script, and importing it never reads argv. For example: `runpy.run_path(path, run_name="void_seer")`, or exec it whole under another name; strip no lines. Then use:

- `bake_all_clips()` bakes every clip as a `VS_<name>` action and returns them by name.
- `clip_pose(name, frame)` returns any clip's pose at a fractional frame, springs included.
- `apply_clip(name, frame)` puts that pose on the rig without an action.

- `build_model(style="toon")` builds the Seer into the current scene without clearing it, and returns the armature (`S.rig`). `build_scene` is the review version, which clears everything. Call `build_key_poses()` or `build_clips()` once afterward for the idle Euler reference.
- `pose_from_pilot(pilot_rig, mirror=False, fins=FIN_CALM, tail_points=TAIL_CALM)` returns a pose dict for the pilot's current frame. Apply it with `gw_rig_common.apply_pose`. It takes any `cinematic/pilots/gw_pilots.py` rig (same body bone names, A-pose rest):
  - `PILOT_BONE_MAP` copies hips, spine, chest, neck, head and the shoulders, upper arms, forearms, hands and thighs by orientation. That is the bone's length axis plus a roll axis paired at rest, so the different rest poses don't matter.
  - The digitigrade shin and foot (`PILOT_LEG_MAP`) follow the pilot's knee-to-ball line, with the hock folding back; the toe follows the pilot's toe.
  - Root motion scales by hip height.
  - `mirror=True` swaps left for right and reflects, as a reflection through the window moves.
- `bake_pilot_action(pilot_rig, start, end, name=..., mirror=True, breath=0.35, snap=0.8)` follows the pilot frame by frame, lays a slow breath on top and runs everything through the rig's springs, so the calm vanes, the tail and the free claw follow through. It keys an action on the Seer on the same frames.
- `set_eye_glow(level, frame=None)` scales the great eye's emission (1 normal, 3 a hard flare, 0 dark), keyed if a frame is given. Above 1 it adds a soft halo round the lens (`eye_flare`, on its own material, never in the game's GLB).
- `taichi_poses()`, `calm(body, sway)`, `FIN_CALM`, `TAIL_CALM` and `limb` / `arm_to` (place an arm through elbow, wrist and knuckle points) are the review clip's building blocks:
  - `taichi` runs ready, commence, cloud hands left and right, white crane spreads its wings, and the golden rooster on each leg, with the tail swaying against each weight shift.
  - It and every t'ai chi key pose pass the clipping check.

Limits:
- `gw_rig_common.S` is a single shared state, so build one rigged fighter per Blender process.
- The talon is rigid on the forearm, so a pilot's open palm reads as the claws' relaxed spread.

## Bell model v1 (rigged 3D, the zoner)

`bell_model_v1.py` builds the reliquary bell from the opening as a fighter, working name "the Bell" (`art/reference/bell/README.md`, concept Oracle A, the cinematic's `opening_bell_model.py` profiles). Its name, house and pilot are James's call.

- A blackened-iron bell with bronze bands, pewter straps and rivets, a crowned gallery with 8 spires, one almond eye socket with a void eyeball and two heavy iron lids, a crest front and back, an 8-bone spine that doubles as the clapper, 4 short cables, 3 censers on two-link chains and 4 orbiting gold shards.
- Pale white-gold accent (`#ffd98a`, core `#fff1c8`), kept apart from Vanguard's amber.
- 13,772 triangles, 39 bones: `root`, `body` (pivots at the crown), `eye`, `lid.U`, `lid.D`, `halo` (spins the orbit) with `shard_1`–`4`, `spine_1`–`8`, `cable_k_1`–`3`, `chain_X_1`–`2` and `censer.L/C/R`.
- Built at the cinematic's proportions, then shrunk by `BELL_SCALE` 0.75 about the eye (the 1.0 m aim pivot; James, 2026-12-10) so it fits its 2.6 collision circle. The pose solver works in the unscaled design units; `apply_pose` scales translations.
- Clips bake as `BL_<name>` at 24 fps: idle, rest, intro, glide (48), boost (24), move_* (48, so the halo's turn stays in phase), launch (Toll, 44), dunk (Knell, 56), shard (the special, 20), parry (Lidfall, 26), break (Peal, 14), helpless (48), dunked (17), recover (18) and chain_cycle (review only). The segments are in the metrics' `segments`. Lids: `rest` keeps them shut; `intro` opens them on "Engage".
- New cue types: `toll` (the ring), `shard` (the shard leaves), `peal` and `wake`.
- The halo spins 360° per 48-frame hover loop and holds a fixed angle in attacks, so the runtime drives its turn from time.
- Every clip frame and key pose passes the clipping check.

```
hb_blender -b --factory-startup --python art/source/blender/bell_model_v1.py -- --check            # build, check, save the .blend
hb_blender -b --factory-startup --python art/source/blender/bell_model_v1.py -- --export-glb --no-save
desk_render.sh <job> <out> art/source/blender/bell_model_v1.py --stills --poses --no-save   # also --lineup, --clips a,b
python3 art/source/blender/bell_model_v1_review.py --renders <out> ... --out <review> --work <work>
```
