"""Compose review sheets and GIFs for abyssal_model_v1 from its Blender renders.

Run with the system Python (needs Pillow) after abyssal_model_v1.py:
  python3 art/source/blender/abyssal_model_v1_review.py

Writes into art/review/abyssal_model_v1/:
  concept.png (the chosen concept beside the model: game camera, front, three-quarter),
  views.png, rest.png, details.png, silhouette.png (the far game camera),
  sizes.png (beside Vanguard and the Hollow), poses.png,
  clips/<clip>.gif and clips/<clip>_strip.png, and clip_strips.png
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[3]
REVIEW_DIR = REPO_ROOT / "art" / "review" / "abyssal_model_v1"
STILLS_DIR = REVIEW_DIR / "stills"
POSES_DIR = REVIEW_DIR / "poses"
CLIPS_DIR = REVIEW_DIR / "clips"
CONCEPT = REPO_ROOT / "art" / "reference" / "abyssal" / "concept-abyssal-b.jpg"
# A mid slate keeps both the ink outlines and the shadow bands readable.
LIGHT_BG = (106, 117, 144)
DARK_BG = (20, 26, 42)
LABEL_LIGHT = (232, 236, 244)
LABEL_DARK = (205, 212, 226)
CLIP_NAMES = (
    "idle", "boost", "move_forward", "move_back", "move_up", "move_down", "launch", "dunk", "reel",
    "parry", "break", "helpless", "dunked", "recover", "tentacle_cycle",
)
POSE_NAMES = (
    "idle", "boost", "swim_open", "swim_shut", "back_shut", "lash_coil", "lash_loop", "lash_roll", "lash_strike", "lash_snap",
    "embrace_open", "embrace_clamp", "embrace_drive", "reel_rear", "reel_shoot", "reel_haul", "reel_in", "bud", "burst",
    "tumble", "dunked_hit", "recover_fire",
)
# Size comparison renders: ortho 3.6 m across 600 px, centred on the 1.0 m aim pivot.
SIZE_PX_PER_M = 600 / 3.6
GAMEPLAY_CIRCLE_M = 1.1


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
    tiles: Sequence[Tuple[object, str]],
    columns: int,
    background: Tuple[int, int, int],
    *,
    title: str = "",
    scale: float = 1.0,
) -> Image.Image:
    """Tiles are image paths or images, each with a label."""
    images = [(Image.open(item) if isinstance(item, Path) else item).convert("RGBA") for item, _ in tiles]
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


def concept_sheet() -> Image.Image:
    """The chosen concept beside the model in its idle, at the game camera and two views."""
    concept = Image.open(CONCEPT).convert("RGB")
    height = 900
    concept = concept.resize((round(concept.width * height / concept.height), height), Image.LANCZOS)
    views = [(STILLS_DIR / f"hero_{name}.png", label) for name, label in (("game", "game camera"), ("front", "front"), ("three_quarter", "three-quarter"))]
    model = grid(views, 3, LIGHT_BG, scale=0.62)
    sheet = Image.new("RGB", (concept.width + model.width, max(height, model.height) + 52), LIGHT_BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((16, 12), "Abyssal v1, cel shaded, in its idle: the chosen concept (Abyssal B) beside the model", fill=LABEL_LIGHT, font=font(26))
    sheet.paste(concept, (0, 52))
    sheet.paste(model, (concept.width, 52 + (height - model.height) // 2))
    return sheet


def silhouette_sheet() -> Image.Image:
    """The far game camera at about match size: cel shaded, and as a flat silhouette."""
    far = Image.open(STILLS_DIR / "far_game.png").convert("RGBA")
    alpha = far.getchannel("A")
    flat = Image.new("RGBA", far.size, (0, 0, 0, 0))
    flat.paste(Image.new("RGBA", far.size, (12, 14, 20, 255)), mask=alpha)
    tiles = [
        (on_background(far, DARK_BG).convert("RGBA"), "game size, on the dark stage"),
        (far.resize((far.width * 3, far.height * 3), Image.NEAREST), "3x, nearest"),
        (Image.composite(flat, Image.new("RGBA", far.size, (226, 230, 238, 255)), alpha).resize((far.width * 3, far.height * 3), Image.NEAREST), "silhouette, 3x"),
    ]
    return grid(tiles, 3, DARK_BG, title="Far game camera: arrowhead and fins, eye cluster, two hook-clubs, trailing tentacles, jets")


def sizes_sheet() -> Image.Image:
    """The three fighters alone from the same cameras, the 1.0 m pivot marked and the
    gameplay circle (1.1 m) drawn round it."""
    report = json.loads((REVIEW_DIR / "abyssal_model_v1.sizes.json").read_text())
    tiles = []
    for view in ("game", "front"):
        for name in ("Vanguard", "Hollow", "Abyssal"):
            image = on_background(Image.open(STILLS_DIR / f"size_{name}_{view}.png"), LIGHT_BG).convert("RGBA")
            draw = ImageDraw.Draw(image)
            cx, cy = image.width / 2, image.height / 2
            r = GAMEPLAY_CIRCLE_M * SIZE_PX_PER_M
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 196, 0, 255), width=2)
            draw.line((cx - 10, cy, cx + 10, cy), fill=(255, 196, 0, 255), width=2)
            draw.line((cx, cy - 10, cx, cy + 10), fill=(255, 196, 0, 255), width=2)
            info = report[name]
            label = f"{name} {view}: {info['width']:.2f} x {info['length']:.2f} x {info['height']:.2f} m, reach {info['gameViewReachFromPivot']:.2f} m"
            tiles.append((image, label))
    return grid(tiles, 3, LIGHT_BG, title="Size beside Vanguard and the Hollow, each at frame 1 of its idle (circle: 1.1 m round the 1.0 m aim pivot)", scale=0.9)


def clip_frames(name: str) -> List[Path]:
    return sorted((CLIPS_DIR / name).glob("*.png"))


def write_gif(name: str, fps: int = 24, size: int = 384) -> Path:
    frames = [on_background(Image.open(path), LIGHT_BG).resize((size, size), Image.LANCZOS) for path in clip_frames(name)]
    palette_source = frames[len(frames) // 2].quantize(colors=255, method=Image.MEDIANCUT)
    quantised = [frame.quantize(palette=palette_source, dither=Image.Dither.NONE) for frame in frames]
    path = CLIPS_DIR / f"{name}.gif"
    quantised[0].save(path, save_all=True, append_images=quantised[1:], duration=round(1000 / fps), loop=0, optimize=True)
    return path


def write_strip(name: str, step: int = 3, size: int = 200) -> Path:
    paths = clip_frames(name)[::step]
    tiles = [(path, f"f{int(path.stem)}") for path in paths]
    sheet = grid(tiles, len(tiles), LIGHT_BG, scale=size / 512)
    path = CLIPS_DIR / f"{name}_strip.png"
    sheet.save(path)
    return path


def main() -> None:
    concept_sheet().save(REVIEW_DIR / "concept.png")
    grid(
        [(STILLS_DIR / f"hero_{view}.png", view.replace("_", " ")) for view in ("game", "front", "three_quarter", "side", "top", "back")],
        3,
        LIGHT_BG,
        title="Abyssal v1, cel shaded, idle pose: game camera, front, three-quarter, side, top, back",
        scale=0.6,
    ).save(REVIEW_DIR / "views.png")
    grid(
        [(STILLS_DIR / f"rest_{view}.png", view.replace("_", " ")) for view in ("front", "three_quarter", "side", "back")],
        4,
        LIGHT_BG,
        title="Bind pose (modelling only; whips parted so the clubs clear), level with the mantle forward",
        scale=0.6,
    ).save(REVIEW_DIR / "rest.png")
    grid(
        [(STILLS_DIR / f"detail_{name}.png", label) for name, label in (("eyes", "eye cluster and etched crest"), ("club", "near hook-club"), ("jets", "jet nozzles from behind"), ("arrowhead", "arrowhead: fins and barbs"))],
        4,
        LIGHT_BG,
        title="Details",
        scale=0.6,
    ).save(REVIEW_DIR / "details.png")
    silhouette_sheet().save(REVIEW_DIR / "silhouette.png")
    sizes_sheet().save(REVIEW_DIR / "sizes.png")
    grid(
        [(POSES_DIR / f"{name}_game.png", name.replace("_", " ")) for name in POSE_NAMES],
        6,
        LIGHT_BG,
        title="Key poses at the game camera",
        scale=0.62,
    ).save(REVIEW_DIR / "poses.png")
    strips = []
    for name in CLIP_NAMES:
        if clip_frames(name):
            print(write_gif(name))
            strips.append(write_strip(name))
    if strips:
        images = [Image.open(path) for path in strips]
        width = max(im.width for im in images)
        sheet = Image.new("RGB", (width, sum(im.height + 30 for im in images)), LIGHT_BG)
        draw = ImageDraw.Draw(sheet)
        y = 0
        for name, image in zip([n for n in CLIP_NAMES if clip_frames(n)], images):
            draw.text((12, y + 4), name, fill=LABEL_LIGHT, font=font(22))
            sheet.paste(image, (0, y + 30))
            y += image.height + 30
        sheet.save(REVIEW_DIR / "clip_strips.png")


if __name__ == "__main__":
    main()
