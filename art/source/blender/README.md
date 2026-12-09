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

`--export-glb` writes `apps/game-web/src/view/fighter3d/generated/abyssal-v1.glb` and `abyssal-v1.fx.json`. The workshop page lists the Abyssal with a workshop-local loader and colourway (`src/assetWorkshop/character3dMain.ts`). It isn't in the game runtime yet.
