# The Bell: design proposal v0

Status: a proposal, 2026-12-09. Design only: no game code, images or audio yet. "The Bell" is a working name. The fighter's display name, the pilot's name and her house are James's to decide.

## James's direction (2026-12-09)

- "We need to build the in game bell too": the reliquary bell from the opening becomes a playable fighter.
- **Base:** concept Oracle A (`art/reference/concept/third_fighter/oracle_a.png`) as built for the opening (`art/source/blender/cinematic/opening_bell_model.py`, `README_bell.md`).
- **Accent:** gold only (the eye, the censers, the shards). Violet belongs to the Void Seer.
- **Role:** the concept doc's Zoner ("large head with projectiles"): long range, area control, fragile up close.
- **Pilot:** the young woman from the opening's Bell segment: long blonde hair, white clothes.

## 1. Pitch and role

**A floating cathedral bell that holds you at the end of its gaze. It fires gold shards across the arena and tolls a ring that throws rushers back out to range. Once you're inside the ring, it's in real trouble.**

| Fighter | Plays | Wants to be |
|---|---|---|
| Vanguard | Defensive poke: a 4.0-reach lance, and a Bastion guard that counters | 4–8 units away, behind the guard |
| The Hollow | Pressure chaser: a 5-frame launch and the Pressure Dash | On top of you |
| The Abyssal | Grappler: an unparryable Reel from 14 units | At 10–14 units, then point blank |
| The Void Seer (not integrated) | Assassin: Void Step teleports it behind you | Gone, then behind you |
| **The Bell** | **Zoner: projectiles, a radial Toll, slow and heavy** | **20–50 units away, never inside 9** |

It is the only fighter whose special hits at range, and the only one that wins by attrition. Fuel is the Rite's life bar (a dunk at zero fuel ends the round), and today the only fuel damage one fighter can do another is a dunk (a fifth of the tank). The Bell drains the opponent's tank at range, then needs one dunk to finish.

## 2. The kit

Frames are 60 Hz sim frames, written startup / active / recovery. Ranges are in arena units: the arena's radius is 72, and every body is a circle of radius 2.25 today, so bodies touch at 4.5 between centres. "Config" means a value in the character package; "engine" means new sim code.

### Special: Shard (config: `special.projectile.v1`)
- **What:** the leading orbiting shard swings to the front and the eye flares (the tell), then the shard fires, point first.
- **Frames:** 8 / 1 / 10, plus a 30-frame cooldown: about one shard every 0.8 s. Costs 5 fuel.
- **Range:** 84 u/s for 0.9 s (about 75 units), hit radius 1.0. A held boost moves at 72, so you can't outrun a shard head-on. It fires at where the target is as it spawns and doesn't home. `size.range` 64 gives the AI a firing lane of 10–52 units.
- **Hit:** 0.45 s of stun (27 frames) and 10 fuel. The stun is shorter than the Knell's 34-frame startup on purpose, so shards never turn straight into a dunk.
- **Counterplay:** strafe at mid range; parry it (a shard passes through a parry or a guard); close in between shots. A shot costs 5 and a hit deals 10, so it only breaks even at a 50% hit rate: spamming it costs the Bell.

### Launch: Toll (config)
- **What:** the bell rears back on its crown and swings through, and the spine strikes the lip like a clapper. A flat gold shockwave ring bursts out all round. The sim's launch already hits on distance alone, all round the body, so the ring *is* the hitbox; draw its effect at the reach.
- **Frames:** 13 / 4 / 30 on a hit, 46 on a whiff: the cast's slowest (the Hollow's is 5, the others 6–7).
- **Range:** reach 4.6 from the body's edge, the cast's longest (Vanguard's is 4.0), so within 9.1 of its centre. Launch power ×1.12 throws the opponent back out to shard range; chain bonus ×0.85.
- **Counterplay:** a launch that starts inside the ring lands first; parry it; hover at 9–12 units and punish the 46-frame whiff. It's a read, not a reaction: boosting in at 72 u/s covers 15 units during its startup.

### Dunk: Knell (config)
- **What:** it rises, tips mouth-down over the target and drops, swallowing it, then drives it down toward the Well and rights itself. The mouth covers the target only for the active frames, so the victim's own `dunked` and `recover` clips play as normal.
- **Frames:** 34 / 5 / 24 on a hit, 72 on a whiff.
- **Range:** hit range 9.2 between centres, the widest mouth (the others' are 8.2–8.8), but the slowest chase: pursuit 46 (the others' are 58–70), tracking 0.12.
- **Finishing is its hardest job.** A launched fighter staggers for 30 frames once it stops tumbling, less than the Knell's 34-frame startup, so the Bell must start the Knell while the target is still tumbling. That's the zoner's trade; if AI batches show it can't close rounds, the lever is a startup of 30.
- **Counterplay:** break out of the launch before it arrives; parry or guard it.

### Parry: Lidfall (config)
- **What:** the iron lids slam shut over the eye, the bell drops a hand's breadth and rings dull, and a gold ward flares round the whole body.
- **Frames:** 0 / 10 / 15, against the default 0 / 11 / 13: a narrower window and a longer recovery. Counter-stun 45.
- **When cornered, Lidfall into Shard is its answer**, from behaviour the engine already has. A parry stuns the attacker for 45 frames, and the defensive reset pushes the two 26 units apart: shard range. A shard thrown after Lidfall's recovery lands by about frame 25–37, inside the stun.
- **Counterplay:** the Reel ignores parries; bait the lids, then hit during their 15-frame recovery.

### Break: Peal (config)
- **What:** while helpless, it rights itself with a short, high peal and a small gold ring (presentation only: breaks have no hitbox).
- **Frames:** 0 / 1 / 26. It keeps 0.12 of its velocity (the others keep 0.18–0.36): heavy, it stops dead.

### Movement: heavy float (config)
- **What:** it drifts with a slight tilt, censers swinging on their chains and shards orbiting. It boosts crown-first, the mouth trailing gold thrust.
- **Numbers:** the cast's slowest: move acceleration ×0.80, boost ×0.86, super boost ×0.90 with steering ×0.80 (the Abyssal's are ×0.88, ×1.0, ×0.98). Boosting stays free, as for everyone.

### Ideas weighed

| Idea | Verdict |
|---|---|
| A toll that sends out a ring | **Adopted** as the launch (config). |
| Orbiting shards | **Adopted** as the special (config). The model's four shards are its visible magazine, presentation only in v0. |
| Censers as lingering mines | **Not in v0.** It works as config today (a projectile with speed 0 drops at the body's front edge and lingers), but only instead of shards. Having both needs a second special, "special + hold away" (engine, about 1.5 days). That needs no new button, so it maps to any gamepad, Xbox included. |
| An eye beam | **Not in v0.** It needs a new `special.beam.v1` (engine): a telegraphed line along an aim fixed at startup, reusing the Reel's range-and-arc test without the haul. About 1 day of sim work, 0.5 day of AI and 0.5 day of effects. |
| A slow, heavy float | **Adopted** (config). |

### Engine work

1. **Per-character body size (recommended, about 0.5 day with tests).** Every body is a 2.25 circle (`createPlayer` in `sim/sim.ts`). A radius multiplier of 1.15 (2.6) makes the Bell a bigger target for launches and shards, which measure from the body's edge, and lets the model fill its circle. The AI and the separation code already read `player.radius`.
2. **Shards skip a fighter being dunked (needed, about 1 hour).** `updateProjectiles` stuns a recovering fighter and drains its fuel, so a shard already in flight could hit someone climbing out of the Well. The Reel already skips them.
3. **The guard's arc against projectiles (James's call: it changes Vanguard; about 1 hour).** Bastion's 80° arc applies only to launches and dunks. Projectiles check only `parry > 0`, so a raised guard blocks shards from every side.
4. **Heavy is approximate.** The sim has no "knockback taken" stat, and the release from helpless scales with the fighter's own boost speed, so a slow booster tumbles *longer*. `launchDurationTakenMultiplier` 0.88 trims that; a true knockback stat would take about 2 hours.
5. **Later options:** shard ammo (four counted shards, one regrowing every 1.5 s; about 1 day), the censer second special, and the eye beam.

## 3. Stats and feel

| Stat | The Bell | For comparison |
|---|---|---|
| Fuel capacity | ×1.12, the biggest tank (it pays for its shots) | Vanguard ×1.10, the Hollow ×0.96 |
| Move acceleration / boost / super boost | ×0.80 / ×0.86 / ×0.90 | The Abyssal ×0.88 / ×1.0 / ×0.98 |
| Super boost | Start cost 7, 0.055 per unit, steering ×0.80 | Default: 6 and 0.05 |
| Movement fuel | 0.60 a second | Default: 0.65 |
| Launch duration taken | ×0.88 | Vanguard ×0.92 |
| Body radius | 2.6 (engine item 1); otherwise 2.25 | Everyone else: 2.25 |

- **Size:** the model is about 1.3× the Hollow's bounding volume.
- **Up close:** it has the slowest launch and dunk, the longest whiffs (46 and 72 frames), the worst parry, the slowest retreat and the biggest body. Inside 9 units, its only answers are Lidfall reads.

**Matchups.** These are expectations; AI batches will measure them.

- **Against Vanguard: about even.** Bastion blocks shards from every side (engine item 3), but it roots him to 40% movement with no boost, so he can't advance under it: the Bell waits out the 30-frame guard and fires again. Up close his 7-frame lance beats the Toll, but getting there means crossing shard fire on a slow approach.
- **Against the Hollow: the Hollow favoured, about 60/40.** The Pressure Dash closes 14 units in about a quarter of a second, and its 5-frame launch beats anything the Bell has. The Bell lives on Lidfall reads into shards, and Tolls into whiffed dashes (14-frame recovery).
- **Against the Abyssal: the Bell slightly favoured.** Outside 14 units the Reel can't touch it, and a shard that lands during the Reel's 14-frame telegraph cancels it (a stun clears a special in startup). But Lidfall can't stop the Reel: a caught Bell is hauled to 4.4 in front, stunned, and eats the Lash.
- **Against the Void Seer: provisional, since its kit isn't integrated.** Light and fragile, the Seer takes shards and Tolls badly. A Toll read on Void Step's 10-frame tell is active by frame 13, before the lunge from behind can land: the ring covers the back. Outside Void Step's 10 units, the Seer has to cross open ground.

## 4. Look in game

**From the cinematic model to a game rig.** A new script, `art/source/blender/bell_model_v1.py`, built on `gw_rig_common.py` (cel materials, ink outlines, springs, clipping check, glTF export). It reuses the cinematic's profile curves (`outer_r`, `inner_r`), proportions and eye-and-lid design, but not its geometry.

| Part | Cinematic | Game |
|---|---|---|
| Body | A 160-segment lathe, with tracery from a bump image | A 36-segment lathe. The 5 bands and 14 straps become geometry, and the tracery becomes a few ink-lined lancet grooves on the upper band (the game uses no textures). |
| Crown | 12 pinnacles with crockets over an arcaded gallery | 8 spires (4 tall), no crockets, a plain gallery ring |
| Eye | A void eyeball with a gold iris, behind two pivoting lids | The same, in low poly, with the lids on two bones |
| Crest | A crowned shield with the well rings | Kept, extruded flat |
| Underside | 30 cables, a 17-vertebra spine, 3 censers | 4 short cables, an 8-vertebra spine that doubles as the clapper, and 3 censers on two-link chains |
| Shards | 4 gold crystals | 4, each on its own bone |

- **Budget:** about 12–14k triangles (the shared ceiling is about 16k; the Seer is 14.3k and the Abyssal 12.6k) and about 40 bones (the Seer has 51).
- **Bones:** `root`; `body` (the swing pivot at the crown); `eye`, `lid.U`, `lid.D`; `spine_1`–`8`; `cable_1`–`4` (three bones each); `censer.L/C/R`, each on `chain_*_1`–`2`; and `halo`, which spins the orbit, with `shard_1`–`4` under it. Springs run on the spine, cables and chains, stiff at the roots.
- **Scale:** the 1.0 m aim pivot sits at the eye. The body is about 1.5 m tall and 1.6 m across the mouth, the spires reach about 2.3 m, and the spine and censers hang about 0.7 m below the mouth: no taller than about 1.3× the Hollow.
- **Cel shading:** blackened iron in two or three flat steps, pewter straps and rivets in the steel role, ink outlines. Gold emission only on the iris ring, the glow inside the mouth, the censer cores and the shards.
- **Palettes:** six, like every rigged fighter (the count is enforced).
  - **Roles:** `armor` the iron plate, `armorDark` the bands, `steel` the pewter, `steelDark` the spine, `trim` the crest and tracery, `glow` the inside of the mouth, `eye` the iris, `energy` the censers and shards, `halo` the thrust, `effect` the Toll ring.
  - **Default:** a pale, white-hot gold (about `#ffd98a`, with a `#fff1c8` core), kept clear of Vanguard's saturated amber (`#ffb020`, `#ffc23a`). The other five colourways and every name are James's.

**Clips** (prefix `BL_`, 24 fps; the modelling pass reports the final frame ranges for `clipMapping.ts`):

| Clip | Frames (target) | Notes |
|---|---|---|
| `idle` | 48, loop | A slow, regal tilt. The censers swing, the shards orbit once per loop, and the eye scans. |
| `rest` | 48, loop | Lids shut, hanging still through the countdown. On "Engage" the eye opens into `idle`, echoing the cinematic's wake. |
| `boost` | 24, loop | Crown-first, the mouth trailing gold thrust, the underside streaming behind |
| `move_forward`, `move_back`, `move_up`, `move_down` | 24 each, loop | It tilts into the heading and the censers lag. |
| `launch` | About 44: startup 1–13, active 13–17, recovery 17–44 | The Toll: it rears back on the crown and swings through, the clapper strikes, and the body shudders as it rings. |
| `dunk` | About 56: startup 2–20, active 20–24, recovery 24–56 | The Knell: it rises, tips mouth-down, drops, and rights itself. |
| `shard` | About 20: startup 1–6, active 6–8, recovery 8–20 | The leading shard swings to the front and fires; the eye flares. |
| `parry` | About 26: active 1–10, hold 10–24 | Lidfall |
| `break` | 14 | Peal |
| `helpless` | 48, loop | It tumbles mouth over crown, the lids blinking and the censers flung out. |
| `dunked` | 17 | Driven down toward the Well |
| `recover` | 18 | It rights itself into the hover. |
| `chain_cycle` | Review only | Flexes every chain to check the skinning |

**FX anchors.** The runtime looks these up by name, so they map onto the bell:

| Anchor | On the Bell |
|---|---|
| `fx_lance_tip` | The front lip, where the Toll strikes |
| `fx_lance_butt` | The crown pivot |
| `fx_chest` | The bell's heart behind the eye (core glow, guard ward) |
| `fx_back` | The centre of the mouth (the thrust) |
| `fx_foot_l`, `fx_foot_r` | The left and right censers |
| `fx_wing_tip`, `fx_wing_mid` | The leading shard's tip, the tallest spire |
| `fx_eye_l`, `fx_eye_r` | Two points on the iris ring |
| Extras | `fx_shard_1`–`4`, `fx_censer_c`, and `fx_mantle_tip` on the tallest spire (already a wall-skim probe) |

The cues reuse the existing types (`charge`, `thrust`, `impact`, `exposed`, `shield`, `flare`, `trail`, `boost`, `tumble`, `slam`), plus a new `toll` cue for the ring.

**New presentation work:**
- **The Toll ring:** an expanding gold ring drawn at the launch's reach, so it shows the real hitbox.
- **The shard projectile:** a gold crystal pointing along its flight, with a short trail (today `render.ts` draws every projectile as a sphere). The leading shard on the model hides as it fires and re-forms over about 0.6 s.
- **Censer incense** (gold smoke, handled like the Hollow's ash) and **a gold ward** as its parry style.
- **No attack lean on the Toll:** it's radial, so the Orbit attack lean is off for the launch; the Shard keeps it.

**Silhouette at game size:**
- **Shape:** a trapezoid with a spiked crown and one eye, nothing like the three upright bodies or the Abyssal's arrowhead. Fewer, taller spires, so the crown reads as a crown, not noise.
- **Underside:** short and stiff (a spine and three censers on straight chains, few cables), so it doesn't read as tentacles beside the Abyssal.
- **Orbit view:** the lower fighter shows its back, and the eye is the Bell's only facing cue. Give it a smaller back turn (about 30°, a small per-character view change), the crest on its back in gold trim, and an orbit elevation of about 12° (the others use 15–25°).
- **Colour:** its gold must stay apart from Vanguard's amber at a glance: paler, on a dark, matte body.

## 5. The pilot

- **Her look**, from the opening (`art/source/blender/cinematic/pilots/pilot_bell.blend`): a slight young woman, about 1.68 m, with long blonde hair (a wet honey-blonde in the pool), in a simple white gown. When the bell tolls, her eyes open with a faint gold glow in the irises. She began as the concept doc's young-woman pilot (`art/reference/concept/pilot-young-woman-organic-cockpit.jpg`).
- **The HUD card:** a `bell` entry in `PILOTS` in `apps/game-web/src/view/pilotCards.ts`, with all 8 expressions drawn in the same ink style as the other three: focused, straining, fierce, hurt, desperate, shocked, triumphant and defeated. Suggested cues: `focused` serene, with gold in her irises; `defeated` eyes closed, as on the water. Generating the set spends credits, so it waits for James's OK.
- **Until then:** a free `standin.jpg` cropped from the bell's eye (as the Abyssal's came from its eyes), and the subtitle "Zoner" (as the Abyssal shows "Grappler") until the house is chosen.
- **Open for James:** her name, her house, and the fighter's display name.

## 6. Audio

| Need | Source | Cost |
|---|---|---|
| The Toll (launch) | The opening's procedural bell (`synth_bell` in `opening_bell.py`: inharmonic partials, no AI), rendered as 3 short takes and trimmed to −18 dBFS like `reel_catch` | None |
| A shard firing | The existing `projectile_fire`, already routed to `combat.projectile` | None |
| A shard hitting | The `projectile_hit` takes in `art/review/sfx/projectile_hit/`, which were generated but never wired in | None |
| Shard hum (optional) | The existing `thruster_loop`, pitched up and very quiet while the shards orbit | None |
| Lidfall, Peal, Knell | The shared parry, break and dunk sounds, with quiet synthesised bell layers in the flavoured sound profiles | None |
| Win line | "[Name] wins." in the cockpit robot voice, once the name is chosen | ElevenLabs, small |
| Theme | The battle theme as a stand-in, or a new theme grown from the opening's choir section | ElevenLabs, if new |
| Eye beam | Only if the beam is built | — |

James's rule for fighter sounds applies: the Original profile keeps the shared sounds, and the Bell's layers sit quietly under them in the flavoured profiles. The Toll could be its one signature sound in every profile, as the Reel's catch is (question 6).

## 7. Build plan

| # | Step | Kind | Effort |
|---|---|---|---|
| 1 | James answers the questions, and the kit is locked. | Decision | — |
| 2 | `bell_model_v1.py`: the model, rig, `BL_` clips, clipping check, review renders, a size comparison, and the GLB and `fx.json` export | Art | About 1.5 days. Render on the desktop, or on homebox only through `hb_blender`. |
| 3 | The character package in `apps/game-web/content/characters/bell/` (package and presentation JSON), the roster order, and the start and pause menus | Config | 0.5 day |
| 4 | Engine items 1 and 2 (body size, shards skipping a dunked fighter); item 3 if James wants it | Engine | 0.5–0.75 day |
| 5 | The runtime rig: in `fighterRig.ts`, the model URL, the look, sway, drift and excluded bones, the well lean, orbit elevation and turn limit; `BELL_SEGMENTS` in `clipMapping.ts`; the palettes and their labels | Config and view | 0.75 day |
| 6 | New presentation: the Toll ring, the shard projectile mesh, the shard hiding and re-forming, the incense, the gold ward | View | 1 day |
| 7 | AI: the projectile logic already exists (firing lane, spacing, retreat, evasion). Add a keep-away band, Lidfall into Shard, the Toll against a rush inside 9 units, and the Knell only on a tumbling or stunned target. | Engine (AI) | 1 day |
| 8 | The HUD's pilot card entry and the stand-in | Config | 1 hour |
| 9 | Sounds: the Toll takes, the shard hit wired in, the layers | Audio | 0.5 day |
| 10 | A sprite fallback (like `abyssal_sprite_v1.py`) and matchup regression fixtures | Config | 0.5 day |
| 11 | Balance with `scripts/ai-matchup-batch.ts`: 40 sets × 2 seed sets × every difficulty, against each live fighter, aiming for 40–60%. Tune the shard's stun and damage, the Toll's startup and reach, and the body size. | Tuning | 1 day |
| 12 | With James's OK: the portraits, the win line and the theme | Credits | 0.5 day |
| 13 | A review video in the arena: full quality plus a 720p share copy | Review | 0.5 day |

In all, about 8–9 days of agent work.
- **Configuration:** most of the sim side, because the projectile special, the radial launch and the projectile AI already exist.
- **New engine and view work:** the body size, the shard fix, the AI's plan for the Bell, and the new effects.
- **Options for later:** the eye beam (about 2 days), the censers as a second special (1.5 days), shard ammo (1 day).

## 8. Questions for James

1. What are the display name, the pilot's name and her house? The concept doc gives zoners to House Asterion: should Asterion go to the Bell, or stay open for the Seer?
2. Should shards be its special (recommended, no new sim code)? Or censer mines or the eye beam instead? Or a second special later, on "special + hold away"?
3. May it be bigger in play, a radius of 2.6 against everyone else's 2.25? That makes it easier to hit, which suits a zoner.
4. Is a paler, white-hot gold OK, to keep it apart from Vanguard's amber?
5. Should Bastion's 80° arc also apply to projectiles? Today it blocks shards from every side. This would change Vanguard.
6. Should the Toll play in every sound profile, as the Reel's catch does? It is synthesised locally, at no cost.
7. Music: a stand-in theme (which one?), or a new theme grown from the opening's choir (credits)?
8. Should its lids stay shut through the countdown and open on "Engage", like the cinematic's wake?

## James's decisions (2026-12-09)

"Go for it" on the recommendations:
- **Special:** Shard. The beam and mines come later.
- **Body:** bigger in play, radius 2.6.
- **Colour:** a paler white-gold, distinct from Vanguard's amber.
- **Bastion:** its arc now applies to projectiles too. This is a Vanguard change, re-checked by AI batches.
- **Sound:** the Toll plays in every sound profile, synthesised from the cinematic bell.
- **Music:** a stand-in theme for now.
- **Entrance:** the lids stay shut through the countdown and open on "Engage".
- **Still open:** the display name, the pilot's name and her house.
- **Order:** the Void Seer's integration lands first. The Bell's model starts now, and its runtime integration follows the Seer's to avoid conflicting edits.

- **Display name: "Carillon"** (James, 2026-12-10). Internal id stays `bell`. Pilot name and house still open.
- Vanguard v Carillon: a hard matchup for the tank is intended (James: "he will naturally have a hard match v a zoner"). Fix only bad AI play; target about 60-70% for Carillon.
- Carillon gets its own theme with church bells (James said yes, 2026-12-10).
- Vigil v Carillon at veteran: Carillon wins 41% after the Vanguard AI fix; James: fine to leave for now (2026-12-10).
