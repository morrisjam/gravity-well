# Opening cinematic: the Sight, the Void Seer's intro (layout)

This is the phase 1 layout animatic for the Void Seer's segment of the opening. The treatment is `art/reference/cutscenes/opening/README.md`; see "James's notes on the storyboard (2026-12-09, evening)". Nothing here is approved or loaded by the game.

The setting is a quiet observation deck on an orbital station, with a five-pane, floor-to-ceiling panoramic window and the Well glowing violet-black far beyond. The action:

1. The dark-haired pilot ties on a blindfold.
2. A violet glow burns through the cloth where her eyes are.
3. She moves through slow t'ai chi forms: wave hands like clouds, the push, and golden rooster on one leg.
4. Out in space beyond the glass, the Void Seer wakes as her eyes glow. It performs the same forms in mirror with her, 23 m tall, a few frames behind her, with the weight of a huge body.

## Files

| File | What it does |
|---|---|
| `opening_sight.py` | Everything: the deck, the station and the Well, the pilot and her blindfold, the choreography, the mirrored retarget onto the mech, cameras, lights, render settings, the check, the sound bed, encoding and the contact sheet. |

The scene is rebuilt from scratch on every run, deterministically: seeded noise and no simulation caches. A build takes about 60 s on homebox.

## The shot list

The segment runs 24 fps, 329 frames, 13.714 s: 8 bars at 140 BPM, where one bar is 41.14 frames. Every cut falls on a bar or a half-bar.

The music is the Sight's own section of `opening_score_smooth_edit.mp3` (61.714–75.429 s; it replaced the take 3 edit): B-flat minor, a soft breathing pulse, intimate wordless humming and glassy pads. Its loudness is steady at about −10 dB with no big drop, so the cuts sit on bar and half-bar lines. Its last two bars (from frame 248, 72.0 s) tighten toward the fight; they carry the match cut, the final wide and the mech's eye flare on frame 309 (74.57 s).

Story time is continuous: no cut skips or repeats time, so the match cut is honest.

| # | Shot | Frames | Bars | Duration | Framing | Camera move | Action | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | Station | 1–62 | 0–1½ | 2.58 s | Extreme wide exterior, high and behind the station; 30 mm | Slow push toward the deck | The station hangs against the Well; the deck's glass is on its far side, facing the Well | The mech is hidden in this shot only |
| 2 | Tie | 63–103 | 1½–2½ | 1.71 s | Close-up from behind her head; 50 mm, f/2.8 | Creeps in | Her hands knot the blindfold at the back of her head, then pull it tight; the tails hang | Only stars beyond the glass |
| 3 | Glow | 104–144 | 2½–3½ | 1.71 s | Extreme close-up on the cloth over her eyes; 85 mm | Slow push in | The violet glow burns through the cloth (frames 111–128); her head lifts a touch | The glow lights her face (a small point light, since EEVEE doesn't light from emission) |
| 4 | Reveal | 145–206 | 3½–5 | 2.58 s | Over her **left** shoulder through the glass; 33 mm | Slow push, then a rack focus from her to the mech | She begins wave hands like clouds. Out in space the Seer's eye opens (frame 150), its seams light in a wave, its fins last, and it moves with her in mirror | She sits frame right, the mech frame left, the Well behind her; her faint reflection shows in the centre pane |
| 5 | Palm | 207–247 | 5–6 | 1.71 s | Medium, in front of her at hand height; 40 mm | Locked off, slight drift | She draws her hands to her chest and pushes, palms toward the lens | Match cut out on the push |
| 6 | Claw | 248–288 | 6–7 | 1.71 s | The same framing on the mech: camera offset ×12, mirrored | Locked off, slight drift | The mech's push lands toward the lens, a few frames after hers, then releases | Match cut: same lens, same screen size; the Well is at the lower right |
| 7 | Final | 289–329 | 7–8 | 1.71 s | Low and wide over her right shoulder through the glass; 30 mm | Slow push | Golden rooster: she rises onto her left leg, right knee and hand up. Her reflection in the coated centre pane lies over the mech, which mirrors her. Its eye flares on half-bar 15 (frame 309) | The camera sits on the line from the mech through her reflection, so the two overlap |

## Staging

- **She stands** 3 m from the centre pane, facing the glass (+Y). The window is a five-pane bay, panes at 0° and ±36° and ±72°, with mullions, a soffit with a cove light, and a cool strip light along the foot of the glass. Behind her is a calm, dark room: ribbed walls, a lit doorway, ceiling fill.
- **The mech** floats about 44 m out and 8 m to her left, facing her, 23 m tall: the model at ×12.
- **The Well** is a turning disc 2.6 km away, below the horizon and to her right, with a black core that hides the stars. It is visible in shots 1, 4 and 6, and at the edge of 7.
- **The mech is a reveal.**
  - It is hidden in shot 1.
  - It is dark, unlit with every glow at zero, until frame 150, a beat after her glow, as shot 4 opens. Before that it is a black shape against black space.
  - Its light (a cool rim, a dim fill and a violet core point) has cutoff distances, so it never reaches the station.
- **Violet** belongs to the Seer alone: her blindfold, the mech's eye, seams, core and fins, and the Well. The room is cool blue-grey.

## The mirroring

`retarget_mirror()` maps the pilot's evaluated pose onto any rig with the contract's limb names.

- **The mirror.** She faces the glass and the mech faces her, so the mirror is a left/right flip in armature space: rotations become `MX · R · MX` with `MX = diag(-1, 1, 1)`, and `.L ↔ .R`. Her right hand drives its left; on screen they move the same way, like a reflection.
- **Arms copy direction.** The upper arms and forearms match the bone direction exactly, so the silhouette of each form reads, whatever the mech's proportions.
- **Everything else copies the change from rest:** the spine, neck, head, hands and the digitigrade legs. The mech keeps its own shape and moves the way she moves.
- **Its own life.** The fins, tail and claws aren't driven by her. The fin-vanes breathe (a glide, not a flap), the tail moves slowly and sinuously, and the claws are soft.
- **Weight.** The mech samples her pose 4 frames late (the head 6), then eases each bone halfway toward it every frame. Its hips follow her hip offsets, mirrored ×12 × 0.8, plus a slow float.
- **Real rigs drop in.** When the final mech or pilot rigs land, the function needs only the bone names.

## The swappable parts

- **The pilot.**
  - `gw_pilots.load_pilot("seer")`: it takes `pilots/pilot_seer.blend` when that exists, otherwise the helper's proxy mannequin.
  - The animatic renders **the real pilot**: `pilot_seer.blend` landed at 21:24, mid-build. `--proxy-pilot` forces the mannequin.
  - The real rig's auto-shoulder (`gw_clavicle_follow`, a Copy Rotation from the upper arm) forms a dependency cycle with the arm IK. The scene removes it from its own copy; the pilot file is untouched.
  - The forms go through the contract API: `reach()` IK for the arms, `set_bone_rot`, `hand_pose`. The feet have the script's own IK with planted soles.
- **The blindfold.** `ensure_blindfold()` uses the pilot's own blindfold if it has one; the pilots agent's `seer_gear` builds one. Otherwise it fits a proxy band to the head by ray casts, with a knot and two tails, on the head bone. It uses the same object names and the same "Glow" Value node, so one control (`set_blindfold`) drives either.
  - The real one (`pilot_parts.mat_blindfold`), which the animatic shows, burns **a single eye**, following the treatment's cyclops idea.
  - The proxy burns **two eyes**, following James's wording, "her eyes glow purple through it". Pick one.
- **The mech.** `load_seer_mech()` appends the `VoidSeer` collection from the newest `void_seer_model_v{3,2,1}.blend`, or from `--mech PATH`.
  - It strips the game's ink hulls and swaps in CG materials: lacquered bottle-green plate, the near-black suit, steel, and the violet roles as keyed emission.
  - If the load fails, it builds a proxy silhouette with the same bone names (`--mech none` forces it).
  - The layout uses `void_seer_model_v1.blend` as the model agent left it at about 21:10.

## How to run it

Run from the repository root. On homebox, use the `hb_blender` wrapper, never the Blender binary directly. Frame ranges render on the desktop.

```bash
B=/home/james/gwrev-render/bin/hb_blender
S=art/source/blender/cinematic/opening_sight.py
$B -b --factory-startup --python $S -- --layout --res 50 --samples 8     # one still per shot (layout/)
$B -b --factory-startup --python $S -- --check                           # check.json
$B -b --factory-startup --python $S -- --view "321:-2.9,0.6,1.1:0,0.6,1.0:30"   # a debug still from any camera
art/source/blender/cinematic/desk_render.sh sight_r1 /home/james/gwrev-render/sight $S --frames 1-66
$B -b --factory-startup --python $S -- --encode                          # sound bed + review and share MP4s
python3 $S --sheets                                                      # sight_contact.png
```

The other options are `--out DIR` (the default is `/home/james/gwrev-render/sight`; frames go to `OUT/frames`), `--res PCT`, `--samples N` (the default is 24 EEVEE samples), `--stills 132,244`, `--mech PATH|none`, `--proxy-pilot` and `--save-blend`.

**Render settings.** EEVEE at 1280×720, 24 samples, with:
- AgX Medium High Contrast;
- depth of field and motion blur (shutter 0.5);
- screen-space ray tracing;
- a planar reflection probe on the centre pane;
- a compositor pass for bloom, vignette and grain.

## Sound

The bed is the Sight section of the opening score (smooth edit, 61.714–75.429 s), plus the game's own SFX only; nothing is generated:
- `vortex_ambience_1` under the exterior;
- `engage_2`, slowed, under her glow;
- `engage_1`, slowed, as the mech's eye opens;
- `well_flash_1`, slowed and low-passed, on the flare.

## Known limitations

- **The pilot's hands.**
  - The tie reads as a gesture: the hands clasp at the back of her head rather than tie a knot.
  - The palms come from IK without forearm twist control. The push's palms face the lens because the wrist is pronated by hand (`hand_angles`), and the cloud-hands palm turns are only approximate.
- **The mech's push reads weakly head-on** in the claw shot: its long forearms foreshorten toward the lens. A slightly higher camera or a three-quarter angle on both sides of the match cut would read better.
- **Her reflection is a real reflection** (the EEVEE planar probe; Cycles does it natively), but it is faint at layout quality. The centre pane is "coated" (30% base reflectance) so it reads at all.
- **EEVEE doesn't light from emission,** so point lights fake the blindfold's glow on her face and the mech's core.
- **The station** is a block-out (hub, ring modules, solar wings, greebles), seen only in shot 1. The deck's glass faces the Well, away from that camera.
- **No Cycles look frames were rendered** in this pass.
- **Homebox memory.** Rendering the real pilot locally passed the wrapper's 6 GB cap on the fifth still, so render stills of it on the desktop too. Builds and `--check` are fine locally.

## Render times (pass 1, desktop RTX 3070, EEVEE 1280×720, 24 samples)

| Chunk | Frames | Time | Per frame |
|---|---|---|---|
| sight_r1 | 1–66 | 332 s | 5.0 s |
| sight_r2 | 67–132 | 348 s | 5.3 s |
| sight_r3 | 133–198 | 458 s | 6.9 s |
| sight_r4 | 199–264 | 355 s | 5.4 s |
| sight_r5b | 265–329 | 374 s | 5.8 s |

Total: about 31 minutes of GPU time for 329 frames, not counting queue waits (up to ~35 min for a slot). The local encode takes 26 s. EEVEE logs "Shadow buffer full" (~2260/2048) on most frames. Raising the shadow pool size should clear it.
