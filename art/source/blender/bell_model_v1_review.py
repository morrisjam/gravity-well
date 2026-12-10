"""Compose review sheets, clip strips, GIFs and the showcase video's frames for
bell_model_v1 from its Blender renders.

Run with the system Python (needs Pillow) after the renders (bell_model_v1.py
--stills --lineup --poses and --clips, locally or through desk_render.sh):
  python3 art/source/blender/bell_model_v1_review.py --renders DIR [--renders DIR ...] \
      --out DIR --work DIR
then encode the showcase with Blender's sequencer:
  blender -b --factory-startup --python art/source/blender/bell_model_v1.py -- \
      --encode --frames-dir WORK/showcase_frames --video-dir OUT

--renders: folders holding stills/, poses/ and clips/<clip>/{main,alt}/ (searched in order).
--out: the review deliverables: concept.png, cinematic.png, turnaround.png, idle_views.png,
  details.png, lineup.png, lineup_large.png, lineup_circles.png, gold_check.png, silhouette.png, poses.png, clip_strips.png, and
  clips/<clip>.gif and clips/<clip>_strip.png.
--work: bulky intermediates: showcase_frames/ (1920x1080 PNGs).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[3]
REPORTS = REPO_ROOT / "art" / "review" / "bell_model_v1"
CONCEPT = REPO_ROOT / "art" / "reference" / "concept" / "third_fighter" / "oracle_a.png"
# The opening cinematic's Bell turnaround (a desktop render, out of git); the sheet skips it if missing.
CINEMATIC_TURNAROUND = Path("/home/james/gwrev-render/bell/desk/turn/bell_turnaround.png")
LIGHT_BG = (106, 117, 144)
DARK_BG = (20, 26, 42)
STAGE_BG = (46, 52, 74)
LABEL = (232, 236, 244)
DIM = (170, 178, 196)
GOLD = (255, 217, 138)
PHASE_COLOURS = {"shut": (150, 150, 170), "open": (214, 170, 60), "settle": (120, 200, 140), "startup": (214, 170, 60), "active": (232, 84, 84), "recovery": (90, 150, 230), "hold": (120, 200, 140), "guard": (120, 200, 140), "range": (150, 150, 170)}
CLIP_NAMES = (
    "idle", "rest", "intro", "glide", "boost", "move_forward", "move_back", "move_up", "move_down", "launch", "dunk",
    "shard", "parry", "break", "helpless", "dunked", "recover", "chain_cycle",
)
TITLES = {
    "idle": "Idle", "rest": "Rest (round countdown)", "intro": "Intro: the lids open on Engage", "glide": "Glide",
    "boost": "Boost", "move_forward": "Move forward", "move_back": "Move back", "move_up": "Move up", "move_down": "Move down",
    "launch": "Launch: Toll", "dunk": "Dunk: Knell", "shard": "Special: Shard", "parry": "Parry: Lidfall", "break": "Break: Peal",
    "helpless": "Helpless", "dunked": "Dunked", "recover": "Recover", "chain_cycle": "Review: chain and cable cycle",
}
# Segment keys per clip in the metrics' "segments" table (the runtime's names).
SEGMENT_OF = {"launch": "launch", "dunk": "dunk", "shard": "special", "intro": "intro", "parry": "parry", "break": "break", "dunked": "dunked", "recover": "recover"}


def font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    names = ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") if bold else ("DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


class Renders:
    def __init__(self, roots: Sequence[Path]):
        self.roots = [Path(r) for r in roots]

    def find(self, relative: str) -> Path:
        for root in self.roots:
            path = root / relative
            if path.exists():
                return path
        raise FileNotFoundError(relative)

    def frames(self, clip: str, view: str = "main") -> List[Path]:
        for root in self.roots:
            folder = root / "clips" / clip / view
            if folder.is_dir():
                found = sorted(folder.glob("*.png"))
                if found:
                    return found
        return []


def on_background(image: Image.Image, background: Tuple[int, int, int]) -> Image.Image:
    canvas = Image.new("RGBA", image.size, background + (255,))
    canvas.alpha_composite(image.convert("RGBA"))
    return canvas.convert("RGB")


def grid(tiles: Sequence[Tuple[object, str]], columns: int, background: Tuple[int, int, int], *, title: str = "", scale: float = 1.0) -> Image.Image:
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
    if title:
        draw.text((16, 12), title, fill=LABEL, font=font(26))
    for index, (image, (_, label)) in enumerate(zip(images, tiles)):
        x = (index % columns) * width
        y = title_height + (index // columns) * (height + label_height)
        sheet.paste(on_background(image, background), (x + (width - image.width) // 2, y + (height - image.height) // 2))
        draw.text((x + 12, y + height + 4), label, fill=LABEL, font=font(20))
    return sheet


def concept_sheet(r: Renders) -> Image.Image:
    concept = Image.open(CONCEPT).convert("RGB")
    height = 900
    concept = concept.resize((round(concept.width * height / concept.height), height), Image.LANCZOS)
    views = [(r.find(f"stills/idle_{name}.png"), label) for name, label in (("game", "game camera"), ("front", "front"), ("three_quarter", "three-quarter"))]
    model = grid(views, 3, LIGHT_BG, scale=0.62)
    sheet = Image.new("RGB", (concept.width + model.width, max(height, model.height) + 52), LIGHT_BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((16, 12), "The Bell v1 (working name), cel shaded, in its idle: concept Oracle A beside the model", fill=LABEL, font=font(26))
    sheet.paste(concept, (0, 52))
    sheet.paste(model, (concept.width, 52 + (height - model.height) // 2))
    return sheet


def lineup_sheets(r: Renders) -> Tuple[Image.Image, Image.Image]:
    """The game-size row (1x, then 3x nearest and as a silhouette) and the large row."""
    report = json.loads(r.find("stills/lineup.json").read_text())
    order = report["order"]
    small = Image.open(r.find("stills/lineup_game.png")).convert("RGBA")
    alpha = small.getchannel("A")
    flat = Image.composite(Image.new("RGBA", small.size, (12, 14, 20, 255)), Image.new("RGBA", small.size, (226, 230, 238, 255)), alpha)
    tiles = [
        (on_background(small, DARK_BG).convert("RGBA"), f"in-game size: about {report['pxPerMetreAtGameSize']} px per metre (the match camera at its usual distance, 1080p)"),
        (on_background(small, DARK_BG).resize((small.width * 3, small.height * 3), Image.NEAREST).convert("RGBA"), "the same, 3x nearest"),
        (flat.resize((small.width * 3, small.height * 3), Image.NEAREST), "silhouette, 3x"),
    ]
    sheet = grid(tiles, 1, DARK_BG, title="Game camera lineup, left to right: " + ", ".join(order) + " (each at frame 1 of its idle)")
    large = on_background(Image.open(r.find("stills/lineup_game_x4.png")), LIGHT_BG)
    front = on_background(Image.open(r.find("stills/lineup_front.png")), LIGHT_BG)
    draw_l, draw_f = ImageDraw.Draw(large), ImageDraw.Draw(front)
    step = large.width / len(order)
    sizes = report["sizes"]
    for i, name in enumerate(order):
        info = sizes[name]
        text = f"{name}\n{info['width']:.2f} x {info['length']:.2f} x {info['height']:.2f} m\nreach {info['gameViewReachFromPivot']:.2f} m"
        for draw in (draw_l, draw_f):
            draw.multiline_text((i * step + 16, 16), text, fill=LABEL, font=font(24))
    out = Image.new("RGB", (large.width, large.height + front.height + 60), LIGHT_BG)
    ImageDraw.Draw(out).text((16, 14), "Lineup enlarged (4x game size): the game camera above, from the front below", fill=LABEL, font=font(28))
    out.paste(large, (0, 60))
    out.paste(front, (0, 60 + large.height))
    return sheet, out


def silhouette_sheet(r: Renders) -> Image.Image:
    far = Image.open(r.find("stills/far_game.png")).convert("RGBA")
    alpha = far.getchannel("A")
    flat = Image.new("RGBA", far.size, (0, 0, 0, 0))
    flat.paste(Image.new("RGBA", far.size, (12, 14, 20, 255)), mask=alpha)
    tiles = [
        (on_background(far, DARK_BG).convert("RGBA"), "game size, on the dark stage"),
        (far.resize((far.width * 3, far.height * 3), Image.NEAREST), "3x, nearest"),
        (Image.composite(flat, Image.new("RGBA", far.size, (226, 230, 238, 255)), alpha).resize((far.width * 3, far.height * 3), Image.NEAREST), "silhouette, 3x"),
    ]
    return grid(tiles, 3, DARK_BG, title="Far game camera: a trapezoid with a spiked crown, one gold eye, the censers below")


def cinematic_sheet(r: Renders) -> Optional[Image.Image]:
    """The opening's Bell turnaround above the game model from the same four views."""
    if not CINEMATIC_TURNAROUND.exists():
        print(f"skip cinematic.png: {CINEMATIC_TURNAROUND} missing")
        return None
    cine = Image.open(CINEMATIC_TURNAROUND).convert("RGB")
    views = (("front", "front"), ("three_quarter", "three-quarter"), ("side", "side"), ("back", "back"), ("below", "below"))
    model = grid([(r.find(f"stills/cine_{n}.png"), label) for n, label in views], len(views), LIGHT_BG)
    width = max(cine.width, model.width)
    model = model.resize((width, round(model.height * width / model.width)), Image.LANCZOS)
    cine = cine.resize((width, round(cine.height * width / cine.width)), Image.LANCZOS)
    sheet = Image.new("RGB", (width, cine.height + model.height + 104), LIGHT_BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((16, 12), "The opening cinematic's Bell (Cycles, 2026-12)", fill=LABEL, font=font(26))
    sheet.paste(cine, (0, 52))
    draw.text((16, 52 + cine.height + 12), "The game model v1 (EEVEE, cel shaded, bind pose) from the same views", fill=LABEL, font=font(26))
    sheet.paste(model, (0, cine.height + 104))
    return sheet


def lineup_circles_sheet(r: Renders) -> Image.Image:
    report = json.loads(r.find("stills/lineup.json").read_text())
    image = on_background(Image.open(r.find("stills/lineup_game_x4_circles.png")), DARK_BG)
    sizes = report["sizes"]
    out = Image.new("RGB", (image.width, image.height + 60), DARK_BG)
    text = "Collision circles at 4x game size: " + ", ".join(f"{n} {sizes[n]['collisionRadiusMetres']:.3f} m" for n in report["order"])
    ImageDraw.Draw(out).text((16, 14), text + " (radius 2.6 vs 2.25 units)", fill=LABEL, font=font(26))
    out.paste(image, (0, 60))
    return out


# Emissive accents: the Bell's pale white-gold against the Vanguard's amber.
SWATCHES = (
    ("Bell", (("glow", "#ffd98a"), ("eye", "#ffe29a"), ("energy", "#fff1c8"), ("halo", "#ffd98a"), ("trim", "#b09a66"))),
    ("Vanguard", (("glow", "#ffc23a"), ("eye", "#ffb51f"), ("energy", "#ffb02e"), ("halo", "#ff9a1a"), ("trim", "#ffb020"))),
)


def gold_check_sheet(r: Renders) -> Image.Image:
    game = on_background(Image.open(r.find("stills/gold_pair_game.png")), DARK_BG)
    large = on_background(Image.open(r.find("stills/gold_pair_x4.png")), DARK_BG)
    game3 = game.resize((game.width * 3, game.height * 3), Image.NEAREST)
    swatch_h = 150
    width = max(large.width, game3.width, 900)
    sheet = Image.new("RGB", (width, 60 + large.height + 40 + game3.height + 40 + swatch_h), DARK_BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((16, 14), "Gold check: the Bell's pale white-gold beside the Vanguard's amber", fill=LABEL, font=font(26))
    y = 60
    sheet.paste(large, (0, y))
    y += large.height + 6
    draw.text((16, y), "4x game size", fill=DIM, font=font(20))
    y += 34
    sheet.paste(game3, (0, y))
    y += game3.height + 6
    draw.text((16, y), "game size, 3x nearest", fill=DIM, font=font(20))
    y += 40
    for row, (name, colours) in enumerate(SWATCHES):
        yy = y + row * 70
        draw.text((16, yy + 18), name, fill=LABEL, font=font(22))
        for i, (role, hexcode) in enumerate(colours):
            x = 160 + i * 150
            draw.rectangle((x, yy, x + 60, yy + 56), fill=hexcode)
            draw.text((x + 68, yy + 6), role, fill=LABEL, font=font(18))
            draw.text((x + 68, yy + 30), hexcode, fill=DIM, font=font(16))
    return sheet


def write_gif(frames: List[Path], path: Path, fps: int = 24, size: int = 384) -> None:
    images = [on_background(Image.open(p), LIGHT_BG).resize((size, size), Image.LANCZOS) for p in frames]
    palette = images[len(images) // 2].quantize(colors=255, method=Image.MEDIANCUT)
    quantised = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]
    quantised[0].save(path, save_all=True, append_images=quantised[1:], duration=round(1000 / fps), loop=0, optimize=True)


def write_strip(frames: List[Path], path: Path, size: int = 200, columns: int = 12) -> Image.Image:
    step = max(1, round(len(frames) / columns))
    picks = frames[::step][:columns]
    tiles = [(p, f"f{int(p.stem)}") for p in picks]
    sheet = grid(tiles, len(tiles), LIGHT_BG, scale=size / Image.open(picks[0]).width)
    sheet.save(path)
    return sheet


# --- Showcase -------------------------------------------------------------------------


def phase_ranges(clip: str, metrics: Dict[str, object]) -> List[Tuple[str, Tuple[int, int]]]:
    key = SEGMENT_OF.get(clip)
    if key is None:
        return []
    seg = metrics["segments"][key]
    return [(name, tuple(seg[name])) for name in ("shut", "open", "settle", "startup", "active", "guard", "recovery", "hold", "range") if name in seg]


def showcase_frame(main: Path, alt: Optional[Path], clip: str, frame: int, frames: int, speed: str, notes: str, phases: List[Tuple[str, Tuple[int, int]]], index: int, total: int) -> Image.Image:
    canvas = Image.new("RGB", (1920, 1080), DARK_BG)
    canvas.paste(on_background(Image.open(main), STAGE_BG), (0, 0))
    draw = ImageDraw.Draw(canvas)
    x0 = 1110
    if alt is not None:
        canvas.paste(on_background(Image.open(alt), STAGE_BG), (x0 + 120, 48))
    draw.text((x0, 620), "THE BELL  model v1", fill=GOLD, font=font(26, True))
    draw.text((x0, 656), "working name; the zoner", fill=DIM, font=font(18))
    draw.text((x0, 706), TITLES.get(clip, clip), fill=LABEL, font=font(40, True))
    draw.text((x0, 760), f"BL_{clip}   frame {frame:>3} / {frames}   {speed}", fill=DIM, font=font(22))
    # Wrap the clip's notes.
    words, lines, line = notes.split(), [], ""
    for word in words:
        if len(line) + len(word) + 1 > 62:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        lines.append(line)
    for i, text in enumerate(lines[:5]):
        draw.text((x0, 806 + i * 28), text, fill=LABEL, font=font(20))
    # The gameplay phases as a bar with a cursor, when the clip has them.
    bar_x, bar_y, bar_w = x0, 960, 760
    if phases:
        for name, (a, b) in phases:
            xa = bar_x + bar_w * (a - 1) / max(1, frames - 1)
            xb = bar_x + bar_w * (b - 1) / max(1, frames - 1)
            draw.rectangle((xa, bar_y, xb, bar_y + 18), fill=PHASE_COLOURS.get(name, DIM))
            draw.text((xa + 4, bar_y + 22), name, fill=DIM, font=font(16))
    else:
        draw.rectangle((bar_x, bar_y, bar_x + bar_w, bar_y + 18), outline=DIM)
    cursor = bar_x + bar_w * (frame - 1) / max(1, frames - 1)
    draw.rectangle((cursor - 2, bar_y - 6, cursor + 2, bar_y + 24), fill=(255, 255, 255))
    draw.text((x0 + 120, 590), "second view", fill=DIM, font=font(16))
    draw.text((16, 1044), "game camera", fill=DIM, font=font(18))
    draw.text((1780, 1050), f"{index + 1}/{total}", fill=DIM, font=font(16))
    return canvas


# (clip, plays, half-speed replay)
SHOWCASE: Tuple[Tuple[str, int, bool], ...] = (
    ("rest", 1, False), ("intro", 1, True), ("idle", 2, False), ("glide", 1, False), ("boost", 2, False),
    ("move_forward", 1, False), ("move_back", 1, False), ("move_up", 1, False), ("move_down", 1, False),
    ("launch", 1, True), ("dunk", 1, True), ("shard", 1, True), ("parry", 1, True), ("break", 1, True),
    ("helpless", 1, False), ("dunked", 1, True), ("recover", 1, True), ("chain_cycle", 1, False),
)
HOLD = 8


def showcase(r: Renders, work: Path, metrics: Dict[str, object]) -> int:
    out = work / "showcase_frames"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    plan: List[Tuple[str, int, int, str]] = []
    for clip, plays, half in SHOWCASE:
        frames = r.frames(clip)
        if not frames:
            print(f"skip {clip}: no frames")
            continue
        count = len(frames)
        for _ in range(plays):
            plan += [(clip, f, count, "real time") for f in range(1, count + 1)]
        if half:
            plan += [(clip, f, count, "half speed") for f in range(1, count + 1) for _ in range(2)]
        plan += [(clip, count, count, "hold")] * HOLD
    notes = {name: info.get("notes", "") for name, info in metrics["clips"].items()}
    cache: Dict[Tuple[str, int, str], Path] = {}
    for index, (clip, frame, count, speed) in enumerate(plan):
        target = out / f"{index + 1:05d}.png"
        key = (clip, frame, speed)
        if key in cache:
            os.link(cache[key], target)
            continue
        main = r.frames(clip)[frame - 1]
        alts = r.frames(clip, "alt")
        alt = alts[frame - 1] if len(alts) >= frame else None
        showcase_frame(main, alt, clip, frame, count, speed, notes.get(clip, ""), phase_ranges(clip, metrics), index, len(plan)).save(target, compress_level=3)
        cache[key] = target
    print(f"showcase: {len(plan)} frames ({len(plan) / 24:.1f} s) in {out}")
    return len(plan)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--renders", action="append", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--skip-showcase", action="store_true")
    args = parser.parse_args()
    r = Renders([Path(p) for p in args.renders])
    out, work = Path(args.out), Path(args.work)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    metrics = json.loads((REPORTS / "bell_model_v1.metrics.json").read_text())
    concept_sheet(r).save(out / "concept.png")
    cinematic = cinematic_sheet(r)
    if cinematic is not None:
        cinematic.save(out / "cinematic.png")
    grid([(r.find(f"stills/rest_{v}.png"), v.replace("_", " ")) for v in ("front", "three_quarter", "side", "back")], 4, LIGHT_BG,
         title="The Bell v1 turnaround, bind pose (lids shut, shards in place)", scale=0.62).save(out / "turnaround.png")
    grid([(r.find(f"stills/idle_{v}.png"), v.replace("_", " ")) for v in ("game", "front", "three_quarter", "side", "back", "top")], 3, LIGHT_BG,
         title="The Bell v1 in its idle: game camera, front, three-quarter, side, back, top", scale=0.6).save(out / "idle_views.png")
    grid([(r.find(f"stills/detail_{n}.png"), label) for n, label in (("eye_open", "the eye, lids open"), ("eye_shut", "the eye, lids shut"), ("crest", "front crest"), ("back_crest", "back crest"), ("crown", "crown and spires"), ("underside", "the mouth, spine and cables"), ("censer", "a censer on its chain"), ("shard", "an orbiting shard"))], 3, LIGHT_BG,
         title="Details", scale=0.6).save(out / "details.png")
    small, large = lineup_sheets(r)
    small.save(out / "lineup.png")
    large.save(out / "lineup_large.png")
    lineup_circles_sheet(r).save(out / "lineup_circles.png")
    gold_check_sheet(r).save(out / "gold_check.png")
    silhouette_sheet(r).save(out / "silhouette.png")
    pose_names = [p.stem[: -len("_game")] for p in sorted(r.find("poses").glob("*_game.png"))]
    grid([(r.find(f"poses/{n}_game.png"), n.replace("_", " ")) for n in pose_names], 8, LIGHT_BG, title="Key poses at the game camera", scale=0.5).save(out / "poses.png")
    strips = []
    for clip in CLIP_NAMES:
        frames = r.frames(clip)
        if not frames:
            continue
        write_gif(frames, out / "clips" / f"{clip}.gif")
        strips.append((clip, write_strip(frames, out / "clips" / f"{clip}_strip.png")))
    if strips:
        width = max(im.width for _, im in strips)
        sheet = Image.new("RGB", (width, sum(im.height + 30 for _, im in strips)), LIGHT_BG)
        draw = ImageDraw.Draw(sheet)
        y = 0
        for clip, image in strips:
            draw.text((12, y + 4), f"BL_{clip}: {TITLES.get(clip, clip)}", fill=LABEL, font=font(22))
            sheet.paste(image, (0, y + 30))
            y += image.height + 30
        sheet.save(out / "clip_strips.png")
    if not args.skip_showcase:
        showcase(r, work, metrics)


if __name__ == "__main__":
    main()
