# The Abyssal (third fighter): design and technical spec

James chose concept **Abyssal B** on 2026-12-08 from the third-fighter sheet (`art/reference/concept/third_fighter/`). His words: "Let's go with abyssal b, proceed to modelling and animating, it will be a challenge." Its music is the battle theme (`battle_theme_v2`).

![Concept](concept-abyssal-b.jpg)

"The Abyssal" is a working name; the final display name, house and pilot are James's call. The kit below is a set of defaults chosen so animation can start, and James can change any of it.

## Identity

- **Role: Grappler.** The concept doc's Grappler slot is House Drakos's "Warforged". It's the third point of the roster triangle: it beats Vanguard's guard and gets run down by the Hollow's pressure.
- **What it is:** an armoured cephalopod war-machine that hunts mantle-first like a living torpedo, and the least humanoid fighter in the game.
- **Silhouette** (it must read at the far game camera):
  1. a long **arrowhead mantle**, crest-engraved plate, with **two swept fins** near the point;
  2. a **cluster of glowing sea-green eyes** where the mantle meets the arm crown;
  3. **two long whip arms** ending in **barbed hook-clubs**, its weapons;
  4. **six shorter armoured tentacles** trailing behind;
  5. **three jet nozzles** round the crown (one large and central, two smaller on the flanks) that fire bright teal plumes.
- **Palette:** gunmetal and blackened steel plate, dark segmented tentacle sleeves, and sea-green or bioluminescent teal glow (eyes, nozzles, the seams between plates). Etched crest lines on the mantle. Keep the teal clearly unlike Vanguard's blue and the Hollow's ember.

## Kit (defaults)

| Move | Name | Animation intent | Gameplay |
|---|---|---|---|
| Launch | **Lash** | Both whip arms coil back, then crack forward, the clubs whipping through a wide arc | Reach about 3.6 (between Vanguard's 4.0 and the Hollow's 2.8); about 7 frames of startup |
| Dunk | **Embrace** | It lunges and wraps the short tentacles round the target, mantle driving down toward the Well, then lets go | Standard dunk |
| Special | **Abyssal Reel** | The arms rear back (a telegraph of about 12 frames), shoot forward to their full length, catch and reel the target in | A ranged grab: catches at about 14 units and yanks the target to its front, stunned. It **can't be parried or guarded**, which is the answer to the Bastion. Long whiff recovery. This needs a new sim behaviour (pull plus stun), built in integration. |
| Parry | **Ink Shroud** | The tentacles snap shut round the eyes into a closed bud, with a void-ink flash | Standard parry |
| Break | **Jet Burst** | All three jets fire at once and the tentacles flare open | Standard break |
| Movement | **Pulse jets** | The tentacles trail in a streamline; the boost is a hard jet pulse | Slower acceleration, strong boost bursts |

## Runtime contract (do not break)

The 3D runtime (`apps/game-web/src/view/fighter3d/`) loads a skinned GLB with baked actions and `fx_*` anchors.

- **Match the existing fighters' conventions exactly.** Read `vanguard_model_v2.py`, `duelist_model_v1.py`, `gw_rig_common.py` and `art/reference/duelist/README.md`. Keep:
  - world orientation, front and up axes;
  - unit scale, a `root` control bone and the exporter;
  - the clip naming scheme (here `AB_<clip>`);
  - the 24 fps clips and the `fx.json` cue file.
- **Size:** match the Hollow's overall presence (its 1.9 m bind-height scale) by bounding volume, with the 1.0 m aim pivot near the eye cluster. It may be longer along the mantle axis, but no taller than about 1.2× the Hollow, and it must sit inside the same gameplay circle at the game camera.
- **Bones:**
  - `root`;
  - `body` at the eye cluster;
  - `mantle_1`–`mantle_3`, a chain toward the arrowhead tip;
  - `fin.L` and `fin.R`;
  - `eyes`, for look-at;
  - `whip.L_1`–`whip.L_8` and `whip.R_1`–`whip.R_8`, ending in `club.L` and `club.R`;
  - `tentacle_1`–`tentacle_6`, each a chain of 4–5 bones (`tentacle_3_2` and so on);
  - `jet.C`, `jet.L` and `jet.R`.
  - Run the tentacle and whip chains through the damped springs for follow-through, with stiffer springs near the root.
- **FX anchors:** the runtime's effects look these up by name, so map them onto the squid.

| Anchor | On the Abyssal |
|---|---|
| `fx_lance_tip` | Right club tip |
| `fx_lance_butt` | Right whip root |
| `fx_chest` | Eye-cluster core glow |
| `fx_back` | Central jet nozzle |
| `fx_foot_l`, `fx_foot_r` | Left and right flank jets |
| `fx_wing_tip`, `fx_wing_mid` | Right fin tip and middle |
| `fx_eye_l`, `fx_eye_r` | Two eyes in the cluster |

- **Budget:** at most about 16,000 triangles (the shared asset budget counts every fighter). No textures; cel materials and ink outlines as on the other fighters.
- **Integration owns the rest:** per-character runtime bone lists (idle drift, sway, look, well lean), clip segments in `clipMapping.ts`, the character package, the Reel sim behaviour, AI and sound. The modelling pass only has to deliver the clips and report their frame ranges.

## Clips (prefix `AB_`, 24 fps; report the final frame ranges)

| Clip | Frames (target) | Notes |
|---|---|---|
| `idle` | 48, loop | Hovering, mantle angled up toward the opponent, tentacles slowly undulating, eyes pulsing. A coiled, predatory readiness, not limp. |
| `boost` | 24, loop | Mantle-first dart, tentacles streamlined behind, jets firing hard |
| `move_forward`, `move_back`, `move_up`, `move_down` | 24 each, loop | Directional swimming: strokes of the tentacle crown plus jet pulses, with the body leaning into the direction |
| `launch` | about 36: startup 3–8, active 8–12, recovery 12–32 | The Lash |
| `dunk` | about 48: startup 2–18, active 18–22, recovery 22–48 | The Embrace |
| `reel` | about 48: startup 1–13, active 13–19, recovery 19–48 | The Abyssal Reel: arms shoot to full length, then reel in |
| `parry` | about 28: active 1–12, hold 12–26 | Ink Shroud bud |
| `break` | 14 | Jet Burst |
| `helpless` | 48, loop | Tumbling with its tentacles flung loose |
| `dunked` | 17 | Spun and driven downward |
| `recover` | 18 | The jets fire and it rights itself into the idle |
| `tentacle_cycle` | Review only | A slow full flex of every chain, to check the skinning |

## Review deliverables

- **Model:**
  - stills beside the concept (the game camera plus front and three-quarter views, in the toon style);
  - a silhouette check at the far game camera;
  - a size comparison beside Vanguard and the Hollow.
- **Clips:** a contact strip and a GIF per clip, the clipping-check report, and the exported GLB and `fx.json` under `apps/game-web/src/view/fighter3d/generated/abyssal-v1.*`.
