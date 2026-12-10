# Opening cinematic, beat 3: the Seer, "The Bell" (layout)

`opening_bell.py` builds James's Bell segment (direction of 2026-12-09): a young woman in white, long blonde hair fanned on the water, floats on her back in a great circular pool under the crossing of a luminous gothic cathedral. The bell tolls, the water pulses in rings, her eyes open, and the camera cranes up to the colossal floating bell. Its single gold eye opens on the second toll. The Well glows violet in the sky through the oculus and through a broken rose window behind the bell.

**James's evening notes (2026-12-09), now applied:** a pale white-gold replaces violet on the bell (violet belongs to the Void Seer alone; the Bell is becoming a playable fighter, and its accent is white-gold `#f2cf7e` with a `#fff1cc` hot core, kept clear of Vanguard's amber `#ffc23a`; match `bell_model_v1.py`'s value when it exists); a pale limestone cathedral full of warm daylight, not a dungeon; the pilot has long blonde hair fanned on the water and a simple white shift; the Well stays in the sky.

`opening_bell_model.py` builds the bell itself (a new character, cinematic-only for now, from the "Oracle A" concept in `art/reference/concept/third_fighter/oracle_a.png`) and renders its turnaround.

This is phase 1: a layout animatic plus Cycles look frames. Nothing here is final, and the game loads none of it.

## Timing

- 329 frames at 24 fps (13.71 s): 8 bars at 140 BPM, laid over the score's "Seer" section, 48.000–61.714 s of `opening_score_smooth_edit.mp3` (the current master: from about 52 s it matches take 2/3 exactly; bars 1-2 now carry a smooth fade of the previous section instead of a hard drop). A bar is 41.14 frames.
- The score at 48 s is still the tail of the Oil Lake; it decays to near silence by bar 2.5, and the choir enters on bar 3 and swells to bar 4.5, then again from bar 7 to bar 8.5.
- **Toll 1 on bar 4** (frame 124.4, 5.143 s), into the choir's first swell. **Toll 2 on bar 8** (frame 289.0, 12.0 s), the second swell's peak, as the bell's eye opens.
- Cuts sit on bar lines where it matters: bar 3 (f84, the choir's entry), bar 4 (f124, the toll), bar 6 (f207, the crane), bar 8 (f289, the eye).

## Shot list

| Shot | Frames | Duration | Framing | Camera move | Action | Notes |
|---|---|---|---|---|---|---|
| 1A mirror | 1–46 | 1.9 s | Extreme high top-down, 21 mm, from under the bell | Slow descent with a slow roll (8° to 2°) | The perfect dark circle of water in the worn flagstone floor, candles round the carved curb, her small at its centre in white, arms open, her hair fanned in ribbons | The bell's underside (gold censer lights) is already in the reflection round her. A warm shaft falls across the floor. |
| 1B profile | 47–83 | 1.5 s | Low close-up at the waterline, 85 mm, f/2.4 | Slight push in | Her face in profile, eyes closed, serene, hair fanned on the water | Calm before anything moves. |
| 1C hand | 84–123 | 1.7 s | Top-down insert on her open right hand, 40 mm | Slight push in, slight roll | Palm up at the surface; the still dark mirror round it holds the censers' gold lights | Cut on bar 3 as the choir enters. Foreshadows what hangs above. |
| 2A toll | 124–170 | 2.0 s | High top-down, 24 mm (a match to 1A, closer) | Slow descent; a short tremor at the strike | **The toll.** A heave at the centre lifts her, a ring front runs out across the whole pool, reflects off the curb, and a standing ring pattern breathes in behind it. The censer reflections smear into arcs; her hair and skirt ride the rings | Cut and strike on bar 4. Her body rocks with the swell; her fingers flinch. |
| 2B eyes | 171–206 | 1.5 s | Extreme close-up straight down her face's normal, 80 mm | Slow push in | A breath; her eyes open (f177–183) and stay open, unblinking, staring straight up into the lens: the bell's point of view. A faint gold glow rises in her irises | Brows lift a touch as they open. |
| 3A ascent | 207–288 | 3.4 s | From close over her, 24 mm, to a low wide on the bell, 20 mm | Crane up and back past a crossing pier, tilting from her up through the haze and shafts to the bell | The pool drops away, columns and light shafts pass, the bell's mouth, censers and cables descend into frame, then the whole bell with its orbiting shards | Cut on bar 6. The rose window and the Well appear behind it at the top of the move. |
| 3B eye | 289–329 | 1.7 s | Far down the south arm, low, looking up, 30 to 42 mm | Slow push in (zoom) | **Toll 2.** The shards and censers flare gold, the lids part with a hitch (f293), then open wide (f304); the white-gold iris flares | Cut and strike on bar 8. Daylight through the rose and oculus; the Well violet in the sky beyond. End of segment. |

## The bell (`opening_bell_model.py`)

Built by script; scale 1 is a body 7 m tall and 8.4 m across the mouth (the shot uses 1.45×, so 10 m of body, 12 m across, plus 5 m of spires).

- **Body:** a lathed bell profile with a short crown shoulder and a wide flare; blackened iron with tarnished pewter, hammered and scratched. Five raised riveted bands, 14 vertical plate straps.
- **Engraving:** gothic tracery (lancet pairs under a quatrefoil) engraved round the upper band and the flare, from a generated bump image.
- **Crest:** a heater shield above the eye, crowned, charged with the two well rings and a bar (the game's well-rings motif as a house crest).
- **Crown:** 12 square pinnacles with crockets and finials (every third one taller) over an arcaded gallery of pointed arches, gables and a rail.
- **The eye:** one almond socket cut through the wall; a black void eyeball with a glowing white-gold ring (white-hot at its inner edge) round a black pupil, behind two heavy iron lids that pivot like a doll's eye (`set_eye_open(bell, 0..1)`), under a heavy brow and a cheek seam.
- **Beneath:** 30 tangled cables (half of them plug into the spine), a 17-vertebra armoured spine with spines and hooks, three lantern censers on chains with gold cores and gold-lit smoke.
- **Shards:** four faceted pale-gold crystals orbiting, points outward, two each side as in the concept.
- **Pale white-gold is the only accent** (`GOLD` `#f2cf7e`, `GOLD_HOT` `#fff1cc` in `opening_bell_model.py`; violet now belongs to the Void Seer alone): the eye, the censers, the shards, the smoke, the flare at each toll.

`--turnaround` renders five views of one model in a single orthographic Cycles frame (front, three-quarter, side, back, from below), plus a close-up of the eye and crest.

## The eye opens: my call

Yes, but late: the lids stay shut through the reveal and part on toll 2, on bar 8. That mirrors her eyes opening on toll 1, so the segment reads as the bell waking because she did: a match between her eye in 2B and its eye in 3B. The opening has a hitch (part, catch, then wide) so it feels mechanical and old.

## How it is built

- **The pilot** is `load_pilot("bell")` (the real `pilots/pilot_bell.blend`). `float_supine()` lays her on the water. My scene lifts her 7.5 cm more so her face, chest and toes break the surface, and floats her arms a little higher so her hands lie at the surface. She is carried by an empty that drifts, turns 2° and rides the water's heave. On top: breathing, an intake of breath at the toll, a finger flinch, a slow head roll that stills once her eyes open, `expr_eyes_closed` opening over six frames, a touch of `expr_brow_up`, `expr_serene` easing off.
- **James's pilot notes.** Since 20:54, `pilot_bell.blend` has its own white gown and blonde grooms, so my fallback shift and floating skirt switch themselves off (they come back only if a pilot without a gown loads). On top of the pilot file, the scene still applies the coordinator's review of 2026-12-09:
  - all her hair is a **wet honey-blonde** (glossy, darker than dry blonde);
  - an Ophelia-like **hair fan**: 30 smooth, clumped ribbons (70 strands each, 0.5–0.95 m long, longer than her shoulders are wide) radiating from her head across the surface, lying on it and dipping just under it, riding the ripples. The pilot's own float groom is shortened to 55% as a scalp cap, so it doesn't read as a sheet or a halo;
  - her **brows** are recoloured lighter and held slightly arched (`expr_brow_up` 0.22, lifting to 0.42 as her eyes open);
  - a faint **gold glow in her irises** rises as her eyes open to the bell (f179–185), then settles. It uses the pilot's own iris mask, and the iris deepens to amber so the glow reads gold rather than washing out pale (her eyes, not the Bell's accent).
- **The water** is a polar grid displaced by a frame handler (numpy): each toll launches a central heave, a travelling ring packet that reflects off the curb, and a standing ring pattern that breathes behind the front and decays. The surface is glassy with a faint dust film (so the cold shaft lights the ripples); a closed absorption volume below it darkens her submerged half with depth. EEVEE gets a planar reflection probe.
- **The cathedral** is procedural blockout: clustered piers, pointed crossing arches with spandrel walls, four arcaded arms, an octagonal lantern with lancet windows (some broken), a broken rose window in its north face, a ribbed vault with an oculus. The Well is a swirling disc in the sky, seen through both openings.
- **Stone:** warm honey limestone. Every block varies in tone, the joints are dark, soot and wear break it up, and ambient occlusion darkens the carved recesses. The floor round the pool is worn flagstones with dark joints; the curb is an old carved roll-and-cavetto moulding, darkened and wet at the waterline, with candles along it.
- **Light:** late-afternoon cathedral light, luminous but with depth. A strong low sun from the north-west is the warm key, through the rose window, the lantern's broken lancets and the gaps in the arms. Three warm spot shafts come through the arms' clerestories into the haze. Low, cool, shadowless fills (a bounce off the floor, sky light from the vault, one per arm, diffuse only so the mirror pool and the iron bell never show them) leave the vault pockets and aisles in shadow. Then candles; gold censer, eye and under-bell lights; and cheat lights linked to her and to the bell only. A sphere reflection probe gives EEVEE the interior to reflect. The Well stays violet, in the sky.
- **Look:** AgX Medium High Contrast, depth of field per shot, haze and a low incense layer, bloom, slight lens dispersion, vignette and grain. The animatic has no motion blur.
- **Sound** (`--encode`): the score's Seer section as the temp bed, plus a procedurally synthesised bell (no AI): 15 inharmonic partials tuned to the section's D drone (hum D2, strike note D3, a minor-third tierce, quint, nominal and the upper clang), each a slowly beating doublet with its own decay, a metallic strike transient and a low thump, through a synthetic 6.5 s stone-hall reverb. The music ducks a little under each strike. `audio/bell_tolls_only.wav` is the bell alone.

## Render times (desktop RTX 3070 via desk_render.sh)

- Layout frames, EEVEE 1920x1080: about 1.4 s a frame (82-frame chunks in about 2 min of render, plus scene build); 329 frames in four chunks.
- Cycles look frames, 1080p, 128 samples, OptiX: floating f40 72.0 s, pulse f146 75.8 s, bell reveal f316 67.1 s.
- Bell turnaround (5 views, 3200x960): 17.5 s, plus 7.8 s for the eye close-up.
- Sound bed (numpy bell synthesis, reverb, ducking): under 1 s. Encode on the homebox through hb_blender.

## How to run it

Local Blender on homebox goes through `/home/james/gwrev-render/bin/hb_blender` (the memory-capped wrapper). Its scope can't open `/dev/dri`, so EEVEE falls back to software rendering there (about 2 min a still at half size): render stills and frames on the desktop, and use homebox only for the encode.

```bash
S=art/source/blender/cinematic/opening_bell.py
hb_blender -b --factory-startup --python $S -- --stills --res 50 --samples 8     # quick EEVEE stills
art/source/blender/cinematic/desk_render.sh bell_f1-82 /home/james/gwrev-render/bell/desk/f1-82 $S --frames 1-82 --samples 16
art/source/blender/cinematic/desk_render.sh bell_look /home/james/gwrev-render/bell/desk/look $S --cycles-stills --samples 128
art/source/blender/cinematic/desk_render.sh bell_turn /home/james/gwrev-render/bell/desk/turn $S --turnaround --samples 128
hb_blender -b --factory-startup --python $S -- --encode                          # sound bed + review/share MP4s
python3 $S --sheets                                                               # contact sheet
```

Bulky frames live in `/home/james/gwrev-render/bell/` (`--frames-dir`); deliverables go to `/tmp/gwrev/opening/bell/` (`--out`).
