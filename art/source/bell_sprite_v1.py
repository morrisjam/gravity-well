"""The Bell's sprite atlas and sprite portrait.

The Bell plays as its rigged model (blender/bell_model_v1.py). The sprite atlas is
the fallback the game shows while the model loads and with Settings > Fighters: Sprites, as
for the other three. It is composed from the model pass's game-camera pose renders rather
than drawn, so it matches the model exactly.

The pose renders (bell_model_v1.py --poses, `<pose>_game.png`) are orthographic, 3.8 m
across 480 px, looking at (0, -0.05, 0.9) from the game camera. The runtime draws the model
at 3.72 world units a metre with its 1 m aim pivot 3.42 units above the fighter's position
(fighterRig.ts), so the atlas frames carry the same scale and anchor.

    python3 art/source/bell_sprite_v1.py [--renders DIR]

`--renders` is a render folder holding poses/ and stills/ (default
art/review/bell_model_v1; desk_render.sh jobs write them elsewhere). Writes
apps/game-web/public/assets/characters/bell/bell-alpha-atlas-v1.png and
bell-alpha-portrait-v1.png, and prints the presentation values (world size, anchor,
bytes) to copy into bell.character.presentation.json.
"""

import argparse
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "apps/game-web/public/assets/characters/bell"

# Atlas order, four to a row (bell.character.presentation.json clips index these).
FRAMES = (
    "idle", "idle_b", "glide", "boost",
    "toll_rear", "toll_strike", "lidfall", "peal",
    "shard_aim", "shard_fire", "shard_gone", "knell_apex",
    "knell_drop", "tumble", "dunked_hit", "wake",
)
COLUMNS = 4
RENDER_PX = 480
RENDER_METRES = 3.8
# Every pose fits between these rows of the 480 px renders.
CROP = (0, 40, 480, 440)
FRAME = (192, 160)
WORLD_UNITS_PER_METRE = 3.72
# The aim pivot (1 m up, the eye) is 0.1 m above the render target, and 3.42 units above the
# fighter's position at runtime.
PIVOT_ABOVE_TARGET_METRES = 0.1
PIVOT_HEIGHT_UNITS = 3.42


def atlas(poses: Path) -> None:
    rows = (len(FRAMES) + COLUMNS - 1) // COLUMNS
    sheet = Image.new("RGBA", (FRAME[0] * COLUMNS, FRAME[1] * rows), (0, 0, 0, 0))
    for index, name in enumerate(FRAMES):
        pose = Image.open(poses / f"{name}_game.png").convert("RGBA").crop(CROP)
        frame = pose.resize(FRAME, Image.LANCZOS)
        sheet.paste(frame, ((index % COLUMNS) * FRAME[0], (index // COLUMNS) * FRAME[1]))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "bell-alpha-atlas-v1.png"
    sheet.save(path, optimize=True)

    units_per_px = RENDER_METRES / RENDER_PX * WORLD_UNITS_PER_METRE
    width = (CROP[2] - CROP[0]) * units_per_px
    height = (CROP[3] - CROP[1]) * units_per_px
    pivot_from_bottom = CROP[3] - (RENDER_PX / 2 - PIVOT_ABOVE_TARGET_METRES / RENDER_METRES * RENDER_PX)
    anchor_y = (pivot_from_bottom * units_per_px - PIVOT_HEIGHT_UNITS) / height
    print(f"atlas {sheet.size[0]}x{sheet.size[1]}, {path.stat().st_size} bytes")
    print(f"  worldWidth {width:.2f}, worldHeight {height:.2f}, anchorX 0.5, anchorY {anchor_y:.3f}")


def portrait(stills: Path) -> None:
    # The eye in its socket, from the game-camera idle still.
    hero = Image.open(stills / "idle_game.png").convert("RGBA")
    face = hero.crop(FACE_BOX).resize((256, 256), Image.LANCZOS)
    path = OUT / "bell-alpha-portrait-v1.png"
    face.save(path, optimize=True)
    print(f"portrait 256x256, {path.stat().st_size} bytes")


# The eye socket in the 900 px idle_game still (bell_model_v1.py render_stills).
FACE_BOX = (410, 340, 600, 530)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--renders", type=Path, default=ROOT / "art/review/bell_model_v1")
    args = parser.parse_args()
    atlas(args.renders / "poses")
    portrait(args.renders / "stills")
