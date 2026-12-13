# Release trailer

A 44-second, 1920x1080, 60 fps trailer cut from real match captures, the approved opening film and the game's own music, effects, voices and fonts.

| File | What it holds |
| --- | --- |
| `trailer.json` | The edit: shots, trims, captions, effects and music |
| `inputs.json` | Where the footage is on your machine (copy `inputs.example.json`; ignored by git) |
| `build_trailer.py` | Validates and renders the edit |

## Render

You need Python 3.9 or later. The render takes about 90 seconds on a desktop PC.

```bash
pip install numpy pillow imageio-ffmpeg
cp inputs.example.json inputs.json        # then fill in the paths
python build_trailer.py check             # missing files, short trims, unsafe captions
python build_trailer.py build             # out/gravity_well_trailer.mp4 (--draft is quicker)
python build_trailer.py review            # out/review.jpg, a contact sheet of the result
```

## Swap in newer gameplay

1. Record 16:9 footage with the HUD on and no developer panels. 1080p60 is best; the first cut's captures are 720p.
2. Point an existing name in `inputs.json` at the new file, or add a name.
3. Find the moment you want: `python build_trailer.py sheet match 12 5` writes timestamped frames from 12s to 17s.
4. In `trailer.json`, set the shot's `source` and `in` (where the trim starts, in seconds).
5. Update the shot's `sfx` and `voice`. Their times are in **source** seconds, so they follow the picture. `check` reports any that fall outside the trim.
6. Run `check`, `build` and `review`, then watch and listen to the whole trailer.

If you replace a file under the same name, every shot that uses that name needs new trims.

## Edit fields

- `bars`: the shot's length. One bar is 1.655s at 145 BPM, so whole and half bars keep cuts on the music. `seconds` also works. Changing a length moves every later shot; move the `music` cues (`at_bar`) to match.
- `speed`: 0.75 is slow motion. `crop`: `[x, y, width, height]` in source pixels. `still`, `push`: a still image and its slow zoom.
- `mask`: regions to paint out, named under `masks` in 1280x720 source pixels. The current captures have a faint mode/seed line, plus "Enter Skip" and "wins" text. Drop the mask when a new clip is clean, and rescale it for another resolution.
- `titles`: each caption belongs to a `shot`, and can run `until` a later one. `kicker` is the small line above. `start` and `end` are seconds from the start of the shot.
- `sfx`, `voice`: `[file, source time, gain in dB]`. Voices also lower the music.

## Claims to recheck before publishing

- **Online duels are left out.** `.env.production` has `VITE_FEATURE_ONLINE=false`. Add a caption only once online play is open to the public.
- Five fighters, the five-stage Arcade Ladder, the final dunk replay and browser play at `play.gravitywell.space` must all be in the deployed build.
- The Hollow's return in the opening film and the Arcade endings are left out as spoilers.
