"""Contact sheets for the pilot reviews (system python3 + PIL). Turntables are encoded by
review_pilots.py --mode encode (Blender's sequencer; homebox has no system ffmpeg).

    python3 review_sheets.py --src DIR --out /tmp/gwrev/opening/pilots [--pilots bell,seer] [--lineup] [--girls]

--lineup writes pilots_lineup.jpg (all four close-ups); --girls writes girls_compare.jpg (Bell and the
Seer side by side with their portraits, incl. the bare heads). DIR holds <id>_stills/ (closeup*.png, expr_*.png, turn_*.png) and <id>_tt/ (tt_####.png) for each
pilot, as written by review_pilots.py through desk_render.sh.
"""

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
REFS = {
    "vanguard": REPO / "art/reference/portraits/generated/vanguard-pilot/focused.jpg",
    "abyssal": REPO / "art/reference/portraits/generated/abyssal-pilot/focused.jpg",
    "bell": REPO / "art/reference/portraits/generated/bell-pilot/focused.jpg",    # approved 2D portrait (take 4)
    "seer": REPO / "art/reference/portraits/generated/seer-pilot/focused.jpg",    # approved 2D portrait (A take 2)
}
ARGS = sys.argv[1:]
SRC = Path(ARGS[ARGS.index("--src") + 1])
OUT = Path(ARGS[ARGS.index("--out") + 1])


def font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def label(im, text, size=28):
    d = ImageDraw.Draw(im)
    d.rectangle([0, im.height - size - 16, im.width, im.height], fill=(0, 0, 0))
    d.text((12, im.height - size - 10), text, fill=(235, 235, 235), font=font(size))
    return im


def sheets(pid):
    st = SRC / f"{pid}_stills"
    if not st.exists():
        return
    OUT.mkdir(parents=True, exist_ok=True)
    views = [("turn_front", "front"), ("turn_34", "three-quarter"), ("turn_side", "side"), ("turn_back", "back")]
    ims = [label(Image.open(st / f"{v}.png").convert("RGB"), t) for v, t in views if (st / f"{v}.png").exists()]
    if ims:
        w, h = ims[0].size
        c = Image.new("RGB", (w * len(ims), h))
        for k, im in enumerate(ims):
            c.paste(im, (k * w, 0))
        c.save(OUT / f"{pid}_turnaround.jpg", quality=92)
    cu = st / "closeup.png"
    if cu.exists():
        a = Image.open(cu).convert("RGB")
        if REFS[pid] is not None:
            ref = Image.open(REFS[pid]).convert("RGB")
            ref = ref.resize((round(ref.width * a.height / ref.height), a.height))
        else:
            ref = Image.new("RGB", (a.height // 2, a.height), (20, 20, 22))
        b = Image.open(st / "closeup_34.png").convert("RGB") if (st / "closeup_34.png").exists() else None
        parts = [label(ref, "reference: " + ("/".join(REFS[pid].parts[-2:]) if REFS[pid] else "none")), label(a, "CG close-up (Cycles)")] + ([label(b, "three-quarter, neutral")] if b else [])
        for extra, lab in (("closeup_noblindfold.png", "blindfold off (glow 0.35)"),
                           ("float_head.png", "floating: simulated hair + gown"), ("float_top.png", "floating, from above")):
            if (st / extra).exists():
                parts.append(label(Image.open(st / extra).convert("RGB"), lab))
        c = Image.new("RGB", (sum(p.width for p in parts), a.height))
        x = 0
        for p in parts:
            c.paste(p, (x, 0))
            x += p.width
        c.save(OUT / f"{pid}_closeup_vs_ref.jpg", quality=92)
    order = ["neutral", "blink", "brow_down", "brow_up", "jaw_open", "smile_cruel", "contempt", "contemplative",
             "eyes_closed", "serene", "calm", "focus", "flinch"]
    ims = [label(Image.open(st / f"expr_{k}.png").convert("RGB"), k, 24) for k in order if (st / f"expr_{k}.png").exists()]
    if ims:
        w, h = ims[0].size
        cols = 5 if len(ims) > 8 else 4
        rows = (len(ims) + cols - 1) // cols
        c = Image.new("RGB", (w * cols, h * rows))
        for k, im in enumerate(ims):
            c.paste(im, ((k % cols) * w, (k // cols) * h))
        c.save(OUT / f"{pid}_expressions.jpg", quality=92)


def encode(pid):
    tt = SRC / f"{pid}_tt"
    frames = sorted(tt.glob("tt_*.png")) if tt.exists() else []
    if not frames:
        return
    pat = str(tt / "tt_%04d.png")
    review = OUT / f"{pid}_turntable_review_1080p.mp4"
    share = OUT / f"{pid}_turntable_share_720p.mp4"
    # two turns so the clip isn't over in three seconds
    base = ["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "1", "-framerate", "24", "-i", pat]
    silent = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    subprocess.run(base + silent + ["-shortest", "-vf", "scale=1920:1080", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(review)], check=True)
    subprocess.run(base + silent + ["-shortest", "-vf", "scale=1280:720", "-c:v", "libx264", "-preset", "slow", "-crf", "28",
                                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", str(share)], check=True)


def lineup():
    """All four pilots' close-ups side by side (same review lights, camera relative to each head)."""
    names = {"vanguard": "Vanguard (Vigil)", "abyssal": "Abyssal", "bell": "Bell", "seer": "Seer"}
    ims = []
    for pid in ("vanguard", "abyssal", "bell", "seer"):
        f = SRC / f"{pid}_stills" / "closeup.png"
        if f.exists():
            ims.append(label(Image.open(f).convert("RGB"), names[pid], 30))
    if len(ims) < 2:
        return
    h = ims[0].height
    c = Image.new("RGB", (sum(i.width for i in ims), h))
    x = 0
    for im in ims:
        c.paste(im, (x, 0))
        x += im.width
    c.save(OUT / "pilots_lineup.jpg", quality=92)


def girls(tile=900):
    """girls_compare.jpg: Bell (top row) and the Seer (bottom row), each beside her approved portrait,
    under the same review lights and head-relative cameras: the front close-up, three-quarter, and
    the bare head (hair and blindfold hidden) from the front, three-quarter and in profile."""
    cols = [("closeup", "front close-up"), ("closeup_34", "three-quarter"), ("closeup_bare", "bare head (hair hidden), front"),
            ("closeup_bare_34", "bare head, three-quarter"), ("closeup_bare_side", "bare head, profile")]
    rows = []
    for pid, who in (("bell", "Bell (Carillon's pilot)"), ("seer", "Seer")):
        st = SRC / f"{pid}_stills"
        if not all((st / f"{c}.png").exists() for c, _ in cols):
            print("girls sheet: missing stills for", pid)
            return
        ref = Image.open(REFS[pid]).convert("RGB")
        ref = ref.resize((round(ref.width * tile / ref.height), tile))
        ims = [label(ref, f"{who}: approved portrait", 26)]
        for c, t in cols:
            im = Image.open(st / f"{c}.png").convert("RGB")
            ims.append(label(im.resize((round(im.width * tile / im.height), tile)), t, 26))
        rows.append(ims)
    w = max(sum(i.width for i in r) for r in rows)
    c = Image.new("RGB", (w, tile * len(rows)), (0, 0, 0))
    for j, r in enumerate(rows):
        x = 0
        for im in r:
            c.paste(im, (x, j * tile))
            x += im.width
    c.save(OUT / "girls_compare.jpg", quality=90)


PIDS = ARGS[ARGS.index("--pilots") + 1].split(",") if "--pilots" in ARGS else ("vanguard", "abyssal", "bell", "seer")
for pid in PIDS:
    sheets(pid)
if "--lineup" in ARGS:
    lineup()
if "--girls" in ARGS:
    girls()
print("sheets done ->", OUT)
