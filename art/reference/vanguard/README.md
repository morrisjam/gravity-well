# Vanguard — Canonical Design Reference v1

Approved by James, 2026-08-04. This sheet is the identity source of truth for all Vanguard art.

## Design rules

- Single angular wing-shield with bold orange trim, mounted on HIS LEFT shoulder only — the unarmed side.
  The wing folds down over his left forearm when he blocks (parry) and plants as a full wall for the
  bastion special. Never draw it on his right.
- Crackling orange flame-lance carried in his RIGHT hand.
- Navy bio-armor of large smooth plates, minimal interior seams, no muscle striation; two or three
  glowing amber seam slits on chest/thighs only. Finned helmet, pupil-less glowing amber eyes.
- ALWAYS AIRBORNE: there is no floor in Gravity Well. Every pose in every animation state flies —
  no standing, no planted feet, no kneeling, no ground contact, no ground shadow. Legs trail or tuck,
  feet point, the body drifts or tilts. This applies to idle, attacks, guards, recovery — everything.
- Style: hand-drawn 2D action-game art — expressive brush-inked outlines with varying weight, painterly
  two-to-three-step cel shading, visible brush texture. Not vector-clean, not photoreal, not over-detailed:
  shapes must read at small sprite scale.

## Provenance

- Generated with Higgsfield (nano_banana_pro, 2k), job ca07c2b0-7566-42f7-9bb9-bbd7cce2963c.
- Registered as Higgsfield reference Element `vanguard-canon-v1` (f01f1dc8-bdd3-46c8-bf02-acb447f8f92e)
  — reference this element for all future Vanguard generations.
- Derived through four iteration passes from James's original Guyver-lineage mockups.

## Design amendments v2

Approved by James, 2026-12-08, from the rigged Blender model in `art/source/blender/vanguard_model_v2.py` (review renders in `art/review/vanguard_model_v2/`). These override the v1 rules above where they conflict; everything else in v1 still applies, including the left-shoulder wing, right-hand lance and always-airborne rule.

- Wing: a segmented, curved wing of armour plates with orange trim and three primary feathers at the tip. It drapes over the left shoulder like a half cape at rest, swings over the shoulder to wrap the left forearm when guarding, extends forward as a wall, tucks back in a dive and spreads like a bird wing in flight.
- Face: sharper helmet with a hard centre keel, pointed chin and heavy brow. Eyes are wide, bulging, sharp-cornered amber lenses in the Guyver lineage.
- Lance: between physical and energy. A dark haft with glowing conduits, two steel prongs and a flame-shaped energy blade between them; no medieval hand guard.
- Build: heavy. Broad chest and shoulders, thick limbs and visibly more mass than Duelist, with a continuous bodysuit under the armour plates.
- Accent colour: golden amber, matching the lance's energy blade (yellower than v1's orange). This applies to the wing trim, eyes and glow seams. Approved 2026-12-08.
- Rendering style: cel-shaded 3D is being tested in real time (`apps/game-web/character-3d-workshop.html`); painterly 2D sprites versus real-time 3D is not yet decided.
