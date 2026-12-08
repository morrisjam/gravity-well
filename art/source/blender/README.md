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

## Vanguard model v2 (rigged 3D)

`vanguard_model_v2.py` builds the approved v2 Vanguard (see "Design amendments v2" in `art/reference/vanguard/README.md`). A continuous, smoothly weighted bodysuit carries rigid armour plates on a 30-bone armature. The right arm can switch to IK, so lance thrusts travel in a straight line along the lance's own axis. Key poses are interpolated with monotone splines. Every bone except the hips, root and lance target then chases its pose through a damped spring, which gives follow-through and settle. The script bakes `idle`, `glide`, `boost`, `launch`, `parry`, `dunk` and `wing_cycle` actions into the `.blend`. Effect anchors (`fx_lance_tip`, `fx_wing_tip`, `fx_wing_mid`, `fx_back`, `fx_foot_*`, `fx_eye_*` and so on) are empties parented to bones, so real-time effects follow the animation. It does not touch the sprite contract.

The default review look is cel shaded (`--style toon`): flat key-light bands with cool shadows, one hard highlight band on metal, a rim, and inverted-hull ink outlines. `--style plain` renders the untextured look.

```bash
blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py
blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py -- --poses glide,launch_extend --no-save
blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py -- --check --clips dunk --no-save
blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py -- --export-glb --no-save
python3 art/source/blender/vanguard_model_v2_review.py
```

The first command writes `art/source/blender/vanguard_model_v2.blend`, runs the clipping check and renders stills, key poses and clip frames under `art/review/vanguard_model_v2/`. `--check` reports frames where the wing, lance, limbs and torso interpenetrate beyond the rest pose and writes `vanguard_model_v2.clipping.json`. The review script, run with the system Python and Pillow, composes the turnaround, face, lance, wing-state, pose and game-camera lineup sheets plus one GIF per clip.

`--export-glb` writes `apps/game-web/src/assetWorkshop/generated/vanguard-v2.glb`: a skinned glTF with every action baked, including the IK, plus the effect anchors. It always exports the plain materials. Alongside it, `vanguard-v2.fx.json` lists each clip's effect cues in clip frames (`FX_EVENTS` in the script): thrust, impact, lift, shield, flare, wall, boost and trail. The real-time test page `apps/game-web/character-3d-workshop.html` loads that file onto the game's own stage and camera and rebuilds the cel look in three.js: tinted toon bands, a rim, and outlines a fixed pixel width. The key light follows the stage's key direction and the rim takes the stage's accent colour. `src/assetWorkshop/character3dFx.ts` drives the effects from the anchors and cues: a hex energy shield and wall, thrust streaks, impact sparks and shockwaves, boost thrusters and speed trails, wing trails, and eye and blade glows. A warm light comes off the energy blade, and impacts flash the rim and shake the camera. The page is a workshop entry, built only in `asset-workshop` mode, so neither it nor the GLB ships in game builds.
