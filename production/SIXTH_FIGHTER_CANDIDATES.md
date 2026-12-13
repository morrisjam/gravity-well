# Fighter six · Lacuna

**Approved direction · 13 December 2026.** Lacuna is the sixth fighter in development. Her story turns on the nineteen missing seconds, and Tripline is her signature move. The Envoy remains an alternate concept. The first release candidate keeps its five fighters.

**The timing decision.** Lacuna can make the Hollow cut boost just before contact. If she predicts the brake, she can meet it with a launch. Mistime that launch and the Hollow can coast through and parry. [Playtest instructions](../apps/game-web/src/dev/tripline/README.md)

| Candidate | What the player does | What the opponent reads | Main risk |
|---|---|---|---|
| **Lacuna** · trap specialist | Set a short tripline, drift off its axis and bait pursuit. | Keep boosting, coast through or take a different route. | Both players wait for the line to expire. |
| **The Envoy** · teleporter | Tap Special to mark your position. Release and tap again within two seconds to return after a visible windup. Taking a hit cancels the mark. | Chase the pilot or cover the marked return point. | A safe retreat after every miss rewards running away. Require normal recovery before recall. |

[Void Seer](../apps/game-web/content/characters/void_seer/void_seer.character.package.json) already vanishes for eight frames and reappears behind a nearby target. The Envoy’s fixed return point gives a second teleporter a distinct weakness. Lacuna fills the [Warden control role](FIRST_CHARACTER_KIT_TARGETS.md) and changes how every fighter approaches.

## Lacuna

*luh-KOO-nuh*

Every House keeps a copy of the Rite. She signs the last page before the victors can go home.

The night the Hollow returned, nineteen seconds went missing from all four copies. She knows the signature at the bottom is hers. She remembers refusing to sign.

She enters the Rite to see the record made from inside the Well. When she speaks, let her be very precise about the one detail her opponent got wrong.

Two blunt measuring arms rise from the mech’s shoulders like an open pair of calipers. They snap shut on deployment. Keep the torso dark under broad ivory plates that catch the arena light. The open silhouette should survive at match distance.

> **Carillon** — “I rang for every one of them.”
>
> **Lacuna** — “Once more than I wrote down.”

> **Lacuna** — “There’s a gap where you should be.”
>
> **The Hollow** — “…where you should be.”

### Tripline · first playable test

Keep the defender's ability to attack and parry after a catch. Fuel cost, distances and frame counts below are playtest values. In the first drill the opponent deliberately gives Lacuna room to practise a launch. Use local versus to judge the timing against a player who can fight back.

1. **Plant.** Tap Special (P1 R, Xbox X, PlayStation Square). Spend 8 fuel. Fix a 16-unit line across the approach, centred 12 units toward the opponent. A hit during the 10-frame windup cancels it.
2. **Arm.** Two dark brackets appear immediately. After deployment they close for 18 frames, then a white bar lights with a double click. At 60 Hz this gives almost half a second’s warning. Allow 90 live frames, 16 recovery frames and a 150-frame cooldown from deployment. One line per pilot.
3. **Catch.** When the opponent’s centre crosses the armed line under ordinary boost, the line snaps. Cut velocity to a quarter, end that boost and lock ordinary boost for 12 frames. Keep steering, attacks and defence available. No stun or fuel damage.
4. **Beat it.** Release boost before crossing. Coasting, walking and super boosting through consume the line harmlessly. Carillon can fire over it. The Abyssal can Reel Lacuna across it. Seer can step past it. Vigil can parry the follow-up. The guard diamond always draws above the line.

**On empty.** An existing line survives fuel depletion. Planting a new one still costs 8. Even an empty opponent can coast through. Clear both lines and pending placements on a landed launch or dunk, before checking crossings. Disable planting during either fighter’s helplessness, dunk recovery or launch break. Normal dunk rules decide the round.

**At the rim and in mirrors.** Clip the line to the arena disc. Reject a placement shorter than half its length before charging fuel. Use one notch on P1’s brackets and two on P2’s alongside team colours. Each line only affects its opponent. Resolve simultaneous crossings from the same pre-effect state. Test movement before boundary relocation so a wrap never traces a chord across the Well. Exclude teleports, forced pulls and separation resets.

## Greybox before art or recording

Use a spare rig and two plain bars in an isolated local build. In [long neutral](../apps/game-web/src/sim/balanceScenarios.ts), give the bot two recorded approaches, one boosting through and one releasing just before contact. Repeat with the approaching fighter empty. Use the existing zero-fuel chase scenario separately to check that Tripline cannot interrupt a finish.

| Check | Reject or revise if |
|---|---|
| Show ten short clips at 720p, including mirrors over the brightest part of the Well. | A viewer identifies both owner and armed state in fewer than eight clips. |
| Alternate ten attempts of each approach against the same placement. Repeat at zero fuel. | A clean brake ever triggers the trap, or the caught fighter cannot parry an otherwise legal follow-up. |
| Play ten exchanges each against the Hollow and Carillon. | Either matchup spends five or more exchanges waiting out the full timer without an approach or attack. |
| Replay mirrored crossings, rim wraps, launch breaks and Void Steps with delayed inputs. | A crossing fires twice, a discontinuity triggers it, or restored checksums diverge from the on-time run. |

For rollback, track owner, endpoints, arming tick and expiry in [simulation state](../apps/game-web/src/sim/types.ts) from the press. Include them in [snapshots](../apps/game-web/src/sim/sim.ts) and [checksums](../apps/game-web/src/sim/checksum.ts). Keep the prototype outside the shipped [registry](../apps/game-web/src/sim/characters.ts). Its fingerprint covers move rules, including placeholder kits used in replay fixtures.
