# The purple cyclops (working name "Void Seer"): design proposal v0

Status: a proposal, 2026-12-09. The name, house and pilot are James's to decide.

## James's direction (2026-12-09)

- "Let's keep to A, but more slender, with a hint of C's insect-lizardness. Assassin for sure."
- Base: concept take A (`art/reference/concept/void_seer/seer_a.png`), a fin-vane knight with one violet eye and a forearm talon.
- Accent: take C (`seer_c.png`, the mantis). Only a hint of it: a slightly reptilian snout, chitin scales on the forearms and shins, digitigrade legs, and a thin barbed tail.
- Role: assassin. It is the Rite's opponent for Vanguard in the opening.

## Identity

- **Look:** a whip-thin, dark bottle-green knight with violet energy seams. A narrow crested helm with one great violet eye, and a violet talon-blade on the right forearm. Two pairs of long, narrow, translucent violet fin-vanes in place of the bat wings, so it no longer echoes the Hollow. A violet chest core.
- **Silhouette at game size:** a thin vertical body, the fins fanned behind, the talon as a bright diagonal line. It must read apart from the Hollow's broad wings and skull.
- **How it differs from the Hollow:** the Hollow is a pressure chaser that stays on you. The Seer gets in, kills and gets out. It's fragile, mobile and explosive, and wins by punishing mistakes from odd angles, not by smothering.

## Kit (defaults to tune)

| Move | Name | Animation | Gameplay |
|---|---|---|---|
| Launch | **Talon Lunge** | A coiled, low stance that uncoils into a straight, fast talon thrust, the body following the blade | Long, thin reach (about 3.4) with the fastest startup in the cast (about 6 frames) and short recovery, but low launch strength |
| Dunk | **Execution** | It drops onto the target, pins it with the talon and drives it down toward the Well | Standard dunk, with a slightly smaller active box |
| Special | **Void Step** | The eye flares, the body smears into a violet afterimage and reappears behind the opponent, talon drawn | A short-range teleport to a point behind the target (within about 10 units), with a clear tell of about 10 frames and a punishable landing if the follow-up whiffs. This is new sim behaviour, as the Reel was for the Abyssal. |
| Parry | **Fin Veil** | The fin-vanes snap shut round the body like a cloak, with a violet flash | Standard parry |
| Break | **Tail Lash** | The barbed tail whips in a full circle and the fins flare | Standard break |
| Movement | **Fin glide** | The fins trail flat and sharp, and the body stays low and horizontal | The fastest air acceleration and turn rate, but it's light: knocked further, and its break meter fills faster (a glass cannon) |

## Open for James

- The name: "Void Seer" came from the concept doc's zoner, which may now be the bell.
- The house: the doc gives zoners to Asterion.
- The pilot: the green sketch pilot from the concept doc is unassigned.
- The palette names.
- Whether Void Step should cost fuel.

## Next steps

1. Lock the refined concept.
2. Build the rigged Blender model, as the Abyssal was: `art/source/blender/void_seer_model_v1.py`, the shared rig machinery, clips prefixed `VS_`, and fx anchors mapped to the runtime.
3. Integrate it: sim kit, AI, palettes, portraits and sounds.
4. Swap it into the opening's Rite in place of the placeholder.
