# Duelist — 3D Design Direction Proposal v2: the Hollow

Proposed 2026-12-08. Built as v1 the same night (`art/source/blender/duelist_model_v1.py`, review sheets in `art/review/duelist_model_v1/`) with the recommended answers to the open questions: claws only, two matching ragged wings, mostly organic with the one relic pauldron, a hinged jaw that gapes on the pounce, a bare crest, a Pressure Dash that reads as pure movement and one slow wingbeat in the glide. The display name is unchanged ("Duelist") until James chooses. Not yet built: the chain-driven sinew heat, the ash particle field and the Hollow's own cue types (`kindle`, `rake`, `catch` and the rest); v1 reuses Vanguard's cue types. It replaces v1 ("Swallowtail Fencer"), which James rejected as too generic, and expands the Hollow pitch he approved the same day. Nothing has been modelled yet. Once approved, this becomes the identity source of truth for the rigged Duelist, as `art/reference/vanguard/README.md` is for Vanguard. House style follows Vanguard's "Design amendments v2": cel shading with ink outlines, always airborne, effects as a visual language rather than UI shapes.

References (from James's concept document; see `art/reference/concept/README.md`):

- `art/reference/concept/mech-hollow-skull-biomech.jpg`: the primary reference. Skull helm, sinew-banded body with a red-hot chest, long clawed arms, ragged bat wings, one heavy pauldron, rust and bone.
- `art/reference/concept/mech-violet-biomech-energy-talon.jpg`: the forearm energy talon option, hooked claws, wing-wrist hooks, taloned feet.
- `art/reference/concept/mech-vanguard-early-blue-lancer.jpg`: what to stay away from. Horned helm, lens eyes, smooth cellular plate, angular plate wing, held lance.

Only the clawed hand and the hot red accent survive from the 2D alpha (`art/source/generated/duelist/duelist-concept-sheet-v2.png`, never approved).

## Concept and role

Duelist is a **Hollow**: something that came back out of the Gravity Well. The concept document names Hollows ("the void within the Gravity Well; cold and unforgiving"), and some houses believe those cast into the Well still live on. Vanguard is a knight of a Great House, with polished plate, a crest, a lance and honour. The Hollow is what the Rite of Descent throws back. That makes "pressure chase" a character trait: it hunts, and once it has hold of you it doesn't let go.

The mechanics are unchanged. It accelerates and boosts 14% faster (Vanguard is 5–8% slower), with a 5-frame launch startup (Vanguard 7), a 9-frame parry (Vanguard 14), less fuel (0.96 against 1.1) and a 1.14 launch chain bonus (Vanguard 1), so each chained launch adds about a third of its base launch power. Its launch break takes 28 frames to recover (Vanguard 18) and keeps twice the velocity. The Pressure Dash only moves it: it has no hitbox and travels at 62 units/s towards the opponent unless steered.

**Vanguard draws clean lines of light; the Hollow leaves scratches, smoke and ash. Vanguard gets bigger when it moves (the wing spreads); the Hollow folds small to travel and opens wide only to brake or strike.**

| | Vanguard (approved) | Duelist: the Hollow (proposed) |
|---|---|---|
| Build | heavy, broad, upright | hunched, deep ribcage, long arms, thin trailing legs |
| Small-size silhouette | tall slab: wing on the far shoulder, lance as a long diagonal | hook: skull leading, wing hooks above the shoulders, claws hanging low, ragged hem behind |
| Surface | large, smooth navy plates | rust, bone and sinew bands; one relic pauldron |
| Mobility feature | one segmented plate wing: glides, wraps, walls | two ragged membrane wings: cloak, snap shut, flare |
| Weapon and verb | long held lance; thrusts | claws; rakes and pounces |
| Guard | wing wraps the arm; hex shield | crossed claws, wings flared; ember ring |
| Eyes | wide, bulging amber lenses | empty sockets, ember pinpoints |
| Accent | golden amber | ember red-orange |

## Design rules (proposed)

- **Always airborne**, as for Vanguard.
- **Body:** Vanguard's 1.9 m bind height, so the runtime scale and 1.0 m aim pivot hold, with every clip hunching it: spine curled, skull carried ahead of and below the chest. The 62° turn leaves the model near profile, so forward offsets show at about 90% and sideways ones at about half; the hunch must drop the skull, not only push it forward. Arms are about 1.25× Vanguard's length (the hanging claws reach the knees, which fits the dunk's longer 8.8 reach against 8.2). Legs are about 0.7× as thick and end in talons, under a narrow pelvis and a deep ribcage. It stays clearly lighter than Vanguard.
- **Surface:** sinew bands over a dark bodysuit, bone plates on the ribs and spine, and rusted iron fused into the forearms and shins: what is left of its armour. One heavy relic pauldron sits on the near (right) shoulder, as in the painting once mirrored, and carries the crest the house palettes paint. Red-hot cracks run between the sinew bands from a burning core in the chest (the painting's red heart).
- **Head and face:** a long, domed skull helm with a hard brow, deep sockets, flat cheekbone planes and a long, narrow jaw. No lenses: each socket is empty, with an ember pinpoint deep inside that flares on every wind-up. Small, it reads as two red points under a pale dome. The skull leads every move and stays locked on the opponent (the existing 50° head turn).
- **Wings:** two ragged membrane wings on the shoulder blades. Each is a bat arm (upper arm, forearm, three long fingers) with a hooked wrist claw, a torn hem and a few holes, placed differently on each wing so mirrored and turned views stay distinct. There are three states, none of them Vanguard's glide or wall:
  - **Folded** (neutral): wrapped round the shoulders and hanging down the back like a ragged cloak, the wrist hooks standing above the shoulders either side of the skull and the hem trailing past the knees. The near wing hangs behind the near arm, never over it, so the claws stay readable.
  - **Snapped shut** (darting in): clamped to the back in 2–3 frames, making the body a spike behind the skull.
  - **Flared** (braking, pouncing, parrying): thrown wide like a bat, fingers spread and membranes taut; the biggest shape it makes. A sideways spread shows at half span in the 62° turn, so flares raise the wings high and sweep them back.
- **Weapon:** the hands, each with four long claws of bone-tipped iron. Launch is a rising one-handed rake; dunk is a wings-folded dive with both claws. The violet bio-mech's forearm talon is an option (see alternatives). No grab poses: the simulation has no grab contact for one to imply.

## Match actions

Simulation frames are at 60 Hz (startup / active / recovery).

| Action | Hollow | Difference from Vanguard and pipeline needs |
|---|---|---|
| Idle (also plays in ordinary travel) | Hunched hover in the cloak fold, hem stirring, skull low and locked on, ribs heaving on a 1.5 s breath. The right claw hangs low and slightly cocked; fingers flex. No twitch big enough to read as a wind-up. | Held close to the rake's start pose, because a 5-frame startup barely outlasts the 0.04 s attack blend. |
| Glide (workshop only for now) | Wings flared and cupped, membranes billowing, legs trailing, one slow heavy beat per loop. | Vanguard glides flat and never flaps. Open question. |
| Boost | Wings snap shut, claws swept back along the flanks, legs together. Vents along the spine between the wing roots spit embers and ash; cinder streaks trail from the talons. | Reuses `boost` and `trail`. `fx_back` becomes the spine vents; foot anchors move to the talons. |
| Launch (5 / 3 / 26–38; Vanguard 7 / 3 / 28–40) | Pinpoints flare (`kindle`), the right claw drops low behind the hip with the fingers splayed, then rakes up and forward through the target, leaving four ember scratches in the air (`rake`). Recovery closes the claw and turns the body after the launched opponent, wings half open: the chase starts in the recovery pose. | An arc, not a thrust. New `kindle` and `rake` cues. Aim needs the rake's direction of travel, not a weapon axis (see build notes). |
| Dunk (26 / 4 / 22–58, pursues during startup; Vanguard 31 / 4 / 24–62) | A pounce: the wings flare to brake and lift it over the target (`kindle`, jaw parting), then snap shut as it dives with both claws driven down together, the two sets of scratches crossing. On a whiff the wings fling open late and it tumbles out of the dive. | Vanguard lifts on the wing and stabs. The fold is the last tell before the active frames. Pursuit is slower and tracks less (64 and 0.16 against 70 and 0.24), so the pounce commits to a line. A landed dunk ends the launch chain: vent all the heat in one burst. Reuses `charge`; `rake` on both hands; `cinder` behind the dive. |
| Parry (9 / 15; Vanguard 14 / 11) | Claws snap up crossed in front of the skull while the wings flare wide behind, a threat display, and a ragged ember ring flashes across the claws. On a catch, sparks drag along the claws, ash bursts and the pinpoints flare. The long recovery lowers the arms slowly. | Vanguard wraps and shields; the Hollow opens up. No hex cells: new `catch` cue and a ring field shape. |
| Pressure Dash (3 / 4 / 14) | Head down, claws back, wings snap shut, then a straight dart with a smoky streak behind. To brake, the wings flare like airbrakes, ash is thrown forward off the membranes and the claws open towards the opponent without striking. A brief `exposed` at the end shows the punish window. | Must not look like an attack: no rake and no embers ahead of the skull while dashing. New `dash` and `brake` cues. Needs full aim along its line (neutral roll stops at 45°). |
| Launch break (28 recovery, keeps 36% velocity; Vanguard 18, 18%) | Heat blows out of every crack (`shatter` in ash and embers), then a flat spin with the wings flared, sliding away, then a long stagger with the cracks cooled grey. | Vanguard stops; the Hollow slides. Longer `exposed`. |
| Helpless, dunked, recover | Limp tumble with the wings trailing like torn rags and the arms whipping; curled slam; then the wings crack open (`unfurl` as a ring of ash), the pinpoints relight and a half flip rights it. | As Vanguard, with anchors for both wings. Helpless lasts 8% longer than baseline (Vanguard 8% shorter), so the loop must not show a seam. |

## Effects language and accent

- **Accent: ember red-orange** (`#ff4a1c` cracks, `#ff6b2e` pinpoints, `#c41e0a` halo). The hot end runs to a white core with a red halo and never passes through yellow, which is Vanguard's golden amber (`#ffb020`).
- **Sinew heat (the chase made visible):** driven by the Hollow's launch chain, which the simulation already counts per attacker (`chain`, +1 per landed launch, each step adding launch power), so the heat tracks real danger. At no chain only the chest core glows. Each launch spreads the glow further along the cracks (chest, then arms and spine, then legs and wing veins) and hotter (dull red, orange, white core); at three or more the membrane veins light and embers shed constantly. It cools across the 1.25 s chain window and dumps at once when the chain resets: a landed dunk, a launch break, a clash, being parried, or the window lapsing.
- **Ash:** a second particle field with normal blending (`#3b3431`) that drifts and lingers. The current sparks are additive and can't draw dark smoke.
- **Exposed:** the Hollow goes cold. Cracks dull to grey-red, pinpoints shrink, and ash falls where embers would.
- **Shared with Vanguard, recoloured:** impact shockwaves, `shatter`, `slam`, `tumble`, `boost`, `trail`, hit-stop and outcome cues.
- **The Hollow's own:** `kindle` (pinpoints flare and spit sparks; the wind-up tell for launch, dunk and the dash brake); `rake` (four parallel ember ribbons between the outer claw tips, cooling to ash, replacing the lance streak); `catch` (the parry's ragged ember ring); `dash` (a body-width smoky streak); `brake` (ash thrown forward off the membranes, sparks off the wing hooks); `cinder` (replaces the comet: a smoky, ember-flecked streak that drifts instead of drawing a clean line); and wing-hook trails in place of the wing trail.

| Palette | Bone / rust / sinew | Ember / halo | Crest | Note |
|---|---|---|---|---|
| Hollow | `#cbb894` / `#7a3418` / `#2e110d` | `#ff4a1c` / `#c41e0a` | scraped bare | default |
| Drakos | `#8c8378` / `#2a2624` / `#3d0d12` | crimson `#ff2a3a` / `#8a0a1e` | red | darkest |
| Asterion | `#9fb0a4` / `#1f3a30` / `#1a0f2a` | violet `#b06bff` / `#5a1fd0` | violet | after the violet bio-mech; check against the Well's purple |
| Solmir | `#ece6d8` / `#7d828c` / `#26262c` | white `#fff4ec` / red `#ff3a20` | white | lightest against the dark Well |
| Valenholm | `#b8b2a2` / `#3f6b5a` / `#10201b` | acid green `#a8ff3a` / `#3fa010` | verdigris | |
| Void Cold | `#d8e6f0` / `#2c3a52` / `#0e1420` | cold cyan `#6fe8ff` / `#2a7bff` | none | the Well's cold: the ember has gone out |

Membrane is the rust colour darkened by about 40%, back-lit by the ember. The concept document gives house accents as reds, golds and purples without assigning them, so these assignments are proposals; gold is left out because it is Vanguard's. Six palettes match Vanguard's count. Check Vanguard's Crimson Oath (dark red armour) against the default Hollow side by side.

## Build notes

- **Source:** `art/source/blender/duelist_model_v1.py`, with Vanguard's flags (`--style`, `--check`, `--export-glb`) and a matching review script. It writes `apps/game-web/src/view/fighter3d/generated/duelist-v1.glb` and `.fx.json`, and review output to `art/review/duelist_model_v1/`; clips and materials export as `DU_<name>`. First move the shared toon materials, outlines, lofts and plates, springs, baking, clipping check and GLB export out of `vanguard_model_v2.py` into a common module, then confirm Vanguard's output is unchanged.
- **Construction:** as Vanguard, a continuous weighted bodysuit carrying rigid parts, but organic ones, all kept in the script. Sinew bands are lofted ribbons swept along curves over the bodysuit (the loft helpers exist); ribs, spine and skull planes are plates and sculpted spheres like Vanguard's helmet; cracks are geometry gaps between bands with a glow strip underneath, not texture.
- **Rig (about 59 bones; Vanguard 30):** Vanguard's 20 body bones and joint names, so look-at, springs and runtime lookups carry over, plus `jaw`. Four two-bone claws per hand (16), keyed and off the springs so rakes land on the active frames, with a small stagger across the four for a ripple. Per wing, `wing_root`, `wing_arm`, `wing_fore` and three two-bone fingers (18 for both). IK pairs on both arms (`hand_ik`, `elbow_pole`), so rakes and the two-claw pounce are keyed as claw-tip paths.
- **Springs (Hz / damping):** body as Vanguard, but neck and head stiffer (about 4.0 / 0.7 and 3.6 / 0.65) so the skull leads instead of bobbing behind. Wing root 4.0 / 0.65; wing arm 3.2 / 0.7, damped hard like Vanguard's `wing_1` so overshoot never swings through the pauldron or skull; forearm 2.6 / 0.5; finger bases 2.0 / 0.38; finger tips 1.4 / 0.26, looser than Vanguard's feathers (1.5–1.7 / 0.3) so the hem whips. Snap-shut, flare and fold clips raise `snap` so they land on time.
- **Materials:** Vanguard's ten roles, reused: `armor` bone, `armor_dark` rust, `undersuit` sinew, `steel` / `steel_dark` claws and blackened iron, `trim` crest paint, `glow` cracks, `eye` pinpoints, `energy` / `energy_halo` ember core and halo (and the talon, if chosen). One new role, `membrane`.
- **Membranes:** thin closed solids (about 5 mm, thicker along the finger bones), not single planes, because the toon shader draws front faces and the inverted-hull outline needs volume. Tears and holes are cut in the geometry, not alpha, which would leave the outline shell whole. Outline width drops on the membrane (a per-vertex width baked in Blender) so edge-on folds don't become ink blobs. A warm back-light term, with the veins taking the heat.
- **Anchors:** keep `fx_chest` (heart), `fx_back` (spine vents), `fx_eye_l` / `fx_eye_r` (pinpoints) and `fx_foot_l` / `fx_foot_r` (talons), so the existing eye, seam and foot-trail code works. Replace `fx_lance_tip` / `fx_lance_butt` with `fx_claw_r_a` / `fx_claw_r_b` (outer claw tips; the rake draws its ribbons between them) and `fx_wrist_r`, mirrored for the left hand. Replace `fx_wing_tip` / `fx_wing_mid` / `fx_wing_root` with `fx_wing_hook_l/r`, `fx_wing_tip_l/r` and `fx_wing_mid_l/r`.
- **Risky parts:**
  - Sinew is more sculpting than plate, and cel shading won't carry the painting's mottled texture. The read must come from big shapes (rib plates with dark gaps, hard-edged sinew bands, skull planes, the crack pattern), reviewed at the far camera (up to 1.7× view scale) before detailing.
  - Membranes and finger bones: fingers at least twice the outline width; check the cloak fold, where membrane stacks on membrane.
  - Clipping: add membrane × membrane, wing × head, wing × pauldron, wing × leg, claw × leg and claw × head to `--check`. The long claws pass close to the thighs in the hunch.
  - The hunch puts the skull well ahead of the aim pivot: review rolled poses at both facings.
  - Size: no triangle or GLB budget for now (James, 2026-12-08: quality first, optimise later). Record both in the metrics, as Vanguard does (currently about 78k triangles and a 3.3 MB GLB), so the cost stays visible.
- **Runtime work** (listed for cost only; not part of this proposal):
  - `clipMapping.ts` hard-wires `VANGUARD_SEGMENTS` and a Bastion-only branch, so a Duelist parry straight after a dash would play Bastion guard frames. The dash has startup, active and recovery but no guard.
  - `measureThrusts` aims along `fx_lance_tip` − `fx_lance_butt`, and only for clips with a `thrust` cue. A rake moves across its claws: bake an aim angle per attack clip into the FX JSON (recommended; Blender can measure the claw path exactly) or measure claw travel at impact.
  - `fighterFx.ts` hard-codes the lance and wing anchors and has only additive particles. It needs per-character anchors, the ash field, the new cues and the heat input.
  - Heat: `chain` and `chainTimer` exist on the simulation player but not on `PlayerRenderSnapshot`; expose them (presentation only).
  - `toonMaterials.ts` fixes ten roles with a `VG_` prefix and one outline width per fighter: add `membrane`, a heat threshold uniform and per-vertex outline width. Skinning uses a `mat4` uniform array, and about 59 bones is roughly 240 vertex uniform vectors, near WebGL2's guaranteed 256. If low-end devices fail, drop control bones from the skin or move bones to a texture.
  - `palettes.ts` has only Vanguard's set, `FIGHTER_PALETTE_LABELS` is one list for every character, and `resolveSeatPalette` moves P2 to the next palette even in cross-character matches.
  - `MODEL_URLS`, `RIGGED_FIGHTER_IDS` and the workshop (which loads only `vanguard` and strips `VG_`) need Duelist entries.
  - A new display name is one field (`displayName` in `duelist.character.package.json`); nothing else in the app hard-codes "Duelist".
  - New effects stay in the lazy fighter3d chunk: initial JS is about 1.4 KB under its limit, and any three class not already in use lands in the always-loaded three chunk. Build ash from the existing `Points` and `ShaderMaterial`; blending modes are constants, not classes.

## Alternatives for open choices

- **Weapon: claws (recommended), a forearm talon, or both.** Claws give chainable rakes, a two-handed pounce and a read no other fighter has. The violet bio-mech's talon reads at a distance, but it pulls towards Vanguard's clean energy and back towards v1's forearm blade. A middle way: claws only, with the tips burning white like a talon at a chain of three or more, as part of the heat build-up.
- **Wings: two matching ragged wings (recommended), an uneven pair, or four.** Two keeps the rig mirrored and the cloak, dart and flare clear. An uneven pair (one torn short) adds character but breaks the mirror when the runtime turns the fighter. Four read as the insect key art (`art/reference/concept/key-art-insect-lancer.jpg`).
- **Monstrous versus mechanical: mostly organic with relic iron (recommended).** Sinew and bone with rusted iron fused in and the one pauldron reads as a knight the Well has remade. More mechanical (plates, vents, pistons, like the violet bio-mech) reads as a mech but sits closer to Vanguard. Fully organic loses the knight and the crest the house palettes need. The jaw is the main dial: fixed, it is a mask; opening on the pounce, it is a creature.
- **Heat build-up: cracks spreading outward (recommended), brightness only, or particles only.** A per-vertex heat order baked in Blender (distance along the sinew from the chest) and one threshold uniform let the glow creep outward with each launch. A change of shape reads at small sizes and through cel bands, for one uniform; add a modest rise in ember rate on top. Brightness alone is cheapest but hard to read on a two-step cel ramp at the far camera. Particles alone add noise and depend on effect quality settings.
- **Display name (internal id stays `duelist`):** Hollow (recommended: the concept document's own word, and a one-word role noun like Vanguard); Revenant (clear but generic); Cinder (ties to the effects, loses the lore); Castaway (the Rite's own verb, "cast into the Well").

## Questions for James

1. Which display name: Hollow, Revenant, Cinder or Castaway?
2. Claws only, or the forearm talon too (always, or only at peak heat)?
3. Is the Hollow nameless, or one fallen knight, such as House Solmir's Astral Lancer, which the concept document paired with the Speedster role? That decides whether the default crest is bare or Solmir's.
4. Keep the painting's single relic pauldron?
5. A hinged jaw that gapes on the pounce, or a fixed skull mask?
6. Glide (workshop only): one heavy wingbeat per loop, or no flapping, as for Vanguard?
7. Should the Pressure Dash keep reading as pure movement (recommended) rather than a strike?
8. Can the Duelist build move shared helpers out of the Vanguard Blender script into a common module and make the 3D runtime per-character?
