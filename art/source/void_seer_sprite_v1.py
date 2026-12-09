"""The Void Seer's sprite atlas and sprite portrait.

The Void Seer plays as its rigged model (blender/void_seer_model_v1.py). The sprite atlas is
the fallback the game shows while the model loads and with Settings > Fighters: Sprites, as
for the other three. It is composed from the model pass's game-camera pose renders rather
than drawn, so it matches the model exactly.

The pose renders (void_seer_model_v1.py --poses, `<pose>_game.png`) are orthographic, 3.6 m
across 480 px, looking at (0, -0.05, 1.0) from the game camera. The runtime draws the model
at 3.72 world units a metre with its 1 m aim pivot 3.42 units above the fighter's position
(fighterRig.ts), so the atlas frames carry the same scale and anchor.

    python3 art/source/void_seer_sprite_v1.py [--renders DIR]

`--renders` is a render folder holding poses/ and stills/ (default
art/review/void_seer_model_v1; desk_render.sh jobs write them elsewhere). Writes
apps/game-web/public/assets/characters/void_seer/void_seer-alpha-atlas-v1.png and
void_seer-alpha-portrait-v1.png, and prints the presentation values (world size, anchor,
bytes) to copy into void_seer.character.presentation.json.

The HUD has no pilot portrait for it: its pilot is undecided, so the pilot card shows the
no-signal face (src/view/pilotCards.ts).
"""

import argparse
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "apps/game-web/public/assets/characters/void_seer"

# Atlas order, four to a row (void_seer.character.presentation.json clips index these).
FRAMES = (
    "idle", "idle_b", "glide", "boost",
    "lunge_coil", "lunge_thrust", "veil", "lash_crack",
    "void_crouch", "void_smear", "void_arrive", "exec_rise",
    "exec_drive", "tumble", "gut_hit", "climb",
)
COLUMNS = 4
RENDER_PX = 480
RENDER_METRES = 3.6
# Nearly every pose fits between these rows of the 480 px renders: only the Execution's
# raised talon (exec_rise) and driven talon tip (exec_drive) are trimmed, a little.
CROP = (0, 32, 480, 432)
FRAME = (192, 160)
WORLD_UNITS_PER_METRE = 3.72
# The aim pivot (1 m up) is the render target's height, and 3.42 units above the fighter's
# position at runtime.
PIVOT_ABOVE_TARGET_METRES = 0.0
PIVOT_HEIGHT_UNITS = 3.42


def atlas(poses: Path) -> None:
    rows = (len(FRAMES) + COLUMNS - 1) // COLUMNS
    sheet = Image.new("RGBA", (FRAME[0] * COLUMNS, FRAME[1] * rows), (0, 0, 0, 0))
    for index, name in enumerate(FRAMES):
        pose = Image.open(poses / f"{name}_game.png").convert("RGBA").crop(CROP)
        frame = pose.resize(FRAME, Image.LANCZOS)
        sheet.paste(frame, ((index % COLUMNS) * FRAME[0], (index // COLUMNS) * FRAME[1]))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "void_seer-alpha-atlas-v1.png"
    sheet.save(path, optimize=True)

    units_per_px = RENDER_METRES / RENDER_PX * WORLD_UNITS_PER_METRE
    width = (CROP[2] - CROP[0]) * units_per_px
    height = (CROP[3] - CROP[1]) * units_per_px
    pivot_from_bottom = CROP[3] - (RENDER_PX / 2 - PIVOT_ABOVE_TARGET_METRES / RENDER_METRES * RENDER_PX)
    anchor_y = (pivot_from_bottom * units_per_px - PIVOT_HEIGHT_UNITS) / height
    print(f"atlas {sheet.size[0]}x{sheet.size[1]}, {path.stat().st_size} bytes")
    print(f"  worldWidth {width:.2f}, worldHeight {height:.2f}, anchorX 0.5, anchorY {anchor_y:.3f}")


def portrait(stills: Path) -> None:
    # The helm and its one great eye, from the game-camera idle still.
    hero = Image.open(stills / "idle_game.png").convert("RGBA")
    face = hero.crop(FACE_BOX).resize((256, 256), Image.LANCZOS)
    path = OUT / "void_seer-alpha-portrait-v1.png"
    face.save(path, optimize=True)
    print(f"portrait 256x256, {path.stat().st_size} bytes")


# The helm in the 900 px idle_game still (void_seer_model_v1.py render_stills).
FACE_BOX = (440, 190, 680, 430)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--renders", type=Path, default=ROOT / "art/review/void_seer_model_v1")
    args = parser.parse_args()
    atlas(args.renders / "poses")
    portrait(args.renders / "stills")
