"""Compose review sheets and GIFs for vanguard_model_v2 from its Blender renders.

Run with the system Python (needs Pillow) after vanguard_model_v2.py:
  python3 art/source/blender/vanguard_model_v2_review.py

Writes into art/review/vanguard_model_v2/:
  turnaround.png, face.png, lance.png, wing_states.png, poses.png, lineup.png,
  clips/<clip>.gif and clips/<clip>_strip.png
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[3]
REVIEW_DIR = REPO_ROOT / "art" / "review" / "vanguard_model_v2"
STILLS_DIR = REVIEW_DIR / "stills"
POSES_DIR = REVIEW_DIR / "poses"
CLIPS_DIR = REVIEW_DIR / "clips"
# A mid slate keeps both the ink outlines and the shadow bands readable.
LIGHT_BG = (106, 117, 144)
DARK_BG = (20, 26, 42)
LABEL_LIGHT = (232, 236, 244)
LABEL_DARK = (205, 212, 226)
CLIP_NAMES = ("idle", "glide", "boost", "launch", "parry", "dunk", "bastion", "break", "helpless", "dunked", "recover", "wing_cycle")


def font(size: int) -> ImageFont.ImageFont:
    for name in ("DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def on_background(image: Image.Image, background: Tuple[int, int, int]) -> Image.Image:
    canvas = Image.new("RGBA", image.size, background + (255,))
    canvas.alpha_composite(image.convert("RGBA"))
    return canvas.convert("RGB")


def grid(
    tiles: Sequence[Tuple[Path, str]],
    columns: int,
    background: Tuple[int, int, int],
    *,
    title: str = "",
    scale: float = 1.0,
) -> Image.Image:
    images = [Image.open(path).convert("RGBA") for path, _ in tiles]
    if scale != 1.0:
        images = [im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS) for im in images]
    width = max(im.width for im in images)
    height = max(im.height for im in images)
    label_height = 34
    title_height = 52 if title else 0
    rows = (len(images) + columns - 1) // columns
    sheet = Image.new("RGB", (width * columns, title_height + rows * (height + label_height)), background)
    draw = ImageDraw.Draw(sheet)
    text_colour = LABEL_DARK if background == DARK_BG else LABEL_LIGHT
    if title:
        draw.text((16, 12), title, fill=text_colour, font=font(26))
    for index, (image, (_, label)) in enumerate(zip(images, tiles)):
        x = (index % columns) * width
        y = title_height + (index // columns) * (height + label_height)
        sheet.paste(on_background(image, background), (x + (width - image.width) // 2, y + (height - image.height) // 2))
        draw.text((x + 12, y + height + 4), label, fill=text_colour, font=font(20))
    return sheet


def lineup_sheet() -> Image.Image:
    """Key poses from the game camera at roughly in-game size, on a game-dark background."""
    states = ("float", "glide", "launch_extend", "dunk_thrust", "guard", "wall")
    return grid(
        [(STILLS_DIR / f"lineup_{state}.png", state.replace("_", " ")) for state in states],
        len(states),
        DARK_BG,
        title="Game camera, about in-game size, cel shaded",
    )


def clip_frames(name: str) -> List[Path]:
    return sorted((CLIPS_DIR / name).glob("*.png"))


def write_gif(name: str, fps: int = 24, size: int = 384) -> Path:
    frames = [on_background(Image.open(path), LIGHT_BG).resize((size, size), Image.LANCZOS) for path in clip_frames(name)]
    palette_source = frames[len(frames) // 2].quantize(colors=255, method=Image.MEDIANCUT)
    quantised = [frame.quantize(palette=palette_source, dither=Image.Dither.NONE) for frame in frames]
    path = CLIPS_DIR / f"{name}.gif"
    quantised[0].save(path, save_all=True, append_images=quantised[1:], duration=round(1000 / fps), loop=0, optimize=True)
    return path


def write_strip(name: str, step: int = 4, size: int = 200) -> Path:
    paths = clip_frames(name)[::step]
    tiles = [(path, f"f{int(path.stem)}") for path in paths]
    sheet = grid(tiles, len(tiles), LIGHT_BG, scale=size / 512)
    path = CLIPS_DIR / f"{name}_strip.png"
    sheet.save(path)
    return path


def main() -> None:
    grid(
        [(STILLS_DIR / f"turnaround_{view}.png", view.replace("_", " ")) for view in ("front", "three_quarter", "side", "back")],
        4,
        LIGHT_BG,
        title="Vanguard v2, cel shaded - rest pose turnaround (modelling pose only; he never stands in game)",
    ).save(REVIEW_DIR / "turnaround.png")
    grid(
        [(STILLS_DIR / f"face_{view}.png", view.replace("_", " ")) for view in ("front", "three_quarter", "side")],
        3,
        LIGHT_BG,
        title="Helmet: sharp keel and chin, wide bulging lens eyes, swept fins",
        scale=0.75,
    ).save(REVIEW_DIR / "face.png")
    grid(
        [
            (STILLS_DIR / f"wing_{state}_{view}.png", f"{state} - {'game camera' if view == 'game' else 'his left'}")
            for view in ("game", "left")
            for state in ("cape", "spread", "guard", "wall")
        ],
        4,
        LIGHT_BG,
        title="Wing states: half cape, spread for flight, guard wrapped over the forearm, wall extended forward",
        scale=0.6,
    ).save(REVIEW_DIR / "wing_states.png")
    pose_names = ("float", "spread", "guard", "wall", "glide", "boost", "launch_chamber", "launch_extend", "dunk_chamber", "dunk_thrust")
    grid(
        [(POSES_DIR / f"{name}_{view}.png", f"{name} {view}") for view in ("game", "front", "left") for name in pose_names],
        len(pose_names),
        LIGHT_BG,
        title="Key poses (rows: game camera, front, his left)",
    ).save(REVIEW_DIR / "poses.png")
    lineup_sheet().save(REVIEW_DIR / "lineup.png")
    grid([(STILLS_DIR / "lance.png", "lance: haft with energy conduits, steel prongs, energy blade")], 1, LIGHT_BG, scale=0.7).save(REVIEW_DIR / "lance.png")
    for name in CLIP_NAMES:
        if clip_frames(name):
            print(write_gif(name))
            print(write_strip(name))


if __name__ == "__main__":
    main()
