# Pilots: the human characters for the opening cinematic

Status (2026-12-09): the API, the proxies and the first real pilots (`pilot_vanguard.blend`, `pilot_abyssal.blend`) are in. `load_pilot()` now returns the real pilots. See "Real pilots" for what they are and what still falls short.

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
| `float_supine(rig, water_z=0, depth=0.03, arm_spread=25, frame=None)` | Floats the pilot on her back on the water: head toward +Y, feet toward −Y, face up, the spine `depth` below `water_z`. Arms open with palms up, knees soft, toes pointed, head tipped back. It is built on the `root` bone, so keep the rig object upright and turn or move it in Z. Bob with `move_bone_world(rig, "root", (0, 0, dz), frame=f)`. |
| `set_hair_mode(rig, "normal" or "float", frame=None)` | For pilots with two grooms (Bell): "float" shows the hair fanned out on the water, "normal" the hanging hair. It can be keyed. |
| `set_drape(rig, value, frame=None)` | Bell's gown: 0 hangs (standing); 1 spreads the skirt flat on the water, for `float_supine`. It can be keyed. |
| `set_blindfold(rig, on=None, glow=None, frame=None)` | The Seer's blindfold: `on` shows or hides the band, knot and tails (hidden by default). `glow` 0–1 burns a single violet eye through the cloth. Both can be keyed. |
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
- **Hair.** Waist-length honey blonde, centre parted, in two grooms on the `head` bone:
  - `PILOT_bell_hair` hangs down her back, clear of her face, colliding with the body and gown;
  - `PILOT_bell_hair_float` is about 22 smooth, wet, clumped ribbons of darker honey-blonde radiating on the water, Ophelia-like. It is hidden until `set_hair_mode(rig, "float")`.
  - Both float layers (hair and skirt) were measured to sit at the waterline in `float_supine(water_z, depth=0.03)`.
  - `float_supine` now keeps the head almost level (neck −2°, head −1°) so the face points up.

### The Seer (new, 2026-12-09)

- **Build.** The female base, 1.70 m, with a slender, athletic, focused face.
- **Suit.** A fitted dark pilot suit with low organic plates, whose outlines carry **violet emissive seams**.
- **Gear.** A slim collar and boots.
- **Hair.** Dark, combed flat back over the crown to a violet tie at the nape, then a long three-strand braid down her back. The braid is skinned head → neck → chest, so it follows her turns without swinging through her back.
- **Blindfold.** `PILOT_seer_blindfold` plus its knot and two tails, all on the head bone. It is a cloth band that bridges the eye sockets, and its material burns a single almond eye with an iris ring through at the front. Use `set_blindfold(rig, on=True, glow=0..1)`; the control is a Value node named **Glow** in `PILOT_seer_blindfold_mat`.
- **T'ai chi deformation.**
  - The clavicles follow 30% of the upper-arm rotation, through drivers on `shoulder.L/R` rotation X and Z. Set `rig["clavicle_follow"]` (default 0.3) to change it, or 0 to turn it off.
  - Because the drivers own those channels, don't key `shoulder.*` X/Z rotations on the Seer yourself.
  - An arm raise of +120° on `upper_arm` goes past vertical; about 90° reads as overhead.
  - A wide sinking stance, spine twist, single whip and crossed arms all checked clean.

### Skinning change (all pilots, 2026-12-09 evening)

- **Body skinning now runs two armature passes mixed per vertex:** plain linear skinning within about 12–25 cm of the shoulder joints, and volume-preserving dual quaternions everywhere else (the `dq_mask` group, plus a second modifier `ArmatureDQ` with Multi Modifier on).
- Arms raised to horizontal and overhead no longer balloon at the shoulders, and knees and elbows keep their volume.
- Poses are unchanged; only the deformation got better.

### Using them in shots

- The pilots are about 30–36 MB each, compressed, and `desk_render.sh` ships them with every job.
- Use Cycles for close-ups. EEVEE works for layout; hair, SSS and the cornea are approximations there.
- The **jaw**: pose the `jaw` bone *or* use `expr_jaw_open`, not both at full strength.
- **Hair** is rigid on the head, so it does not react to brow raises.

### Likeness pass (2026-12-09 evening)

- **Each pilot's neutral face now carries part of their signature expression.** The keys are relative to that neutral, and a baked key's slider goes down to −1, so a negative value relaxes the bake:

  | Pilot | Baked into the neutral |
  |---|---|
  | Abyssal | `brow_down` 1.0 (a permanent scowl) |
  | Vanguard | `brow_down` 0.85, `contemplative` 0.25 |
  | Bell | `brow_down` 0.4, `contemplative` 0.2 |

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
  - Bell is a generic calm young woman.
  - Displacement fields only go so far; a sculpt pass by hand would be the next big step.
- **`expr_jaw_open` and the `jaw` bone don't part the lips cleanly.** Both lips are in one face set and the slit looks zipped (shared vertices), so the mouth stretches. It needs an edge split and teeth. Avoid open-mouth shots.
- **Hair.**
  - All grooms are rigid on the head bone: they don't react to the brows, and long hair (Bell) can pass through the shoulders on big head turns.
  - Vanguard's hair is still more spiky than tousled.
  - Bell's float groom lies in a fixed plane: if it sits above or below your water, tune `float_supine(depth=...)` or move the water.
- **Boots** are smoothed convex hulls and look like wedges.
- **Collars and cables are rigid on the chest.** The Abyssal's chins can clip the coils on extreme head turns.
- **Untested:** shoulders raised far above horizontal, and deep hip flexion on the Abyssal. Tested: the kneel, the hand gestures, the look back and the float.

### Review

`review_pilots.py --mode checks|closeup|expr|turnaround|turntable|all_stills` renders the review set. Use Cycles on the desktop through `desk_render.sh`; `--eevee --res 50` gives quick local looks. `review_sheets.py` makes the sheets and turntable encodes in `/tmp/gwrev/opening/pilots/`.
