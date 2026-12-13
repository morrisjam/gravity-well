"""The Abyssal's sprite atlas, sprite portrait and pilot-card stand-in.

The Abyssal plays as its rigged model (abyssal_model_v1.py). The sprite atlas is the
fallback the game shows while the model loads and with Settings > Fighters: Sprites, as
for Vanguard and the Hollow. It is composed from the model pass's game-camera pose
renders rather than drawn, so it matches the model exactly.

The pose renders are orthographic, 3.6 m across 480 px, looking at (0, -0.08, 0.95) from
the game camera (abyssal_model_v1.py render_poses). The runtime draws the model at 3.72
world units a metre with its 1 m aim pivot 3.42 units above the fighter's position
(fighterRig.ts), so the atlas frames carry the same scale and anchor.

    python3 art/source/abyssal_sprite_v1.py

writes apps/game-web/public/assets/characters/abyssal/abyssal-alpha-atlas-v1.png and
abyssal-alpha-portrait-v1.png, and art/review/abyssal_model_v1/standin.jpg,
and prints the presentation values (world size, anchor, bytes) to copy into
abyssal.character.presentation.json.
"""

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
POSES = ROOT / "art/review/abyssal_model_v1/poses"
STILLS = ROOT / "art/review/abyssal_model_v1/stills"
CONCEPT = ROOT / "art/reference/abyssal/concept-abyssal-b.jpg"
OUT = ROOT / "apps/game-web/public/assets/characters/abyssal"
# Keep the historic concept crop out of the shipped Inkscape portrait set.
PILOT = ROOT / "art/review/abyssal_model_v1"

# Atlas order, four to a row (abyssal.character.presentation.json clips index these).
FRAMES = (
    "idle", "swim_open", "swim_shut", "boost",
    "lash_coil", "lash_strike", "bud", "burst",
    "reel_rear", "reel_shoot", "reel_haul", "embrace_open",
    "embrace_drive", "tumble", "dunked_hit", "recover_fire",
)
COLUMNS = 4
RENDER_PX = 480
RENDER_METRES = 3.6
# Every pose fits between these rows of the 480 px renders.
CROP = (0, 40, 480, 440)
FRAME = (192, 160)
WORLD_UNITS_PER_METRE = 3.72
# The aim pivot (1 m up) sits 0.05 m above the render target, and 3.42 units above the
# fighter's position at runtime.
PIVOT_ABOVE_TARGET_METRES = 0.05
PIVOT_HEIGHT_UNITS = 3.42


def atlas() -> None:
    rows = (len(FRAMES) + COLUMNS - 1) // COLUMNS
    sheet = Image.new("RGBA", (FRAME[0] * COLUMNS, FRAME[1] * rows), (0, 0, 0, 0))
    for index, name in enumerate(FRAMES):
        pose = Image.open(POSES / f"{name}_game.png").convert("RGBA").crop(CROP)
        frame = pose.resize(FRAME, Image.LANCZOS)
        sheet.paste(frame, ((index % COLUMNS) * FRAME[0], (index // COLUMNS) * FRAME[1]))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "abyssal-alpha-atlas-v1.png"
    sheet.save(path, optimize=True)

    units_per_px = RENDER_METRES / RENDER_PX * WORLD_UNITS_PER_METRE
    width = (CROP[2] - CROP[0]) * units_per_px
    height = (CROP[3] - CROP[1]) * units_per_px
    pivot_from_bottom = CROP[3] - (RENDER_PX / 2 - PIVOT_ABOVE_TARGET_METRES / RENDER_METRES * RENDER_PX)
    anchor_y = (pivot_from_bottom * units_per_px - PIVOT_HEIGHT_UNITS) / height
    print(f"atlas {sheet.size[0]}x{sheet.size[1]}, {path.stat().st_size} bytes")
    print(f"  worldWidth {width:.2f}, worldHeight {height:.2f}, anchorX 0.5, anchorY {anchor_y:.3f}")


def portrait() -> None:
    # The eye cluster and crown from the game-camera hero still.
    hero = Image.open(STILLS / "hero_game.png").convert("RGBA")
    face = hero.crop((170, 230, 570, 630)).resize((256, 256), Image.LANCZOS)
    path = OUT / "abyssal-alpha-portrait-v1.png"
    face.save(path, optimize=True)
    print(f"portrait 256x256, {path.stat().st_size} bytes")


def pilot_standin() -> None:
    # Like the other stand-ins, a crop of the concept art: the eye cluster under the mantle.
    concept = Image.open(CONCEPT).convert("RGB")
    face = concept.crop((630, 110, 1110, 590)).resize((240, 240), Image.LANCZOS)
    PILOT.mkdir(parents=True, exist_ok=True)
    path = PILOT / "standin.jpg"
    face.save(path, quality=86, optimize=True)
    print(f"pilot stand-in 240x240, {path.stat().st_size} bytes")


if __name__ == "__main__":
    atlas()
    portrait()
    pilot_standin()
