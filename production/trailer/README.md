# Release trailer

A 44-second, 1920x1080, 60 fps trailer cut from real match captures, the approved opening film and the game's own music, effects, voices and fonts.

| File | What it holds |
| --- | --- |
| `trailer.json` | Shots, trims, captions, effects and music |
| `inputs.json` | Local paths to the footage and game assets. Git ignores this file. |
| `build_trailer.py` | Validates and renders the edit |

## Render

From `production/trailer`, use Python 3.9 or later in a virtual environment. A full render took about 90 seconds on the desktop PC. If you already have an `inputs.json`, keep your existing paths.

```bash
python -m pip install numpy pillow imageio-ffmpeg
test -f inputs.json || cp inputs.example.json inputs.json
# On first use, fill in the paths in inputs.json.
python build_trailer.py check             # missing files, short trims, unsafe captions
python build_trailer.py build             # out/gravity_well_trailer.mp4 (--draft is quicker)
python build_trailer.py review            # out/review.jpg, a contact sheet of the result
```

With uv and cached packages, you can validate the edit without installing anything globally.

```bash
uv run --offline --no-project --with numpy --with pillow --with imageio-ffmpeg python build_trailer.py check
```

## Swap in newer gameplay

1. Record 16:9 footage with the HUD on and no developer panels. Prefer 1080p60. The first cut uses 720p captures.
2. To replace just one shot, add a new name under `sources` in `inputs.json`, such as `hollow`, with the path to the clip.
3. Run `python build_trailer.py sheet hollow 12 5` to see timestamped frames from 12s to 17s.
4. In `trailer.json`, set the shot's `source` and `in` (where the trim starts, in seconds).
5. Update the shot's `sfx` and `voice`. Their times are in **source** seconds, so they follow the picture. `check` reports any that fall outside the trim.
6. Run `check`, `build` and `review`, then watch and listen to the whole trailer.

If you replace a file under the same name, every shot that uses that name needs new trims.

## Edit fields

- Set the shot length with `bars` or `seconds`. One bar lasts 1.655s at 145 BPM. Whole and half bars keep cuts on the music. Changing a length moves every later shot, so move the `music` cues (`at_bar`) to match.
- Set `speed` to 0.75 for slow motion. A `crop` uses `[x, y, width, height]` in source pixels. Use `still` and `push` to zoom slowly into a still image.
- Each shot's `mask` refers to regions under `masks` in 1280x720 source pixels. These cover the mode and seed, "Enter Skip" and "wins" text. Remove the mask for a clean clip. Adjust any remaining masks and crops to the new resolution.
- Each caption under `titles` belongs to a `shot` and can run `until` a later one. The `kicker` is the small line above. Measure `start` and `end` in seconds from the start of the shot.
- Both `sfx` and `voice` use `[file, source time, gain in dB]`. Voices also lower the music.

## Claims to recheck before publishing

- **Online duels are left out.** `.env.production` has `VITE_FEATURE_ONLINE=false`. Add a caption only once online play is open to the public.
- Five fighters, the five-stage Arcade Ladder, the final dunk replay and browser play at `play.gravitywell.space` must all be in the deployed build.
- The Hollow's return in the opening film and the Arcade endings are left out as spoilers.
