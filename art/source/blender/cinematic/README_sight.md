# Opening cinematic: the Sight, the Void Seer's intro (layout)

This is the phase 1 layout animatic for the Void Seer's segment of the opening. The treatment is `art/reference/cutscenes/opening/README.md`; see "James's notes on the storyboard (2026-12-09, evening)". Nothing here is approved or loaded by the game.

The setting is a quiet observation deck on an orbital station, with a five-pane, floor-to-ceiling panoramic window and the Well glowing violet-black far beyond. The action:

1. The dark-haired pilot ties on a blindfold.
2. A violet glow burns through the cloth where her eyes are.
3. She fights the air in animal-style kung fu, mantis and snake: low coiled stances, hooked mantis hands, whip-fast strikes that land on the beat, freezes, a spin, a claw strike, and a one-leg mantis stance.
4. Out in space beyond the glass, the Void Seer wakes as her eyes glow. It fights the same form in mirror with her, 23 m tall, four frames behind her, with the weight of a huge body.

## Files

| File | What it does |
|---|---|
| `opening_sight.py` | Everything: the deck, the station and the Well, the pilot and her blindfold, the choreography, the mirrored retarget onto the mech, cameras, lights, render settings, the check, the sound bed, encoding and the contact sheet. |

The scene is rebuilt from scratch on every run, deterministically: seeded noise and no simulation caches. A build takes about 5 s on homebox (about 4 s on the desktop).

## The shot list

The segment runs 24 fps, 329 frames, 13.714 s: 8 bars at 140 BPM, where one bar is 41.14 frames. Every cut falls on a bar or a half-bar.

The music is the Sight's own section of `opening_score_smooth_edit.mp3` (61.714–75.429 s; it replaced the take 3 edit): B-flat minor, a soft breathing pulse, intimate wordless humming and glassy pads. Its loudness is steady at about −10 dB with no big drop, so the cuts sit on bar and half-bar lines. Its last two bars (from frame 248, 72.0 s) tighten toward the fight; they carry the match cut, the final wide and the mech's eye flare on half-bar 15 (74.57 s, frame 309.6). In the script that is `F_FLARE = hb(15)`, which rounds to **frame 310**: the hooks strike and the flare peak key there. Earlier notes and sheets say 309 for the same constant; nothing moved.

Story time is continuous: no cut skips or repeats time, so the match cut is honest.

| # | Shot | Frames | Bars | Duration | Framing | Camera move | Action | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | Station | 1–62 | 0–1½ | 2.58 s | Extreme wide exterior, high and behind the station; 30 mm | Slow push toward the deck | Not a human station: a long faceted spindle of dark carapace with swept crest blades, two pairs of jointed mantis limbs folded beneath it, one long spire reaching past it with a burning tip, sparse violet seams along its plates, and four great glowing apertures. It hangs before the Well | The mech is hidden in this shot only; the station drops out of the render after it |
| 2 | Tie | 63–103 | 1½–2½ | 1.71 s | Close-up from behind her head; 50 mm, f/2.8 | Creeps in | She ties the knot: the two cloth ends cross behind her head (her left hand over the top, f64), tuck through (f70), come back out (f76), and two pulls cinch it (f83, then hard on f94, her head pulled back a touch). Her hands let go at f100 and the tails drop and swing | Only stars beyond the glass. The ends and knot are the scene's own (`build_tie`), driven from her head and hand bones. Since pass 4 the knot ties at her back-left, where the pilot's own sits, and at f108, off-screen in the glow shot, the ends hand over to the pilot's own knot and tails |
| 3 | Glow | 104–144 | 2½–3½ | 1.71 s | Extreme close-up on the cloth over her eyes; 85 mm | Slow push in | The violet glow burns through the cloth (frames 111–128); her head lifts a touch | The glow lights her face (a small point light, since EEVEE doesn't light from emission) |
| 4 | Reveal | 145–206 | 3½–5 | 2.58 s | Over her **left** shoulder through the glass, 32° round from straight behind her (passes 1–3: 19°); 33 mm. James picked it from pass 4's side-on options (see "The reveal camera") | Slow push, then a rack focus from her to the mech; since pass 4 the aim follows her and the mech lazily, so it doesn't chase the strikes | She sinks into a deep snake coil (to 162). The snake strike, her **left** (near-side) hand, whips out on the beat (166) as she lunges into a bow stance; freeze; she snaps back into the mantis guard, hooks high (186), freeze; she drops low and the hooks rake down (197). Out in space the Seer's eye opens (150) and it fights with her in mirror | She sits frame right, the Well centre, the mech frame left; her spear crosses toward the Well. The strike is left-handed so that it shows: her right hand is hidden behind her body from this camera |
| 5 | Palm | 207–247 | 5–6 | 1.71 s | Medium, three-quarter off her right front (38°), a little high; 40 mm | Locked off, slight drift | The torso winds up (206–217), a 9-frame whip spin (217–226), and she slams down low and wide on 227 with the claw chambered at her hip; a freeze; then the claw strike lands on frame 247 at the end of a ~0.55 m lunge | Strike-to-claw cut out on the hit |
| 6 | Claw | 248–288 | 6–7 | 1.71 s | The same three-quarter framing on the mech: her camera offset turned half round (not mirrored) and ×12, anchored on the mech's chest where its claw **lands** (251), trucked sideways a little so the claw tips stay in frame | Locked off, slight drift | The mech lunges into the frame and its claw strike lands four frames after hers (251), freezes, then snaps back into the snake coil (272) | Match cut: same lens, screen size and screen direction |
| 7 | Final | 289–329 | 7–8 | 1.71 s | Low and wide over her right shoulder through the glass; 30 mm | Slow push | She rises onto her left leg, knee high, mantis hooks over her brow (303); on the flare (310) she drops off the leg into a lunge as both hooks strike. Her reflection in the coated centre pane lies over the mech, which mirrors her | The camera sits on the line from the mech through her reflection at frame 311. That frame is now her lunge, so the camera sits lower than in pass 2, and at 303 the top of her head is at the top edge |

## The kung fu (pass 3)

James: "T'ai chi should be more animalistic kung fu, more dynamic." From frame 140 she fights in mantis and snake. The pass 2 review found that her moves read small at preview size and the mech's poses looked nearly alike from beat to beat, so pass 3 makes everything bigger, longer and lower. Every beat frame, the cut (248), the mech's claw landing (251) and the flare (310) are unchanged.

| Frame | Beat | Her move | The mech (4 frames later) |
|---|---|---|---|
| 148–162 | | **Coil:** sinks deep into a cat stance. Hips down from 0.92 m to 0.56 m (pass 2: 0.72), weight back over the rear foot, front foot on its ball, torso hunched 20° and wound 38° to her left, the left hand cocked back by her ribs | Vanes fold tight, tail coils |
| 162→166 | half-bar 8 | **Snake strike:** her rear (left) hand spears out at throat height at a straight arm, 1.05 m forward of where she stood (pass 2: 0.70 m with the right hand). The body drives 0.45 m forward into a bow stance with the front foot stepping out, the torso unwinds 86° and leans 26°, the rear heel lifts and the right hand pulls back to the hip. Freeze to 176 | Its blade arm thrusts; vanes sweep back like a dart, tail streams straight back |
| 182→186 | half-bar 9 | **Mantis guard:** gathers low (182), then snaps back and up, weight on the rear leg, the front foot back on its ball, right hook high above her head line, left hook at the chest. Freeze | Vanes fan wide and high (the threat display), tail raised over it |
| 193→197 | beat | **Rake:** cocks a touch higher, then drops 0.2 m and folds 34° forward as both hooks rake down and forward to hip height | Vanes beat down with the rake |
| 206–217 | | **Wind-up:** the torso winds 46° to her left, hands drawn in to the chest | Vanes fold, tail coils |
| 217–226 | | **Spin:** a full turn in 9 frames (pass 2: 15), with a trapezoid speed profile peaking at ~50° a frame, arms flung wide mid-turn. Since pass 6 the whole body turns on the ball of her left foot (heel up 28°), her weight over it, the right leg tucked in off the floor (ankle 10–12 cm up, heel 20°) | Vanes swept round |
| 227 | half-bar 11 | **Slam:** the right foot stamps out and she drops hard to her lowest (hips 0.52 m) in a wide stance, claw chambered at the right hip, left hook guard high, a small rebound by 231 | Vanes swept up behind like a stooping hawk |
| 240–247 | the bar (cut on 248) | **Claw strike:** cocks further back and down (243), then a ~0.55 m lunge. The front foot steps out 0.42 m and the rear foot drags in with its heel up; the torso unwinds 102° and leans 28°, and the right claw lands at a straight arm 1.12 m forward (pass 2: 0.80 m) | Lunges into the claw shot; its claw lands on 251, claws spread wide, vanes swept back, tail lashing |
| 263→268 | half-bar 13 | **Coil:** rises a hair, then snaps back into the low coil: snake's head (right hand) low and forward, left hook raised above her head | Vanes fold tight, tail coils |
| 289–303 | | **Rise:** onto her left leg, right knee up to hip height with the toes pointed, hooks over her brow, chest up | Vanes raised high, tail high |
| 305→310 | half-bar 15, the flare | **Both hooks strike:** she drops off the one leg, stamping the right foot down 0.36 m forward into a lunge as both hooks drive forward and down (≈1.0 m forward) | Vanes flare to their biggest shape on the eye flare, tail lashing |

How it's built:

- **The tables.** `kf_hands`, `kf_root`, `foot_l`/`foot_r` (with `steps` arcs and `heel` lifts), `TORSO` and `HAND` in `opening_sight.py`; `track()` interpolates them per frame.
- **The snaps.** A segment marked `"in"` accelerates (u³) and stops dead on its key: a whip, then a freeze. The root uses `"in2"` (u²) on the strikes, so the body leads the hand's whip and both stop on the same frame.
- **Hands are body-relative** since pass 3: the root offset is added when they're keyed, so a lunge carries the strike. Strike targets are keyed past arm's length on purpose; `clamp_reach` straightens the arm (0.985 of its length) from the twisted, leaning shoulder.
- **Heel lifts turn the foot about its planted ball,** which raises the ankle. In pass 2, a negative foot pitch raised the *toes* instead, and the front foot floated about 9 cm off the floor in the cat stance.
- **Anticipation.** Every snap has a small anticipation: a sink, a cock or a gather 2–5 frames before it.
- **Keying.** The pilot is keyed every frame from 140.

## Her legs and the spin (pass 6)

James on the final: "she twists her body around so her legs are the wrong way around." The cause was her knees, not the spin's twist:

- **The knees bent backward in every frame.** The leg IK used the elbow's pole convention (-90°). But the pilot's thighs are rolled 180° from its shins (each bone flexes on +X; the previous pilot build had the same rolls), so at -90° the IK turned each thigh about 160° on its own axis and bent the knee backward, away from its pole. The twist check below measured it: before the fix, each knee pointed 136–180° away from the hips and 150–180° away from its own toes, in all 329 frames. It shows wherever her legs are in frame (the reveal, the spin, the slam, the claw lunge, the rise and the flare), and the mech's legs, which follow hers, were turned with them. Her chest never turned more than 37° from her pelvis (the claw strike at 247), before or after.
- **The fix:** `Performer.calibrate_knees` tries both pole angles on a bent test pose and keeps the one that bends each knee toward its pole (+90° for this pilot; the build prints `KNEE L pole angle +90`). It holds whatever rolls a future pilot has.
- **The spin turns the whole body about one foot.** Before, the whole stance turned about a point under her hips, so both planted feet skated round a circle. Now the root, hands, feet and knee poles all turn about the ball of her left foot. She shifts her weight onto that foot from the wind-up (217), rises over it with the heel up, and tucks the right leg in off the floor. On 227 the right foot stamps out into the slam. The slam pose, the beat frames and the cuts are unchanged.
- **No flips between keys.** The root's and the feet's rotations are keyed as quaternions every frame, and `to_quaternion()` returns the short-way sign. Past 180° of the turn, the sign flipped from one key to the next, so in the motion-blur shutter between two keys the body swung back the long way. Each key is now made compatible with the one before. Sampled at quarter frames, her hips now turn the same way throughout the spin, up to 14° a quarter frame, with no reversals.
- **The rear foot turns out** 18–20° (about its ball) in the snake strike's bow stance (166–182), the claw lunge (247–263) and the flare lunge (310–329), so its toes point where its knee does (`turn` in `choreography`).
- **The twist check** (`--check`, `twist_*` in `opening_sight.py`). Every frame, for her and for the mech, it measures headings seen from above:
  - the chest against the pelvis;
  - each knee against its toes and against the pelvis;
  - each foot against the pelvis.
  A bone's heading is her rest front carried by the bone's rotation from rest. A knee's heading is the way it bends once it bends 20° or more (for the mech's digitigrade legs, measured to the ball), otherwise the way the thigh's front faces. The limits are 50° for the chest, the knees and the feet against the pelvis, and 30° for a knee against its toes. The check writes `twist_pilot.csv` and `twist_mech.csv` next to `check.json`.
  After the fix, both are within the limits in all 329 frames:

  | | Chest–pelvis | Knee–toes | Knee–pelvis | Foot–pelvis |
  |---|---|---|---|---|
  | Her | 37° (247) | 21° (262) | 41° (166) | 34° (166) |
  | Mech | 37° (251) | 22° (201) | 33° (170) | 33° (170) |
- **Stills.** EEVEE before/after on the desktop: `sight_pass6_spin_before_after.png` (217–227) and `sight_pass6_beats_before_after.png` (coil, snake, mantis, rake, wind-up, claw, rise, flare). The station (40) and glow (125) stills are identical before and after. The tie (80) differs by at most 6/255 in a few thousand pixels (light off her unseen legs), so shots 1–3 are unchanged.

## The mech's beats

`SeerV1.bake` (since pass 3) follows her through the model's own API rather than `bake_pilot_action`:

1. `pose_from_pilot(mirror=True)` gives the mech's body for each of her frames.
2. On top of that it lays its own beat state from `SeerV1.BEATS`: a vane shape (the model's `FIN_*` constants), a tail curve (`TAIL_*`, resampled to 6 points so curves can be mixed) and the free hand's claw curl and spread. These snap on her beat frames with the same eases as she does.
3. **Springs:** the springs run on the vanes and tail only, 1.5× stiffer and damped at ≥ 0.55, so they follow through but settle inside a hold. The body has **no** springs: it takes her mirrored pose exactly. Pass 2's springs (arms at ~2.4 Hz) smeared each snap over ~10 frames, which made the poses look alike.
4. The action is shifted **4 frames late**, as before.

Measured on the mech's witness view, the silhouette change between consecutive beats is now 0.17–0.25 of its height (pass 2: 0.02–0.09). Its body stops dead 4 frames after each of her snaps.

## Her light and the tails (pass 4)

The pass 3 review found her black suit vanishing into the dark room in the cut (186, 197, 213, 221, 227, and the final shot around 303–310). Pass 4 fixes it with light, not pose:

- **Rim kickers** (`build_her_rim`). Two small area lights, `SIGHT_her_rim.L` (violet, screen left) and `.R` (cool white, screen right), sit behind her *as each shot's camera sees her*: 1.3 m beyond her chest along the camera's line, 0.62 m to either side and 0.5 m up, aimed at her upper chest. They are keyed every frame, so they follow her through the lunges and the spin. They work in the reveal, palm and final shots (`RIM_SHOTS` scales them per shot: 0.75, 0.8 and 1.25 of `RIM_W` = 160 W) and are off elsewhere.
  - **Light linking:** they light only her (a receiver collection of her meshes: body, gear, blindfold, tails). The first test without it put a pool of light on the floor and two bright bars (the lights' own highlights) in the glass panes.
  - **Specular 0.4:** at full specular, the glossy shoulder plates blew out to white.
  - Rim only, no fill: her front stays dark from the camera's side. But in the reveal and the final shot the kickers are between her and the glass, so her reflection in the coated centre pane is now lit and reads as a small figure beside or over the mech. That is the final shot's idea; in the reveal it shows a little early (hence the reveal's lower 0.75).
- **Seam glow ×1.7** (`SEAM_LIFT`, `lift_suit_seams`): a multiply node in the scene's copy of `PILOT_seer_suit`, between the seam mask and the emission strength. The pilot file is untouched.
- **The pilot's own tails** (`build_tail_swing`). From `TIE_HANDOVER` (108) the pilot's `PILOT_seer_blindfold_knot` and `_tail.L`/`.R` show, and the scene's `SIGHT_tie_end.L`/`.R` and `SIGHT_tie_knot` hide. Both ways are keyed: `set_blindfold` keys every blindfold part visible on frame 1, and that key used to override the tie's unkeyed hide, so in passes 1–3 the pilot's tails probably showed alongside the scene's. The swap happens in the glow shot, a frontal close-up, so it is off-screen.
  - The pilot's tails are rigid meshes on the head bone. The scene gives them secondary motion: a small armature of its own (`SIGHT_tails_rig`, on her head bone) with a 4-link chain fitted down the middle of each tail, vertex weights by distance along it, and an Armature modifier first in each tail's stack. The pilot file is untouched.
  - The chains are simulated in world space from her sampled head (8 substeps a frame): damped and inextensible, pulled toward a target shape that keeps the head's yaw but only part of its pitch and roll (cloth hangs), with some drag, a cone limit so no link flips over her head, and spheres on her head, neck and upper back. They trail in the spin, fly out horizontally mid-whip (224), and flick on the snaps (176, 247). The build prints the swing per 6 frames (`TAILS ...`).
  - Edit mode for the new armature runs with only it selected. With her rig still selected, multi-object editing took **her** armature through edit mode too, which rebuilt her bones under references the script still held and made the build non-deterministic. Keep that guard.

**Pass 5, before the final: the murky shots lifted.** James was promised that the tie close-up, the palm shot's close spin crops (around 213 and 221) and the final's rise (303–310) would read before the final. Pass 5 adds more of the same kind of light. There is still no flat fill, and the room's light and the exposure are unchanged. Every light below is linked to her (and the tie's cloth) only. `--lift GAIN` scales all of it (`--lift 0` is pass 4's light). The before/after sheet is `sight_pass5_lift_before_after.png`.

| Light | Shots | What it does |
|---|---|---|
| Rim kickers, stronger (`LIFT_RIM`, added to `RIM_SHOTS`) | tie 0.5, palm 0.8 + 0.5, final 1.25 + 0.6 | In the tie shot they frame her head (`RIM_FRAMING`: 0.9 m beyond it, 0.42 m to the sides), so the hair, the knot, the ribbons and her sleeves get an edge against the stars |
| Top kicker `SIGHT_her_top` (`TOP_SHOTS`, `TOP_AT`) | tie 10 W, palm 24 W, final 50 W | Above her head and 0.3 m toward the camera, aimed at her chest (the knot in the tie shot): the camera's side of her silhouette, i.e. shoulders, arm tops, hooks, hair and the blindfold's tails, which the rims behind her only find at the far edges |
| Strips `SIGHT_her_strip.L/.R` (`STRIP_SHOTS`) | palm 90 W, final 60 W | Two tall (0.3 × 1.9 m) **reflection-only** lights (`diffuse_factor` 0), 1.3 m out, 105° round from the camera's side of her on each side. Her suit is glossy black, so it shows its shape only by what it reflects: they draw long highlights down her flanks, legs and arms. A diffuse bounce card was tried first and showed nothing on the black suit |
| Seams (`SEAM_SHOTS`) | palm ×1.3, final ×1.4 | On top of `SEAM_LIFT`, keyed per shot on the `SIGHT_seam_lift` node |

The sheet shows the result: the hair, sleeves, knot and ribbons read in the tie shot; in the spin crops her torso, hips and legs read as black satin against the room; in the final her legs, back and raised arms read beside the mech.

**Fitted to the reworked pilot.** The reworked `pilot_seer.blend` went live at 08:10 (SHA-1 `f8310b89…`): short, choppy, side-swept hair; a narrower band (about 36 mm at the front and 42 mm at the back, was 54); the knot about 1.8 cm higher, at her back-left. The settings are module constants next to `TIE_KEYS`. `None` means "measure it from the pilot's own band, knot and tails at build time", so small pilot edits follow automatically; a number overrides.

| Constant | Now | Resolves to (this pilot) | What it is |
|---|---|---|---|
| `TIE_HANDOVER` | 108 | | the frame the pilot's knot and tails take over |
| `TIE_KNOT` | `None` | (0.057, 0.096, 0.036) × s from her head centre | the scene's knot: on the pilot's own knot, so nothing jumps at the hand-over (passes 1–3: centred, (0, 0.11, 0)) |
| `TIE_KEYS_KNOT` | (0, 0.11, 0) × s | the hands shift (0.057, −0.014, 0.036) m | the knot `TIE_KEYS` were keyed round. While her hands are at the knot (58–96) they follow its offset from it, fading in from 50 and out by 104, so they still come down at their own sides |
| `TIE_ANCHOR`, `TIE_ANCHOR_DEG` | `None`, 43° | L (0.071, 0.076, 0.036), R (−0.070, 0.075, 0.032) × s | where the ends leave the band: on its outer surface, 43° either side of straight back, at its mid-height there (passes 1–3: at eye level, 3.5 cm low on this band) |
| `TIE_WIDTH` | 0.026 × s | | the ribbons: 0.034 on the 54 mm band, scaled to the 42 mm one |
| `TIE_HEAD_R` | `None` | 0.103 × s, centred 0.032 × s above her head centre | the ribbons are kept outside this sphere: the band's outer surface at the back. Passes 1–3 used 0.10 round the eye line, which leaves the ribbons ~1 cm off the short hair below the band |
| `TAIL_BONES`, `TAIL_FREQ`, `TAIL_DAMP`, `TAIL_RIGID`, `TAIL_INERTIA`, `TAIL_MAX_SWING`, `TAIL_COLLIDE` | 4; 2.6→1.6 Hz; 0.3; 0.7→0.2; 0.55; 70°; head 0.112, neck 0.075, chest 0.15 × s | | the swing |

After the release (100–108) the scene's free ends hang toward the pilot's own tails' rest tips (both sweep back and to her left), so the tie shot's last frames already show the pilot's tail shape. Every build prints a `TIE fit` line with all of the above. The chain fit, the weights and the collision spheres (shrunk so they never push the rest shape) are measured from whatever tail meshes the pilot has, so the swing needs no retuning, only a look. On this pilot the tails hang to z 1.49 m, and the kung fu (frames 136–329) is identical, bone for bone, to the old pilot's.

## The reveal camera (pass 4)

The brief: more side-on, so the snake strike (166) reads across the frame; same lens and feel; the mech in frame; screen direction consistent with the shots either side; and if side-on hurts the composition, say so rather than force it. Pass 4 kept passes 1–3's position and rendered the alternatives (`sight_reveal_options_v3.mp4`); **James picked over her left, 32°**, which is the default since the final (`REVEAL_SIDE, REVEAL_YAW = -1, 32`). `--reveal SIDE:YAW[:D0:D1]` still renders the others (`-1:19` is passes 1–3):

| | Over her left, 19° (passes 1–3, `--reveal -1:19`) | Over her right, 36° (`--reveal 1:36`) | Over her left, 32° (**the default**) |
|---|---|---|---|
| Her spear on screen at 166 (shoulder to hand, of frame width) | 0.06, mostly into depth | 0.10, screen right | ~0.08, screen left, across the Well |
| The Well | behind her | **out of frame** | between her and the mech |
| Side of the line (her → mech) | across from the palm, claw and final shots | **same side** as palm, claw and final | across from them, more visibly |
| Composition | her frame right, the mech frame left | her low in the left corner, the mech frame right, an empty dark left half | her frame right, the Well centre, the mech left |

The geometry caps it: the mech is only ~10° off her facing line, and a 33 mm lens covers 57°. On her right side, any angle past ~40° loses the mech; at 36° the arm is still mostly foreshortened, and it reads against dark glass. Angling her strike toward the mech (her left) made it shorter on screen from the right, so the choreography is unchanged.

## Staging

- **She stands** 3 m from the centre pane, facing the glass (+Y), in an alien observation chamber: a five-pane bay (panes at 0°, ±36° and ±72°) between tapered blade mullions, walls and floor of dark lacquered carapace with faint violet seams, ribs that rise from the floor and sweep over the ceiling to converge above the glass like the veins of a wing, a keel down the ceiling, and a dim pointed-lens doorway behind her.
- **The mech** floats about 44 m out and 8 m to her left, facing her, 23 m tall: the model at ×12.
- **The Well** is a turning disc 2.6 km away, below the horizon and to her right, with a black core that hides the stars. It is visible in shots 1, 4 and 6, and at the edge of 7.
- **The mech is a reveal.**
  - It is hidden in shot 1.
  - It is dark, unlit with every glow at zero, until frame 150, a beat after her glow, as shot 4 opens. Before that it is a black shape against black space.
  - Its light (a cool rim, a dim fill and a violet core point) has cutoff distances, so it never reaches the station.
- **Violet** belongs to the Seer's world: her blindfold, the mech, the Well, and (since pass 2, per James) the station's seams and apertures, kept sparse so her glow and the mech still lead.

## The mirroring

The mech goes through the Void Seer v1 API (`art/source/blender/void_seer_model_v1.py`, loaded with `runpy`), the default since pass 2:

- `build_model("pbr")` builds it into the scene. The script swaps CG materials onto its roles (lacquered bottle-green plate, the near-black suit, steel, the violet roles as keyed emission) and keeps the model's own eye material, so `set_eye_glow` drives it, at a base of 12.
- `SeerV1.bake` (pass 3, above) follows her with `pose_from_pilot(mirror=True)`: her right hand drives its left, so on screen they move like a reflection. Its own vanes, tail and free claw change with each beat, and only they go through the model's springs (`common.simulate_springs`, with `S.springs` swapped for the bake and restored after).
- The baked action is then shifted **4 frames late** (the weight of a huge body), and the object drifts slowly.
- `set_eye_glow` keys the eye: dark until frame 150, open, then a hard flare (3.0) peaking at frame 313 (`F_FLARE + 3`), with the model's own halo.

`--mech PATH` (a `.blend`) or `--mech none` (a proxy) still use pass 1's own retarget (`retarget_mirror`, `MX · R · MX`).

## The swappable parts

- **The pilot.**
  - `gw_pilots.load_pilot("seer")`: it takes `pilots/pilot_seer.blend` when that exists, otherwise the helper's proxy mannequin.
  - The animatic renders **the real pilot**: `pilot_seer.blend` landed at 21:24, mid-build. `--proxy-pilot` forces the mannequin.
  - The real rig's auto-shoulder (`gw_clavicle_follow`, a Copy Rotation from the upper arm) forms a dependency cycle with the arm IK. The scene removes it from its own copy; the pilot file is untouched.
  - The forms go through the contract API: `reach()` IK for the arms, `set_bone_rot`, `hand_pose`. The feet have the script's own IK with planted soles.
- **The blindfold.** `ensure_blindfold()` uses the pilot's own blindfold if it has one; the pilots agent's `seer_gear` builds one. Otherwise it fits a proxy band to the head by ray casts, with a knot and two tails, on the head bone. It uses the same object names and the same "Glow" Value node, so one control (`set_blindfold`) drives either.
  - The real one (`pilot_parts.mat_blindfold`), which the animatic shows, burns **a single eye**, following the treatment's cyclops idea.
  - The proxy burns **two eyes**, following James's wording, "her eyes glow purple through it". Pick one.
- **The mech.** By default, the Void Seer v1 API (above). `--mech PATH` appends the `VoidSeer` collection from a `.blend` instead; `--mech none` builds a proxy silhouette with the same bone names.
- **The knot.** `build_tie()` draws the two cloth ends (ribbons on keyed NURBS points) and the knot, from her sampled head and hand bones, so it works on any pilot with the contract's bones. They play the tie; from `TIE_HANDOVER` the pilot's own knot and tails (separate objects named `*blindfold*knot*` / `*blindfold*tail*`) take over and swing (above). When the rebuilt `pilot_seer.blend` lands, read the build's `TIE fit` line and retune the `TIE_*` constants.

## How to run it

Run from the repository root. On homebox, use the `hb_blender` wrapper, never the Blender binary directly. Frame ranges render on the desktop.

```bash
B=/home/james/gwrev-render/bin/hb_blender
S=art/source/blender/cinematic/opening_sight.py
$B -b --factory-startup --python $S -- --layout --res 50 --samples 8     # one still per shot (layout/)
$B -b --factory-startup --python $S -- --check                           # check.json, twist_pilot.csv, twist_mech.csv
$B -b --factory-startup --python $S -- --view "321:-2.9,0.6,1.1:0,0.6,1.0:30"   # a debug still from any camera
art/source/blender/cinematic/desk_render.sh sight_kf /home/james/gwrev-render/sight/kf3 $S --stills 40,84,130 --preview 140-234   # kung fu review frames
art/source/blender/cinematic/desk_render.sh sight_r1 /home/james/gwrev-render/sight $S --frames 1-66
$B -b --factory-startup --python $S -- --encode                          # sound bed + review and share MP4s
python3 $S --sheets                                                      # sight_contact.png
```

The other options are `--out DIR` (the default is `/home/james/gwrev-render/sight`; frames go to `OUT/frames`), `--res PCT`, `--samples N` (the default is 24 EEVEE samples, or 128 Cycles samples with `--cycles-final`), `--stills 132,244`, `--mech PATH|none`, `--proxy-pilot`, `--save-blend`, `--rim GAIN` (scales her rim kickers), `--lift GAIN` (scales pass 5's extra light on her; 0 is pass 4), `--reveal SIDE:YAW[:D0:D1]` (another reveal camera, e.g. `1:36` or `-1:19`) and `--cycles-final` (render `--frames`/`--stills` in Cycles at 1920×1080; see "The Cycles final").

**Kung fu review (`--preview A-B` or `--preview f,f,f`).** It renders, at half size and 6 samples:
- a witness camera on her (off her right front, 15 mm, with its own fill light);
- one on the mech, from its matching side;
- the cut itself.

They go to `OUT/preview/{her,mech,cut}/`. Each frame costs about 3 × 4.6 s on the desktop, so frames 140–329 run as two chunks (140–234 and 235–329) on the two GPU slots, about 25 minutes. Start both together so that they sync the same `pilot_seer.blend`. The review tools live outside the repository, in `/home/james/gwrev-render/sight/tools/`:
- `kf_tri.py ROOT LO HI` composites the triptych (her, cropped and lifted | the cut | the mech);
- `kf_encode.py` (run with `hb_blender`) encodes it with the sound bed;
- `kf_sheet3.py` makes the labelled stills sheet;
- `kf_dump.py` (with `hb_blender`, build only, about 5 s) dumps her bones and the mech's, projected through the witness and shot cameras;
- `kf_sticks.py` and `kf_frame.py` turn that dump into stick-figure sheets, pose-delta and per-frame speed numbers, and in-frame checks. Use them to iterate on poses without rendering.
- Pass 4: `build_test.py` (with `hb_blender`, build only) checks the tie hand-over, the tails' swing, the rim lights and the reveal framing; `reveal_cands.py` projects candidate reveal cameras; `cmp_cols.py` lines up the same frames from several render folders; `kf_sheet4.py` makes the pass 4 sheet (v2 cut | v3 cut | her | mech).

**Render settings** (the animatic and the previews; the final is Cycles, see "The Cycles final"). EEVEE at 1280×720, 24 samples, with:
- AgX Medium High Contrast;
- depth of field and motion blur (shutter 0.5);
- screen-space ray tracing;
- a planar reflection probe on the centre pane;
- a compositor pass for bloom, vignette and grain.

## The Cycles final (pass 5)

James approved the final on 2026-12-10, with the reveal at 32°. It renders in Cycles on the desktop's slot 1, in five chunks:

```bash
S=art/source/blender/cinematic/opening_sight.py
for c in "1 1-66" "2 67-132" "3 133-198" "4 199-264" "5 265-329"; do set -- $c
  art/source/blender/cinematic/desk_render.sh sight_c$1 /home/james/gwrev-render/sight/final $S --cycles-final --frames $2 &
done
$B -b --factory-startup --python $S -- --encode --out /home/james/gwrev-render/sight/final   # review and share MP4s
python3 $S --sheets --out /home/james/gwrev-render/sight/final                               # contact and cut sheets
```

**Pass 6 re-render on RunPod.** After the leg fix, shots 4–7 (145–329) were re-rendered in Cycles on six RunPod jobs of about 31 frames each. The desktop stayed free, and shots 1–3 kept their desktop frames (the fix doesn't change them):

```bash
export GW_CLOUD_EXCLUDE="pilot_vanguard.blend pilot_abyssal.blend pilot_bell.blend"   # pilots the Sight doesn't load
export GW_CLOUD_TTL_MIN=45 GW_CLOUD_MAX_USD=0.83 GW_CLOUD_MAX_PODS=6   # six jobs to their deadlines stay under $5
i=0; for r in 145-175 176-206 207-237 238-268 269-299 300-329; do i=$((i + 1))
  art/source/blender/cinematic/cloud_render.sh sight_p6_$i /home/james/gwrev-render/sight/p6/cloud/j$i $S --cycles-final --frames $r &
  sleep 3
done; wait
```

`tools/p6_cloud.sh` runs exactly that and logs the pilot's SHA-1 as each job packs (`desk_logs/p6_cloud.log`). The cloud frames were then copied over 145–329 in `final/frames`, and the pass 5 desktop frames were kept in `p6/old_final/` for the comparison.

`/home/james/gwrev-render/sight/tools/final_queue.sh` does the queueing politely: it waits until no Vanguard chunk is still waiting for a slot, then queues the five, and logs the pilot's SHA-1 as each chunk syncs (`desk_logs/final_queue.log`). `tools/final_check.py` checks the frames (missing, black, level jumps, fireflies against both the spatial median and the neighbouring frames, pops at the chunk seams).

`setup_cycles` (after the build): 1920×1080, 128 samples, adaptive (0.015), OpenImageDenoise with albedo and normal, motion blur at shutter 0.5, indirect clamped at 6 and glossy filter 1.0 against fireflies, and the vignette's blur scaled for 1920. The scene is built for EEVEE, so three things are translated for Cycles:
- **The lights** (`cycles_lights`). No light is seen by the camera (Cycles shows area lights as bright cards). EEVEE's per-light diffuse and specular factors don't exist in Cycles: a light whose factors differ becomes a diffuse-only light and a glossy-only twin (`*.gloss`), each coloured by its factor. Without that, the room's lights (specular 0) showed as cards in the glass and the glossy floor, and her black hair went silver under her kickers. Her kickers (rims, top, strips) cast shadows in Cycles; unshadowed, their light went through one hand into the other and came back out of the skin as a hot orange line (subsurface scattering), where her wrists cross in the tie and on her hands in the reveal. EEVEE's cutoff distances don't exist either: each still light with a cutoff (the mech's rim, rim 2, fill and core, the Well's bounce) is linked to the objects within its reach, so the mech's light still never reaches the deck.
- **Her hair** (`cycles_materials`, the scene's copy only). The pilot's Cycles output is a Chiang hair BSDF whose lobes can't be weighted; behind her kickers it read mid-grey. Huang, with reflection 0.5, transmission 0.2 and secondary reflection 0.25 (`CYCLES_HAIR`), keeps it black with a sheen, as EEVEE has it.
- **The plain panes.** EEVEE reflects in them only what is on screen, so the animatic shows her reflection only in the coated centre pane. Cycles reflects for real, and at EEVEE's 0.11–0.6 her lit reflection showed in every pane, one beside the mech in the reveal. In Cycles they are real glass, 0.02–0.10 (`CYCLES_GLASS`); the coated pane keeps its 0.38, so the final's reflection over the mech still reads.

The planar probe and the shadow settings are EEVEE's only. The fake glow lights (her eyes, the mech's core) stay: in Cycles the emission lights things too, but they are small.

## Sound

The bed is the Sight section of the opening score (smooth edit, 61.714–75.429 s), plus the game's own SFX only; nothing is generated:
- `vortex_ambience_1` under the exterior;
- `engage_2`, slowed, under her glow;
- `engage_1`, slowed, as the mech's eye opens;
- `well_flash_1`, slowed and low-passed, on the flare.

## Known limitations

- **The pilot's hands.**
  - The knot (pass 2) is blocked: the cloth ends are flat ribbons that cross, cinch and drop, but read a little stiff, and the crossing wrists fill the close-up. The rebuilt pilot's soft cloth blindfold should replace the ribbons' look.
  - The palms come from IK without forearm twist control. The push's palms face the lens because the wrist is pronated by hand (`hand_angles`), and the cloud-hands palm turns are only approximate.
- **Her reflection is a real reflection** (the EEVEE planar probe; Cycles does it natively), but it is faint at layout quality. The centre pane is "coated" (38% base reflectance since pass 2, up from 30%) so it reads.
- **EEVEE doesn't light from emission,** so point lights fake the blindfold's glow on her face and the mech's core.
- **The station** is seen only in shot 1 (the deck's glass faces the Well, away from it), so it is detailed for that camera only: windows and greebles sit on the sides it sees.
- **The Cycles final against the EEVEE animatic** (pass 5). The look matches (see "The Cycles final"), with these differences left in:
  - Her reflection in the coated centre pane is crisper and brighter in Cycles. In the reveal (145–193) it stands between her and the Well as a lit figure; the animatic shows it too, fainter. It is the final shot's idea arriving early.
  - Faint ghosts of her reflection remain in the plain side panes at a slant (0.10 at grazing).
  - In the tie close-up the back of her head is darker than in the EEVEE stills, because her kickers cast shadows in Cycles; her hands, sleeves (seams and edges), the knot and the ribbons read. Backlit skin shows a faint warm edge where her fingers overlap.
  - Bloom, vignette and grain are the same compositor pass at 1920×1080, so the grain is finer than in the 720p animatic.
- **The tie on the reworked pilot (2026-12-10).** Fitted (above) and checked in a tie beat test (`p4test/tie`): the knot and ribbons sit on the band, not off the hair, and the hand-over at 108 is seamless from behind. Pass 5 lifted the tie close-up (her hair, sleeves, knot and ribbons now read), but it is still filled by her crossing forearms (64–76).
  - The tails' collision spheres are her head, neck and upper back, not her hair (a `CURVES` object); the short hair is mostly above where the tails swing, but they can brush through its ends.
- **Pass 3 framing (measured from the shot cameras):**
  - In the reveal, the coiled left hand (158–163) and the right hand pulled to her hip (166–176) drop below the bottom edge, and the rake's hands sit at the bottom edge. Her strike, the guard and her head stay in frame.
  - The snake strike (166) reads least well of her beats in the cut. The reveal camera looks over her left shoulder in the direction she strikes, so even the left-hand spear mostly points into depth: you see the lunge and a small hand left of her head. The mech's mirrored blade thrust (170) carries the beat. Aiming her strike toward the mech gained only 4% of frame width and pushed the mech's blade off the left edge, so it wasn't kept. Pass 4's side-on options are under "The reveal camera"; since the final the camera is at 32°, where the spear reads across the frame toward the Well (~0.08 of frame width, was 0.06).
  - In the palm shot, the top of her head is cropped, as in pass 2.
  - In the claw shot, the mech's head is cropped, as in pass 2. After its coil (272–288), its vanes go off the left edge.
- **Homebox memory.** Rendering the real pilot locally passed the wrapper's 6 GB cap on the fifth still, so render stills of it on the desktop too. Builds and `--check` are fine locally.

## Render times (pass 1, desktop RTX 3070, EEVEE 1280×720, 24 samples)

| Chunk | Frames | Time | Per frame |
|---|---|---|---|
| sight_r1 | 1–66 | 332 s | 5.0 s |
| sight_r2 | 67–132 | 348 s | 5.3 s |
| sight_r3 | 133–198 | 458 s | 6.9 s |
| sight_r4 | 199–264 | 355 s | 5.4 s |
| sight_r5b | 265–329 | 374 s | 5.8 s |

Total: about 31 minutes of GPU time for 329 frames, not counting queue waits (up to ~35 min for a slot). The local encode takes 26 s. Pass 1 logged "Shadow buffer full" (~2260/2048) on most frames; pass 2 raises the shadow pool from 512 to 1024 MB.

Pass 2 (2026-12-10): the station shot (frames 1–62) rendered at 4.76 s per frame (295 s), with no shadow-buffer warnings. Her shots wait for the rebuilt `pilot_seer.blend`.

Pass 3 (2026-12-10), the kung fu review: `--preview` for frames 140–329 (her witness, the mech's witness and the cut) ran as two parallel chunks at 4.65 s per render, about 22.5 minutes each. Then:
- `kf_tri.py` composited the triptych;
- `kf_encode.py` encoded it with the existing `audio/sight_bed.wav` (190 frames, 7.9 s);
- `kf_sheet3.py` made the stills sheet.

The outputs are `sight_kungfu_preview_v2.mp4` and `sight_pass3_stills.png` in `/home/james/gwrev-render/sight/`, with the frames in `kf3/preview/`. The pilot was `pilot_seer.blend` SHA-1 `eaf6e8c2…` (01:34), before the Seer rework. No Cycles finals have been rendered.

Pass 4 (2026-12-10): two beat tests (`--res 50 --stills`, about 2.5 s a still, 2–3.5 minutes a job), then the same two preview chunks at 4.7 s per render, about 23 minutes each (`sight_kungfu_preview_v3.mp4`, `sight_pass4_stills.png` from `kf_sheet4.py`, frames in `kf4/`). The first two chunks synced the pre-rework pilot (`eaf6e8c2…`) 90 s before the reworked one (`f8310b89…`) landed, so both were re-run on the reworked pilot, with the tie fitted to it, and replaced the first renders. The tie beat test (`p4test/tie`: eleven stills 58–110 and ten views 90–140, about 100 s) and the reveal options (`--reveal … --frames 145-206 --res 50`, about 3 minutes each) also ran on the reworked pilot, so every pass 4 deliverable shows it. A desk job tars `art/source/blender` when it gets its GPU slot, not when it is queued, so check `sha1sum` of `pilots/pilot_seer.blend` against the job's sync time if the pilot changes again.

Pass 5 (2026-12-10), the final. The light was checked in two EEVEE stills jobs on slot 2 (try A, then try B with the strips, about 2 minutes each) and in local Cycles tests through `hb_blender` (25%, 32 samples, about 9 s a frame on the CPU), which found the light, hair, glass and subsurface differences above. The reveal at 32° was checked in motion in an EEVEE clip of frames 130–224 at 50% (`sight_reveal32_cut_check.mp4`): the mech stays frame left and the Well centre through the whole reveal; the glow shot before it and the palm shot after it show neither, and the only frame-to-frame jumps are the two cuts. The Cycles final then ran on slot 1 after Vanguard's chunks (its chunks 1 and 2 were already queued; the wait was about 3 hours), desktop RTX 3070, 1920×1080, 128 samples adaptive, OIDN:

| Job | Frames | Time | Per frame | Notes |
|---|---|---|---|---|
| sight_c1 | 1–66 | 517 s | 7.7 s | station; its tie frames 63–66 re-rendered by r1 |
| sight_c2 | 67–132 | 2352 s | 35.6 s | tie and glow; tie frames re-rendered by r1 |
| sight_c3 | 133–198 | 1404 s | 21.2 s | glow end and reveal; reveal frames re-rendered by r2 |
| sight_c4 | 199–264 | 1292 s | 19.5 s | reveal end, palm, claw |
| sight_c5 | 265–329 | 976 s | 14.9 s | claw end, final |
| sight_r1 | 63–103 | 1152 s | 28.0 s | the tie, with her kickers shadowed in Cycles |
| sight_r2 | 145–198 | 887 s | 16.3 s | the reveal, the same |

About 2.4 hours of GPU time in all, 0.6 of it the re-runs. Chunks 1–3 synced before her kickers were shadowed for Cycles (the hot orange line between her crossed wrists at 76, found in chunk 2's frames); chunks 4 and 5 synced after, and r1 and r2 re-rendered the frames where her kickers are on in the tie and the reveal (frames with them off are unchanged by the fix). Every job synced `pilot_seer.blend` SHA-1 `f8310b89…` (mtime 08:10:08; logged at each sync in `desk_logs/final_queue.log`). `final_check.py`: 329 frames at 1920×1080, none missing or black, no level jumps, no pops at the chunk or re-run seams, and no fireflies (its three candidates are seam dashes and a highlight tip in motion). The local encode takes about 35 s for both copies.

Pass 6 (2026-12-10), the leg fix. Two EEVEE stills jobs ran on slot 2 (before and after, 25 stills each, about 2 minutes each). Builds and `--check` ran locally, about 10 s each. Shots 4–7 were then re-rendered in Cycles on RunPod: six Secure RTX 4090 pods at $0.89/h, four in Romania and two in the US. The settings were as in pass 5, and every job packed `pilot_seer.blend` `f8310b89…`.

| Job | Frames | Upload (178 MB) | Render | Per frame | Pod alive |
|---|---|---|---|---|---|
| sight_p6_1 | 145–175 | 286 s | 258 s | 8.3 s | 637 s |
| sight_p6_2 | 176–206 | 274 s | 274 s | 8.8 s | 636 s |
| sight_p6_3 | 207–237 | 211 s | 416 s | 13.4 s | 796 s |
| sight_p6_4 | 238–268 | 320 s | 488 s | 15.7 s | 876 s |
| sight_p6_5 | 269–299 | 288 s | 227 s | 7.3 s | 611 s |
| sight_p6_6 | 300–329 | 271 s | 283 s | 9.4 s | 641 s |

- **Time and cost.** Wall time was 14 min 48 s from launch to the last pod's termination, for 185 frames. That is 70 pod-minutes, and the account balance dropped by $1.02. The worst case (all six pods running to their 45-minute deadlines) was capped at $4.98. The account had no pods left afterwards.
- **Speed.** A frame took 10.5 s on average (6.2–21 s). The desktop took 15–21 s for the same frames in pass 5, so the pods were 1.5–2× faster; no first-frame kernel penalty showed.
- **The bottleneck was the upload.** Six jobs shared homebox's uplink at 0.6–0.8 MB/s each, about 4–5 minutes per job, which is about as long as the renders.
- **Checks.**
  - `final_check.py` on all 329 frames: none missing or black, all 1920×1080, no level jumps.
  - The pod seams (175/176, 237/238, 268/269, 299/300) and the old desktop seams don't pop. The only flags are the cuts.
  - Its four firefly candidates are not fireflies: highlight edges on the first frame after a cut, seam dashes in motion, and two stars, which are at the same place and brightness in the desktop frames.
  - The twist check over the final passes (the table under "Her legs and the spin").
- **Look match** (`sight_pass6_cloud_match.png`).
  - Cloud and desktop renders of the same frames agree to 62–68 dB PSNR in the top half of the reveal's first frames; only the legs changed below. The reveal's mean RGB is within 0.04 of the desktop's.
  - The palm shot's mean is 1.6 higher, and the claw shot's 1.0 higher. Her thighs' lit seams (and the mech's legs) now face the cameras.
  - Across the 144/145 cut (desktop glow into cloud reveal) nothing jumps beyond the cut itself.
- **Encode.** The local encode takes about 35 s for both copies. In both MP4s, the frames pulled at 1, 144, 145, 221, 227, 300 and 329 match their pass 6 sources (mean difference 0.5–1.8). They differ more from the previous frames and from pass 5.

The deliverables are in `/home/james/gwrev-render/sight/delivered/`: `sight_final_review_1080p.mp4` (1920×1080, 329 frames, 24 fps, 13.7 s with the sound bed), `sight_final_share_720p.mp4` (1280×720, the same), `sight_final_contact.png` and `sight_final_cuts.jpg` (the frames either side of every cut). The frames are in `/home/james/gwrev-render/sight/final/frames/`. They were re-delivered after pass 6; pass 5's copies are in `/home/james/gwrev-render/sight/p6/delivered_pass5/`.
