# The Hollow returns, v2: the recut

`opening_hollow_v2.py` builds beat 5 of the opening (the Hollow coming out of the Well) as six shots in the full CG look, after James's notes on the single-shot look test (2026-12-09):

- full CG, not cel;
- keep the wings rising behind the shoulders like a cape, and the open jaw;
- different shots, not one long take;
- "classic boss bad guy foreboding".

It imports `opening_hollow_lookdev.py` as a library (the Well, CG materials, dark matter, mist, compositor, rig helpers) and changes only what the recut needs. Neither that file nor the game's model files are edited.

## Shot list

24 fps. One continuous performance; the cameras cut over it (timeline markers `shot_1`…`shot_6` bind the cameras). Picture runs 11.25 s, then 1 s of black.

| Shot | Frames | Duration | Framing | Camera move | Action | Sound |
|---|---|---|---|---|---|---|
| 1 | 1–52 | 2.2 s | Wide, high three-quarter on the Well | Locked off | The surface settles: the swirl slows, the last rings fade. Held a beat too long. | Well ambience, sinking |
| 2 | 53–82 | 1.25 s | Insert: a cut-in on the wide's axis, looking down from just outside the near lip | Creeps in | The Well's glow sinks. The last rings roll out across the dark pool, catching glints, then flatten to stillness. A small dimple forms where the claw will come. | Near silence |
| 3 | 83–136 | 2.25 s | Close, outside the lip, three-quarter on to its outer face | Starts high enough to see the breach over the crest, then cranes down with the slam | A bone claw breaks the light, arcs out and slams down; the talons wrap the lip, curling down its face toward the lens, knuckle segments first, tips last. | Wet break; bone creak on the grip and the dig |
| 4 | 137–184 | 2.0 s | Medium, low angle over the near lip, the gripping arm in the left foreground | Tilts up with the rise | The skull breaks the surface and rises, dark matter streaming off the crown and jaw; the ember core glows between the ribs. | A deep swell from the Well |
| 5 | 185–224 | 1.7 s | Low three-quarter rear, on the same side as shots 4 and 6 | Cranes up a little | The skull in profile while the wings ride up behind the shoulders like a cape. | Slowed membrane sweep; bone lock as they settle |
| 6 | 225–270 | 1.9 s | Extreme close-up on the skull, a touch below eye level | Push in | The skull lifts to stare down the lens, the jaw creaks open, and the eyes flare on the low hit (frame 248), held 22 frames. | Jaw creak; low hit, swell and ember |
| — | 271–294 | 1.0 s | Black | — | Smash to black. | Hard cut to silence |

Key beats: dimple 77, breach 90, grip 116, crown 142, rise ends 182, wings 186–216, jaw 230, eyes 248.

## James's notes on the animatic (2026-12-09), applied for the finals

1. **The wide:** kept at 2.2 s.
2. **Shot 5** is now a three-quarter rear on the same side as shots 4 and 6, so the cut into the front close-up keeps screen direction.
3. **Shot 3** is re-angled outside the lip, so the talons wrap toward the lens. The talons are also 13% thicker, so they read.
4. **Claw clipping is fixed.**
   - The wrap is now solved against the lathed lip profile itself, with its height variation, as a signed distance.
   - It allows for the talon's wider palm side and leaves a 6 mm margin; the extra dig is dropped.
   - `--check` shows no claw-lip overlap.
5. **The wing graze is fixed.** The right wing root sweeps 22° further back from the pull to the crown.
   - `--check` over frames 136–170 shows no wing-pauldron overlap.
6. **Shot 2's ripples read.**
   - The pool gets a clear liquid gloss, and its ripple crests brighten five times as much.
   - The settling rings in the insert are 2–2.5× larger, and they still die away to stillness before the dimple.
   - The pool's glow dips to 62% as the Well stills, then swells back with the breach.
   - The new camera looks down at the pool from just outside the lip.
   - A soft kicker light was tried and dropped: in Cycles its mirror reflection read as a flat blob (`KICKER_W = 0`).

## The score (2026-12-09)

James wanted music under the Hollow. It comes from the opening score's master, `gravity_well_opening_score_smooth_edit.mp3`, where the Hollow runs 96.0–108.0 s: a dark boss theme with a heartbeat pulse.
- **Placement.** `--music` lays that section under the sound design from the first frame. It runs on under the black and stops just before the logo hit at 108.0 s. The 1 s of black after the picture is silent after that point.
- **Mix.** The sound design is kept as it was. The score sits about 7–12 dB under the SFX moments, measured as RMS per shot; the mix logs `MIX` lines.
- **Sync.** The score's big hit starts at 106.34 s and peaks at 106.40 s. The eyes flare on frame 248, which is 106.29 s, so the flare leads the attack by about 50 ms (about a frame) and the peak by about 100 ms. My low slam sits on the flare and fuses with the score's hit.
  - To land the flare exactly on the peak, slide the Hollow 2 frames later in the edit, or move the score 0.1 s earlier.
- **Black.** In the full edit, trim the black after the picture to 0.75 s, so the logo hit lands at 108.0 s.

## What changed from the look test

- **The cut.** Six cameras instead of one take. The wide is now 2.2 s instead of about 5 s. Motion blur opens on the frame (`START`), so no frame blurs across a cut.
- **The grade.**
  - The pool and bounce lights are less saturated.
  - A neutral top-back key and a warm front key let the bone, rust sinew and ember eyes read in their own colours.
  - Exposure is keyed per shot. The insert sits over the glowing pool, so it is darker.
  - The mist volume is hidden for the insert only, because that camera sits inside its densest layer.
- **Hero claws** (both hands).
  - Each claw is now three jointed segments on new bones (`claw_N`, `claw_N_b`, `claw_N_c`), with new tapered, keeled talon geometry.
  - For the grip, a solver hooks each right-hand segment, knuckle to tip, until it touches the lip's rounded crest. The claws wrap the lip rather than hooking over it as a row.
- **Hero core.**
  - The flat disc and halo are replaced by a cracked ember heart: charred plates, molten seams and a recessed white-hot iris.
  - It is caged by two bone talons and beats on a keyed heartbeat that quickens as it rises and flares with the eyes.
- **Smoothing.** Two render-time subdivision levels on the skull, jaw, teeth, mouth and claws, and smooth shading on every hero part.
- **Dark matter.** More emitters on the skull and jaw so it streams off the crown in shot 4. The drips now come from the new claw tips.
- **Sound.** The same approach, built only from the game's SFX and re-timed to the cut. The breach (a slowed `reel_catch_2`), the crown swell, the wing sweep and lock, and the jaw creak are new.

## How to run it

Blender 5.2, from the repository root. On homebox, call `~/gwrev-render/bin/hb_blender` instead of the Blender binary (its memory guard), and render frame ranges only on the desktop.
- Frame sequences and stills go to `~/gwrev-render/hollow/` (real disk, out of git).
- Deliverables go to `/tmp/gwrev/opening/hollow/`.

```bash
BL=~/opt/blender-5.2.0-linux-x64/blender
S=art/source/blender/cinematic/opening_hollow_v2.py
$BL -b --factory-startup --python $S -- --stills --res 50 --samples 16   # one still per beat
$BL -b --factory-startup --python $S -- --frames 1-270 --samples 24      # the animatic, EEVEE 1280x720
$BL -b --factory-startup --python $S -- --check --out DIR                # interpenetration report
$BL -b --factory-startup --python $S -- --encode                         # sound bed + both MP4s
python3 $S --sheets                                                      # contact sheet
# Look frames, Cycles on the desktop GPU:
art/source/blender/cinematic/desk_render.sh hollow_v2_look ~/gwrev-render/hollow/look $S --cycles-stills --samples 96
# Final frames, Cycles on the desktop GPU, one chunk (frames land in ~/gwrev-render/hollow/final/frames):
art/source/blender/cinematic/desk_render.sh hollow_v2_final_1 ~/gwrev-render/hollow/final $S --cycles-frames 1-68 --samples 64
# Encode the finals with the score under the sound design:
$BL -b --factory-startup --python $S -- --encode --render-dir ~/gwrev-render/hollow/final --tag final \
    --music ~/gwrev-render/music_opening/gravity_well_opening_score_smooth_edit.mp3 --music-start 96.0
```

`~/gwrev-render/hollow/run_finals.sh` (out of git) runs all four chunks in turn. It is resumable: chunks already on disk are skipped.

Building the scene takes about 130–140 s before the first frame; the claw-wrap and stare solvers take most of it.

## Render times (2026-12-09)

| Pass | Settings | Time |
|---|---|---|
| Scene build | Rig, claw-wrap and stare solvers, goo bake | 107 s on the desktop; 130–190 s on homebox (shared) |
| Animatic, EEVEE on homebox's 780M | 1280×720, 24 samples, ray tracing, volumetrics, 2-step motion blur, DOF | **4.7 s/frame** mean, 21 min for 270 frames, sharing the GPU with about ten other Blender jobs |
| Look frames, Cycles on the desktop RTX 3070 | 1920×1080, 96 samples, adaptive, OIDN | claw on the lip **22 s**, skull rising **34 s**, eyes flare **41 s**; 205 s for the whole job, including the build |
| **Finals, Cycles on the desktop RTX 3070** | 1920×1080, 64 samples, adaptive (0.025), OIDN, motion blur (shutter 0.5 from the frame); four 66–68-frame jobs, each with a 107 s build | wide and insert **10.4 s/frame**; claw **18.0 s**; rise and wings **22.4 s**; eyes close-up **28.9 s**; about 90 min of GPU time in all, plus waits on the shared queue |
| Encode | Blender sequencer, H.264 + AAC | 12–28 s per MP4 |

## Known limitations

- **The audio library's low-pass filters occasionally blow up on a read.** Two encodes produced broken or mis-levelled beds. Each layer is now re-read until it comes out clean (`LAYER ... clean on read N`).

- **The well is the look test's cheat.** It is about 2 m across, and the Hollow rises only to the waist.
- **Faked light.** EEVEE gets the Well's light from area lights, not emission. The Cycles look frames light from the emission as well, so they are offset 0.15 stops darker.
- **The wrap.** It is solved once, at the grip. After that the hand is held by IK, so the claws stay put.
- **Interpenetration in the finals** (`--check`, every other frame from the breach; the full report is in `check.json`):
  - There is no claw-lip or wing-pauldron overlap.
  - Each claw root sits inside the palm and knuckle housing by design (up to 6 triangles).
  - Up to one triangle of the left arm grazes the ribs on frames 222–230; it isn't visible.
- **Shot 5 can't frame the skull between both wings.** From a three-quarter rear the two wings overlap on one side of it, so the skull reads in profile against the rising cape.
- **Dark matter** is still keyed drips and strands, with no fluid simulation.
