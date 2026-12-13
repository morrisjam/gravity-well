# Pilots: the human characters for the opening cinematic

Status (2026-12-10): all four real pilots are in and `load_pilot()` returns them. Round 3 made Bell and the Seer read as two different women (see "Round 3"). See "Real pilots" for what they are and what still falls short.

## Using a pilot in a shot

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "pilots"))   # from art/source/blender/cinematic/
import gw_pilots as P

rig = P.load_pilot("vanguard")      # "vanguard", "abyssal", "bell" or "seer"
rig.location = (0.0, 2.0, 0.0)      # place/rotate the RIG OBJECT; the floor is the rig's own z
P.kneel_pose(rig, frame=40)
P.set_expr(rig, "contemplative", 0.8, frame=40)
```

`load_pilot(id)` appends `pilots/pilot_<id>.blend` when it exists, else it builds the proxy mannequin (`build_proxy_pilot(id)`), which has the same bones, axes and `expr_*` keys. Write your shot against the API and the real pilot drops in with no code change. `rig["gw_pilot_proxy"]` tells you which one you got.

## The contract

- A collection `PILOT_<id>` holds an armature object `PILOT_<id>_rig`, with the meshes parented to it.
- Real metres, feet at the origin, facing −Y. The character's left is +X.
- Heights: Vanguard's pilot is about 1.80 m and lean. The Abyssal's pilot is about 1.75 m and massively obese. **Bell** is a slight young woman, about 1.68 m. The **Seer** is a slender, athletic young woman, about 1.70 m.
- Bones: `root, hips, spine, chest, neck, head, jaw, eye.L/R, shoulder.L/R, upper_arm.L/R, forearm.L/R, hand.L/R, thumb|index|middle|ring|pinky.01-03.L/R, thigh.L/R, shin.L/R, foot.L/R, toe.L/R` (55 bones).
- The rest pose is an A-pose: arms about 40° below horizontal, palms down and in. The real pilots' fingers rest slightly relaxed (curled a few degrees), as the base mesh was sculpted.
- Face shape keys are `expr_blink, expr_brow_down, expr_brow_up, expr_jaw_open, expr_smile_cruel` (the character's left corner), `expr_contempt` (a one-sided sneer, the right side) and `expr_contemplative` (lowered lids and eyes). `list_exprs(rig)` lists what a pilot actually has.
- Bell also has `expr_eyes_closed` (relaxed, fully closed; animate 1 → 0 for her eyes opening) and `expr_serene` (soft brows, eased mouth, lids a little low).
- The Seer also has:
  - `expr_calm`;
  - `expr_focus` (knit brows, narrowed eyes);
  - `expr_eyes_closed`;
  - `expr_flinch` (eyes squeezed shut, brows down, the mouth corners pulled back).

## Bone axes

Rotations are Euler XYZ in degrees, in each bone's rest frame. They are the same on the proxy and the real pilots.

| Axis | Meaning |
|---|---|
| **+X** | The joint's natural flexion on every bone, both sides. Spine, neck and head bend forward or nod down; jaw opens; eye looks down; shoulder and upper arm swing forward; forearm bends the elbow; hand bends toward the palm; fingers and thumb curl; thigh raises the knee forward; shin bends the knee; foot and toe lift the toes (negative points them). |
| **+Y** | Twist along the bone. On the spine, neck and head, +Y turns the face to the character's **left**. |
| **+Z** | The remaining sideways bend. On the spine, neck and head, +Z leans toward the character's **right**. |

- On limbs, Y and Z are mirrored between .L and .R, as usual in Blender: to mirror a pose, negate Y and Z.
- For example, on `upper_arm.L` +Z raises the arm sideways; on `upper_arm.R`, −Z does.

## Helpers

Every helper takes `rig` (the armature object). `frame=` inserts keyframes on whatever the helper touched.

| Function | What it does |
|---|---|
| `set_bone_rot(rig, bone, x, y, z, frame=None, add=False)` | Degrees. `add=True` adds to the current rotation. |
| `get_bone_rot(rig, bone)` | Returns `(x, y, z)` in degrees. |
| `move_bone_world(rig, bone, (dx, dy, dz), frame=None)` | Translates a bone by a world-space offset, e.g. lower the hips. |
| `hand_pose(rig, side, curl=0, spread=0, thumb=None, profile=(1, 1, 1), stagger=0, frame=None)` | `curl` 0–1 (1 is a fist; slightly negative bends the fingers back). `spread` is the fan-out in degrees. `profile` weights joints .01/.02/.03, e.g. `(0.35, 0.9, 1.25)` is a tentacle hook. `stagger` rolls the curl from the index finger to the pinky. |
| `spread_hand(rig, side, amount=1)` | The Abyssal's gesture, part 1: a wide starfish spread, fingers slightly bent back. |
| `curl_hand(rig, side, amount=1)` | Part 2: still spread, but hooking in from the tips like tentacles. Animate `amount` between the two. |
| `kneel_pose(rig, down_knee="R", lean=12, head_bow=20, hand="knee", frame=None)` | One knee on the ground and the other foot planted, solved for the rig's proportions. `hand="knee"` rests the up-side hand on its knee. `hand="ground"` plants the down-side hand on the ground ahead, for the hand on the tree root; then move the target with `reach()`. |
| `reach(rig, side, target_xyz, frame=None, pole=None)` | Two-bone IK on the arm to a world point, through an Empty `PILOT_<id>_reach.<side>` that it creates. Key the Empty to animate. |
| `release_reach(rig, side, frame=None)` | Blends the IK off by setting its influence to 0. |
| `look_over_left_shoulder(rig, amount=1, up=10, frame=None)` | A turn of about 105° spread over the spine, chest, neck, head and eyes. `up` tilts the gaze to the sky. |
| `float_supine(rig, water_z=0, depth=0.0, arm_spread=25, frame=None)` | Floats the pilot on her back on the water: head toward +Y, feet toward −Y, face up, the spine `depth` below `water_z` (default 0.0 since round 2: face, throat, shoulders and upper chest break the surface; Bell's float hair and gown were simulated at this depth). Arms open with palms up, knees soft, toes pointed, head tipped back. It is built on the `root` bone, so keep the rig object upright and turn or move it in Z. Bob with `move_bone_world(rig, "root", (0, 0, dz), frame=f)`. |
| `set_hair_mode(rig, "normal" or "float", frame=None)` | For pilots with two grooms (Bell): "float" shows the hair fanned out on the water, "normal" the hanging hair. It can be keyed. |
| `set_drape(rig, value, frame=None)` | Bell's gown: 0 hangs (standing); 1 is the gown floating on the water (a baked cloth simulation in the `float_supine` pose), for `float_supine`. It can be keyed. |
| `set_blindfold(rig, on=None, glow=None, frame=None)` | The Seer's blindfold (**on by default** since round 2): `on` shows or hides the two wraps, knot and tails. `glow` is `set_eye_glow`. Both can be keyed. |
| `set_eye_glow(rig, value, frame=None)` | The Seer's violet eye-glow, 0–1 (default 0.6): two eyes glowing through the blindfold's weave, and her irises when it is off. Keyable. |
| `look_eyes(rig, yaw=0, pitch=0, frame=None)` | +yaw looks to the character's left; +pitch looks up. |
| `set_expr(rig, name, value, frame=None)` | Takes `"blink"` or `"expr_blink"`. Sets the key on every mesh under the rig: body, brows and lashes. |
| `list_exprs(rig)`, `reset_pose(rig)`, `key_pose(rig, frame, bones=None)` | List the expressions, clear the pose, key bones. |
| `bone_world(rig, bone, tail=False)`, `plant_feet(rig)` | World position of a posed bone; drop or raise the hips so the soles touch the floor. |

To get the kneel with a hand on a tree root:

```python
P.kneel_pose(rig, down_knee="R", hand="ground", frame=f)
P.reach(rig, "R", root_contact_point_world, frame=f)    # then pose the wrist and fingers to sit on the root
P.set_bone_rot(rig, "hand.R", -40, 0, 0, frame=f)
P.hand_pose(rig, "R", curl=0.25, spread=6, frame=f)
```

## Testing

From the repository root:

```bash
/home/james/gwrev-render/bin/hb_blender -b --factory-startup \
  --python art/source/blender/cinematic/pilots/gw_pilots.py -- --test --out /home/james/gwrev-render/pilots/api_test
```

This checks the contract (bones, rig name, `expr_*` keys) and renders workbench pose checks: rest, two kneels, the look back, and the hand gestures.

## Real pilots

`build_pilots.py` rebuilds each pilot from scratch, deterministically, in about 100 s:

```bash
B=/home/james/gwrev-render/bin/hb_blender     # homebox rule: never call the blender binary directly
$B -b --factory-startup --python art/source/blender/cinematic/pilots/build_pilots.py -- --pilot all --publish
```

Without `--publish` it writes development copies to `/home/james/gwrev-render/pilots/dev/` and leaves the shot agents' files alone. `--no-save` builds without saving.

### Source and licence

- The base is Blender Studio's **Human Base Meshes** bundle, v1.4.1, realistic male body at multires level 2 (169k vertices), CC0.
  - It lives at `gw-cine-assets/human_base_meshes/` and is listed in `gw-cine-assets/LICENSES.md`.
  - The bundle's README says every asset is CC0. It also carries a stray "License" text block about the Rain rig (CC-BY); that applies to the Rain rig, not to these meshes, which the bundle and blender.org list as CC0.
- Everything else is made by script: the shaping, rig, weights, suits, eyes, hair and materials.

### How they are built

1. **Joints from the base mesh's face sets.** The bundle has one face set per phalanx, limb and region, so every joint (down to each finger joint) is placed from the boundary loop between two sets.
2. **Likeness by displacement fields.** Gaussian sculpt blobs in base-mesh space set the brow ridge, jaw, cheeks, chin and nose. The Abyssal also gets a width warp below the neck, a bigger head, widened jowls, heavy baked-in lids, and capsule inflation of the torso, limbs and neck, plus belly, chest, back, hip and buttock masses.
3. **Rig.** 55 bones per the contract. The arms are re-posed into the contract's 40° A-pose by skinning, and the result is applied as the rest pose.
4. **Weights.** Each vertex starts on the nearest bone its face set allows (e.g. a phalanx set only binds to that phalanx), then diffuses along the surface. Diffusion is slow on the hands, so the fingers stay crisp. The head is split from the neck along the jaw line, and the jaw takes the lower lip, chin and jaw through a hard-split mask, so the lips part cleanly.
5. **Suits are part of the body mesh.** The suit regions are displaced outward along the normals:
   - organic plates come from signed-distance fields, with a bevel and a groove around each one;
   - cuffs sit at the wrists;
   - the Abyssal's suit has horizontal ribs.
   The suit and skin meet on face-set loops, so the seams are clean. Rigid gear is bound to the `chest` bone:
   - Vanguard: a stand-up collar and ribbed cockpit hoses;
   - Abyssal: the chest port with a dim green core, two coiled collar cables, a teal throat band, and six segmented cables.
   Boots are smoothed hulls of the feet, skinned from the legs.
6. **Eyes** are separate meshes on the `eye.L/R` bones:
   - an eyeball with a recessed iris and a procedural iris, pupil, limbal ring and veins;
   - a glass cornea shell with a bulge.
7. **Hair.**
   - Vanguard's scalp hair is 70k Cycles curves, clumped and combed (a side part, swept to the right, with a fringe), bound rigidly to the `head` bone.
   - Brows and lashes on both pilots are thin ribbons joined into the skin mesh, so they follow the armature and the `expr_*` keys.
   - The hair material has two outputs: melanin-based Principled Hair for Cycles, and direct colour for EEVEE, which renders melanin as orange.
8. **Skin.** Principled with random-walk (skin) subsurface, procedural mottling, redness masks (cheeks, nose, ears, knuckles), lips, Vanguard's stubble shadow, pores by bump, and Vanguard's scar on his left cheekbone, which is a 0.5 mm groove plus colour, roughness and bump.
9. **Expressions.** Shape keys built from the same fields:
   - the lids rotate about the eye centre and are kept clear of the cornea;
   - the jaw rotates about the TMJ;
   - the brows, sneer and smile are blob fields.
   They are `expr_blink, brow_down, brow_up, jaw_open, smile_cruel` (the character's left corner), `contempt` (right corner), and `contemplative` (heavy lids; add `look_eyes(rig, pitch=-15)` for the lowered gaze).

### Bell (reworked 2026-12-09 evening, per James)

- **Base.** Blender Studio's realistic *female* body. It has exactly the male mesh's topology and face sets, so every region mask is evaluated in the male base's coordinates and the landmarks are transferred onto her. She is 1.68 m.
- **Face.** Clearly feminine:
  - a softer, narrower jaw and chin, fuller lips, a smaller nose;
  - fine, arched, light-blonde brows and long lashes;
  - grey-blue eyes.
- **No suit; bare skin under a white gown** (`PILOT_bell_gown` and two straps):
  - a skinned shell fitted to her body hull, A-line below the hips with soft folds, and flat shoulder straps;
  - shape key `drape_float` (driven by `set_drape`) spreads the skirt flat in the plane of the water;
  - a **Cloth** modifier is present but disabled (the bodice is pinned through the `pin` group); enable it for a simulated drape, in which case the water needs to be a collider.
- **Hair.** (Superseded by round 2, below.) Waist-length honey blonde, centre parted, in two grooms on the `head` bone:
  - `PILOT_bell_hair` hangs down her back, clear of her face, colliding with the body and gown;
  - `PILOT_bell_hair_float` is about 22 smooth, wet, clumped ribbons of darker honey-blonde radiating on the water, Ophelia-like. It is hidden until `set_hair_mode(rig, "float")`.
  - Both float layers (hair and skirt) were measured to sit at the waterline in `float_supine(water_z, depth=0.03)`.
  - `float_supine` now keeps the head almost level (neck −2°, head −1°) so the face points up.

### The Seer (new, 2026-12-09)

- **Build.** The female base, 1.70 m, with a slender, athletic, focused face.
- **Suit.** A fitted dark pilot suit with low organic plates, whose outlines carry **violet emissive seams**.
- **Gear.** A slim collar and boots.
- **Hair.** (Superseded by round 2, below: loose and shoulder length.) Dark, combed flat back over the crown to a violet tie at the nape, then a long three-strand braid down her back. The braid is skinned head → neck → chest, so it follows her turns without swinging through her back.
- **Blindfold.** (Superseded by round 2, below.) `PILOT_seer_blindfold` plus its knot and two tails, all on the head bone. It was a cloth band that bridged the eye sockets, and its material burned a single almond eye through at the front. Use `set_blindfold(rig, on=True, glow=0..1)`; the control is a Value node named **Glow** in `PILOT_seer_blindfold_mat`.
- **T'ai chi deformation.**
  - The clavicles follow 30% of the upper-arm rotation, through drivers on `shoulder.L/R` rotation X and Z. Set `rig["clavicle_follow"]` (default 0.3) to change it, or 0 to turn it off.
  - Because the drivers own those channels, don't key `shoulder.*` X/Z rotations on the Seer yourself.
  - An arm raise of +120° on `upper_arm` goes past vertical; about 90° reads as overhead.
  - A wide sinking stance, spine twist, single whip and crossed arms all checked clean.

### Round 2 (2026-12-10): Bell and the Seer to the approved portraits

References: `art/reference/portraits/generated/bell-pilot/focused.jpg` (take 4) and `seer-pilot/focused.jpg` (A take 2). The closeup review sheets show them side by side.

- **Simulation, not hand placement.** `pilot_sim.py` holds small position-based simulators that run at build time; the results are baked into the .blend (static curves on the head bone, and a shape key), so nothing simulates at render time and builds stay deterministic.
  - Hair guides: follow-the-leader inextensible strands with gravity or water, root shape memory, smoothing, and collisions against the body and garments; render strands are interpolated from the guides (never across a parting) with clumping.
  - Cloth: Jacobi PBD (stretch, shear, bend, stiff in compression so it buckles into folds), pinned bodice, gravity above the water, buoyancy below it, body collisions. The posed result is inverted through the gown's linear skinning into rest space.
- **Bell.**
  - Face: a narrower jaw and pointed chin, slimmer lower cheeks, a fine straight nose with narrow alae and a smaller tip, fuller lips (lifted, not pushed out) and a shorter philtrum, flatter light-brown-blonde brows set lower, and calm, slightly lidded eyes in the neutral (`contemplative` 0.55 and `brow_down` 0.3 baked; earlier tries at enlarging the eyes read as staring and were dropped).
  - Hair (`PILOT_bell_hair`): pale blonde (melanin 0.12), waist length, centre parted. 460 guides combed from the parting and settled under gravity over the body and gown, kept beside the face in front of the ears, so it frames her face and the ends lie down the gown's back (the outward flip is gone). 52k strands plus 3.5k fine hairline hairs; the scalp tint sits further inside the hairline, so there is no bald-looking scalp edge.
  - Float groom (`PILOT_bell_hair_float`): in the `float_supine` pose the guides are grown along a curl-noise water current on the surface, then settled by the strand sim with buoyancy (wet hair just at, and breaking, the surface) and collisions with her body and the floating gown; render strands clump tightly at the tips into wet locks. Baked back into head space.
  - Gown: `drape_float` is now the simulated floating gown: the skirt rises and spreads on the surface around her legs with folds and soft air pockets, the under layer just beneath. The gown and straps follow only the trunk bones now (no arm weights), so the bodice edge doesn't lift with her arms. Gown armature is plain LBS (needed to bake the drape).
  - The review water is now translucent, with dark water below, so submerged parts read through it.
- **The Seer.**
  - Blindfold: soft dark woven cloth wrapped twice round the head over her hair (`PILOT_seer_blindfold`, `PILOT_seer_blindfold_wrap2`), with folds and a bowed belly, gathering into a knot at the back toward her left (`PILOT_seer_blindfold_knot`) with two long twisting tails trailing out (`PILOT_seer_blindfold_tail.L`, `.R`). The knot and tails are separate objects, so a scene can hide them by name and draw its own. Two violet eyes glow through the weave from behind (strongest in the gaps between threads, with a soft halo), from the "Glow" value. **On by default**, glow 0.6.
  - Hair: loose, dark, shoulder length and a little untidy, from a near-centre part, with a short fringe over the forehead lying on the blindfold's top edge and a few strays across it, side locks framing the face. The band ties over the hair at the sides and back. The braid is gone.
  - Suit: reads black (darker fabric and plates, almost no sheen, dark plate edges); the violet seams are unchanged.
  - Face: narrower oval, higher cheekbones with hollows below, a tapering jaw and small firm chin, fuller lips, a narrower nose.
  - Eyes: her irises carry the same violet glow when the blindfold is off.

### Round 2b (2026-12-10): one cast, the Vanguard and the Abyssal to the Seer's standard

- **Vanguard (Vigil).** Object names, rig and API unchanged.
  - Hair (`PILOT_vanguard_hair`): fine strands (90k, radius 0.06 mm) instead of chunky clumps, from the same guide simulation as Bell and the Seer: short and close at the back and sides, longer and tousled on top, swept to his right and falling over the forehead in loose locks that stop at the brows. The nape hairline is lower (no bare band under the hair).
  - Face: the head is 7% narrower above the jaw and the lower face slightly longer; chiselled cheekbones over hollow cheeks, a defined jaw edge, a firmer forward chin, leaner temples.
  - Skin: a less orange, more natural tone and stronger pore detail; finer, thinner brow hairs.
- **Abyssal.** Unchanged shape; the skin is no longer pale and smooth: a warmer, more sallow tone with stronger mottling and redness, much stronger pore bump, a faint shaved-scalp shadow and stubble shadow on the jowls. Finer, sparser grey-brown brows.
- **Line-up:** `review_sheets.py --lineup` writes `pilots_lineup.jpg`, all four close-ups side by side from the same review lights and head-relative camera.

### Round 3 (2026-12-10): Bell and the Seer as two different women

James: "the girls are too similar". He is not after realism and the level of finish stays; the two now differ in silhouette and face shape, each pushed toward her approved portrait, and the faces differ with the hair hidden. Every object, bone, shape-key and expression name, the rig and the `load_pilot()` API are unchanged (checked against the round-2 files: same objects, parents, modifiers, keys, bones, drivers, materials and node names). Vanguard and the Abyssal are untouched.

- **A base-mesh bug, fixed for both women.** The female and male level-2 meshes number about 13% of their vertices differently, although their level-0 cages are identical. The build assumed the same numbering, so every male-space field, mask and expression key landed a few millimetres off on those vertices: the rows of pits and ridges along the jaw and neck in rounds 1 and 2. `female_order()` subdivides both cages from the same positions, matches the points exactly, and puts the female shape onto the male mesh in male order. Body vertex order therefore changed (nothing in the scenes uses indices).
- **Face shapes.** `BELL_FACE` and `SEER_FACE` (pilot_parts.py) were rewritten in opposite directions, and `female_face_warp()` (build_pilots.py) adds a whole-face proportion change on top:
  - **Bell, a soft rounded oval:** full apple cheeks and filled-out mid and lower cheeks, a rounded jaw line, a small soft chin, full lips (taller, set back so the mouth doesn't pout in profile), a smaller nose with narrow alae, a gentle brow and rounded forehead; the cheeks are a touch wider. Eyes: the lid opening is 10% longer (an almond, `eye_aperture(1.10, 1.0)`), pale gold irises, and a lighter lid bake than round 2 (`contemplative` 0.38, was 0.55; `brow_down` 0, was 0.3), so they read larger and open without staring.
  - **The Seer, lean and angular:** defined high cheekbones over hollow cheeks, a narrow jaw angle and tapering jaw line, a V-taper of the lower face to a narrow, pointed chin, thinner firmer lips with set corners, a narrow straight nose, lean temples, level brows. Bake: `brow_down` 0.3, `focus` 0.2.
- **Skin.** `mat_skin` gained `red_amt`, `lip_col`, `lip_amt` and `sss` (defaults keep the old look for the men). Bell: warm pale with colour in the cheeks and lips, less subsurface (0.6), so not waxy. The Seer: a cooler olive tone with less redness and quieter lips.
- **Bell's hair** (`PILOT_bell_hair`): still long, pale gold (a little less saturated), centre parted, from the same guide simulation; the settled guides are resampled and given soft S-waves that start below the crown and grow toward the ends, and 14 face-framing locks (about 300 strands) fall in front of the ears beside her cheeks. The float groom and `drape_float` are unchanged (the wet material is a touch paler).
- **The Seer's hair** (`PILOT_seer_hair`): rebuilt. Short, choppy and tousled, jaw to collarbone length, from a side part on her right: a diagonal swept lock and loose wisps fall across the blindfold, layered uneven lengths at the sides and back, volume at the crown only, random tousle waves and kicked tips. No blunt fringe and no straight curtain. Black hair: `mat_hair` gained `random_color` (default 0.1, the old value) and the Seer's is 0, because at melanin 1.0 the per-strand variation turned a share of her strands auburn.
- **The Seer's blindfold:** a narrower wrapped cloth band (about 36 mm at the front, was a deep visor) that hugs the head: the band profile is ray-cast row by row (`seer_band_profile`, `band_R`), bridged across the eye sockets and the nose like taut cloth (`_bridge_rows`), and rises over the temples to clear the ears. Two wraps, ruffled edges, folds. The knot and tails are still separate objects with the same names (`_knot`, `_tail.L`, `_tail.R`), so the Sight can still hide them and draw its own. Measured against round 2 (in units of s from the head centre): the knot sits about 0.018 higher (now (0.056, 0.082, 0.001)), the tails' roots likewise, and the band at the back is 42 mm tall (was 54 mm), |x| up to 0.073; the Sight's `TIE_*` constants may want a retune. The two violet eyes glow through it as before (`set_blindfold`, `set_eye_glow`, the "Glow" node).
- **Atomic save.** `build_pilots.py --publish` writes `.pilot_<id>.saving.blend` in the pilots folder, copies the old file to `pilot_<id>.blend1`, then renames the new file over `pilot_<id>.blend`, so a scene loading the pilot never sees a half-written file.
- **Review.** `review_pilots.py --mode closeup` (and `all_stills`) now also renders, for Bell and the Seer, the bare head (hair and blindfold hidden; front, three-quarter and profile) and the back of the head; `--mode girls` renders only those close-ups. `review_sheets.py --girls` writes `girls_compare.jpg`: the two women in rows, each with her portrait, front, three-quarter and bare-head views under the same lights.

### Skinning change (all pilots, 2026-12-09 evening)

- **Body skinning now runs two armature passes mixed per vertex:** plain linear skinning within about 12–25 cm of the shoulder joints, and volume-preserving dual quaternions everywhere else (the `dq_mask` group, plus a second modifier `ArmatureDQ` with Multi Modifier on).
- Arms raised to horizontal and overhead no longer balloon at the shoulders, and knees and elbows keep their volume.
- Poses are unchanged; only the deformation got better.

### Using them in shots

- The pilots are about 29–44 MB each compressed (Bell 76 MB since round 3, with the waves and face-framing locks), and `desk_render.sh` ships them with every job.
- Use Cycles for close-ups. EEVEE works for layout; hair, SSS and the cornea are approximations there.
- The **jaw**: pose the `jaw` bone *or* use `expr_jaw_open`, not both at full strength.
- **Hair** is rigid on the head, so it does not react to brow raises.

### Likeness pass (2026-12-09 evening)

- **Each pilot's neutral face now carries part of their signature expression.** The keys are relative to that neutral, and a baked key's slider goes down to −1, so a negative value relaxes the bake:

  | Pilot | Baked into the neutral |
  |---|---|
  | Abyssal | `brow_down` 1.0 (a permanent scowl) |
  | Vanguard | `brow_down` 0.85, `contemplative` 0.25 |
  | Bell | `contemplative` 0.38, `brow_down` 0 (round 3; the `brow_down` slider still goes to −1) |
  | Seer | `brow_down` 0.3, `focus` 0.2 |

  For example, `set_expr(rig, "brow_down", -1)` gives the Abyssal an unfurrowed brow.
- **Abyssal.**
  - An overhanging brow ridge with lid hoods, so the eyes are small slits.
  - A frown: corners pulled down, the chin pushed up into a pressed lower lip.
  - Deep nasolabial folds and marionette lines, frown lines between the brows, three forehead creases, chin and neck rolls.
  - A rounder, broader skull and a pear-shaped face wider at the jowls than at the temples. Ears are 20% smaller. Irises are dark.
  - A fat yoke over the trapezius and the nape, so the head sinks into the shoulders with no visible neck. The chins rest on the lowered collar coils.
  - The shoulder cables now start at the collar.
- **Vanguard.** A heavier brow ridge, a squarer and wider jaw, a higher, straight nose bridge, hollower cheeks, slightly downturned corners, light frown lines and nasolabial lines. Hair: fuller back and sides, and the fringe falls in separate locks rather than one straight line.
- **Bell.** Her fringe now actually grows; a lookup bug had stopped it. The fringe stops at the brows, and the hanging hair drapes rather than flaring.
- **Skin, all pilots.** Less waxy: subsurface weight 0.75 and scale 1.6 mm, lower specular, higher roughness, stronger pore bump. The Abyssal's tone is sallow. Vanguard's stubble shadow is now darker than his skin (it was lighter).
- `smile_cruel` and `contempt` have 1.8× gain, and their sliders go to 1.5.

### What still falls short (honest list)

- **Likeness is closer but not portrait-accurate.**
  - The Abyssal now reads as the reference: a cruel, heavy, scowling bald man sunk into his collar.
  - Vanguard is sterner, but still broader and younger-looking than the lean, chiselled ink portrait.
  - Bell and the Seer now read as two different women (round 3), but neither is portrait-accurate: Bell's mouth still looks a little full and pursed from the front, and her face is broader and plainer than the ink drawing's fine features; the Seer's face is lean but reads a touch boyish, and her hair is a choppy bob rather than the portrait's looser, centre-parted strands.
  - Displacement fields only go so far; a sculpt pass by hand would be the next big step.
- **`expr_jaw_open` and the `jaw` bone don't part the lips cleanly.** Both lips are in one face set and the slit looks zipped (shared vertices), so the mouth stretches. It needs an edge split and teeth. Avoid open-mouth shots.
- **Hair.**
  - All grooms are rigid on the head bone: they don't react to the brows, and long hair (Bell) can pass through the shoulders on big head turns.
  - Vanguard's hair is still more spiky than tousled.
  - Bell's float groom and gown drape were simulated for one pose (`float_supine` defaults, water at the rig's z=0 plane relative to the pose). Other depths or arm spreads shift them against the water; keep the defaults for floating shots.
  - Hair is static after the bake: no motion in the water or wind.
- **Boots** are smoothed convex hulls and look like wedges.
- **Collars and cables are rigid on the chest.** The Abyssal's chins can clip the coils on extreme head turns.
- **Untested:** shoulders raised far above horizontal, and deep hip flexion on the Abyssal. Tested: the kneel, the hand gestures, the look back and the float.

### Review

`review_pilots.py --mode checks|closeup|girls|expr|turnaround|turntable|all_stills` renders the review set. Use Cycles on the desktop through `desk_render.sh`; `--eevee --res 50` gives quick local looks. `review_sheets.py` makes the sheets and turntable encodes in `/tmp/gwrev/opening/pilots/` (`--lineup` for all four close-ups, `--girls` for the Bell/Seer comparison).
