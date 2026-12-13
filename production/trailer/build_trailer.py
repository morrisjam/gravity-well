#!/usr/bin/env python3
"""Builds the Gravity Well trailer from trailer.json (the edit) and inputs.json (this machine's files).

  python build_trailer.py check                     validate the edit against the real files
  python build_trailer.py build [--draft]           render out/gravity_well_trailer.mp4
  python build_trailer.py sheet SOURCE START SECS   timestamped frames, for picking trim points
  python build_trailer.py review                    contact sheet of the finished trailer

Needs Python 3.9+, numpy, Pillow and ffmpeg (imageio-ffmpeg's copy, $FFMPEG, or PATH).
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
RATE = 48000
SAFE = 0.05  # title-safe margin on every side


def find_ffmpeg():
    if os.environ.get("FFMPEG"):
        return os.environ["FFMPEG"]
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        found = shutil.which("ffmpeg")
        if not found:
            sys.exit("ffmpeg not found: install imageio-ffmpeg, or set FFMPEG")
        return found


FFMPEG = find_ffmpeg()


def ff(*args):
    result = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-y", *map(str, args)], capture_output=True)
    log = result.stderr.decode("utf-8", "replace")
    if result.returncode:
        sys.exit(f"ffmpeg failed:\n{log[-3000:]}")
    return log


def duration(path):
    log = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True).stderr.decode("utf-8", "replace")
    match = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    return int(match[1]) * 3600 + int(match[2]) * 60 + float(match[3]) if match else 0.0


class Edit:
    def __init__(self, edit_path, inputs_path, out):
        self.cfg = json.loads(Path(edit_path).read_text(encoding="utf-8"))
        if not Path(inputs_path).exists():
            sys.exit(f"{inputs_path} is missing: copy inputs.example.json to inputs.json and set the paths")
        inputs = json.loads(Path(inputs_path).read_text(encoding="utf-8"))
        root = Path(inputs_path).resolve().parent
        self.assets = root / inputs["assets"]
        self.sources = {name: root / path for name, path in inputs["sources"].items()}
        self.out = Path(out)
        self.fps = self.cfg["fps"]
        self.size = (self.cfg["width"], self.cfg["height"])
        self.bar = 60 / self.cfg["bpm"] * self.cfg["beats_per_bar"]
        # Cuts are rounded to frames from the running total, so rounding never drifts off the beat.
        clock = 0.0
        self.shots = []
        for shot in self.cfg["shots"]:
            first = round(clock * self.fps)
            clock += shot["seconds"] if "seconds" in shot else shot["bars"] * self.bar
            self.shots.append({**shot, "first": first, "frames": round(clock * self.fps) - first})
        self.by_id = {shot["id"]: shot for shot in self.shots}
        self.frames = sum(shot["frames"] for shot in self.shots)
        self.length = self.frames / self.fps

    def start(self, shot):
        return shot["first"] / self.fps

    def at(self, shot, source_time):
        """Trailer time at which a moment of the shot's source is on screen."""
        return self.start(shot) + (source_time - shot["in"]) / shot.get("speed", 1)

    def title_span(self, title):
        shot = self.by_id[title["shot"]]
        last = self.by_id[title.get("until", title["shot"])]
        begin = self.start(shot) + title.get("start", 0.06)
        end = self.start(shot) + title["end"] if "end" in title else self.start(last) + last["frames"] / self.fps
        return begin, end

    def sounds(self, shot):
        for name, when, gain in shot.get("sfx", []):
            yield self.assets / "audio/sfx" / f"{name}.mp3", when, gain, False
        for name, when, gain in shot.get("voice", []):
            yield self.assets / "audio" / f"{name}.mp3", when, gain, True


def check(edit):
    problems = []
    lengths = {}
    for name in sorted({shot["source"] for shot in edit.shots}):
        path = edit.sources.get(name)
        if path is None or not path.is_file():
            problems.append(f"source '{name}' is missing: {path}")
        else:
            lengths[name] = duration(path)
    if len(edit.by_id) != len(edit.shots):
        problems.append("shot ids must be unique")
    for shot in edit.shots:
        seconds = shot["frames"] / edit.fps * shot.get("speed", 1)
        end = shot["in"] + seconds
        have = lengths.get(shot["source"])
        if have and not shot.get("still") and end > have + 0.001:
            problems.append(f"{shot['id']}: needs {shot['source']} up to {end:.2f}s, which ends at {have:.2f}s")
        for mask in shot.get("mask", []):
            if mask not in edit.cfg["masks"]:
                problems.append(f"{shot['id']}: unknown mask '{mask}'")
        for path, when, _, _ in edit.sounds(shot):
            if not path.is_file():
                problems.append(f"{shot['id']}: no sound {path}")
            if not shot["in"] <= when <= end:
                problems.append(f"{shot['id']}: sound {path.stem} at {when} is outside the trim {shot['in']}-{end:.2f}")
    for cue in edit.cfg["music"]:
        path = edit.assets / cue["file"]
        if not path.is_file():
            problems.append(f"no music {path}")
        elif cue["in"] + cue["bars"] * edit.bar + cue.get("tail", 0) > duration(path):
            problems.append(f"music at bar {cue['at_bar']} runs past the end of {path.name}")
    for title in edit.cfg["titles"]:
        for key in ("shot", "until"):
            if key in title and title[key] not in edit.by_id:
                problems.append(f"title '{title['main']}': no shot '{title[key]}'")
                break
        else:
            begin, end = edit.title_span(title)
            if end - begin < 0.7:
                problems.append(f"title '{title['main']}' is only up for {end - begin:.2f}s")
            image, box = draw_title(edit, title)
            width, height = image.size
            if box[0] < width * SAFE or box[2] > width * (1 - SAFE) or box[1] < height * SAFE or box[3] > height * (1 - SAFE):
                problems.append(f"title '{title['main']}' leaves the title-safe area: {box}")
    for shot in edit.shots:
        print(f"{edit.start(shot):6.2f}s {shot['frames'] / edit.fps:5.2f}s  {shot['id']:16} {shot['source']} @ {shot['in']}")
    print(f"{edit.length:6.2f}s total, {edit.frames} frames")
    if problems:
        sys.exit("\n".join(["", "PROBLEMS"] + problems))
    print("OK")


# ---------------------------------------------------------------- titles

def tracked(text, font, tracking):
    """Text as a greyscale mask with letter spacing, kept to the glyphs' own kerning."""
    width = int(font.getlength(text) + tracking * len(text)) + 40
    ascent, descent = font.getmetrics()
    mask = Image.new("L", (width, ascent + descent + 20))
    draw = ImageDraw.Draw(mask)
    for i, letter in enumerate(text):
        x = font.getlength(text[: i + 1]) - font.getlength(letter) + tracking * i
        draw.text((20 + x, 10), letter, font=font, fill=255)
    return mask.crop(mask.getbbox())


def gradient(size):
    """The wordmark's pink to white to lilac."""
    stops = np.array([[255, 190, 236], [255, 255, 255], [214, 196, 255]], float)
    x = np.linspace(0, 2, size[0])
    row = np.stack([np.interp(x, [0, 1, 2], stops[:, c]) for c in range(3)], axis=1)
    return Image.fromarray(np.broadcast_to(row, (size[1], size[0], 3)).astype("uint8"))


def draw_title(edit, title):
    width, height = edit.size
    scale = height / 1080
    fonts = edit.assets / "fonts"
    address = title.get("style") == "address"
    image = Image.new("RGBA", edit.size)
    kicker = None
    size = 46 if address else 62
    # Leave the HUD corners clear: captions live between the two pilots' portraits.
    limit = width * (0.62 if address else 0.48)
    while True:
        main = tracked(title["main"], ImageFont.truetype(str(fonts / "Syncopate-700.woff2"), round(size * scale)), size * 0.09 * scale)
        if main.width <= limit:
            break
        size -= 1
    if "kicker" in title:
        kicker = tracked(title["kicker"], ImageFont.truetype(str(fonts / "BarlowCondensed-700.woff2"), round(36 * scale)), 9 * scale)
    centre = height * (0.15 if title.get("place") == "top" else 0.888)
    top = centre - main.height / 2
    parts = [(main, (width - main.width) // 2, round(top), gradient(main.size))]
    if kicker:
        parts.append((kicker, (width - kicker.width) // 2, round(top - kicker.height - 24 * scale), Image.new("RGB", kicker.size, (255, 170, 232))))
    box = (min(x for _, x, _, _ in parts), min(y for _, _, y, _ in parts),
           max(x + m.width for m, x, _, _ in parts), max(y + m.height for m, _, y, _ in parts))
    # A soft dark pool keeps the words readable over the bright well.
    pool = Image.new("L", edit.size)
    strength = title.get("scrim", 0.8 if address else 0.6)
    draw = ImageDraw.Draw(pool)
    if strength > 0.9:
        draw.rectangle((0, box[1] - 30 * scale, width, height), fill=round(255 * strength))
    else:
        draw.rounded_rectangle((box[0] - 50 * scale, box[1] - 26 * scale, box[2] + 50 * scale, box[3] + 26 * scale), 50 * scale, fill=round(255 * strength))
    pool = pool.filter(ImageFilter.GaussianBlur(34 * scale))
    image.paste(Image.new("RGBA", edit.size, (6, 2, 16, 255)), mask=pool)
    image.putalpha(pool)
    for mask, x, y, fill in parts:
        glow = Image.new("L", edit.size)
        glow.paste(mask, (x, y))
        soft = glow.filter(ImageFilter.GaussianBlur(12 * scale)).point(lambda v: v * 0.55)
        image.alpha_composite(Image.merge("RGBA", (*Image.new("RGB", edit.size, (190, 90, 255)).split(), soft)))
        image.alpha_composite(Image.merge("RGBA", (*fill.split(), mask)), (x, y))
    return image, box


# ---------------------------------------------------------------- picture

def titles_in(edit, shot):
    """Titles on screen during a shot, as (title, begin, end) in the shot's own time."""
    start, seconds = edit.start(shot), shot["frames"] / edit.fps
    for title in edit.cfg["titles"]:
        begin, end = (t - start for t in edit.title_span(title))
        if begin < seconds - 0.001 and end > 0.001:
            yield title, begin, end


def render_shot(edit, shot, path, draft):
    width, height = edit.size
    seconds = shot["frames"] / edit.fps
    speed = shot.get("speed", 1)
    source = edit.sources[shot["source"]]
    chain = []
    if shot.get("still"):
        before = ["-loop", 1, "-framerate", edit.fps, "-t", seconds + 0.5, "-i", source]
    else:
        before = ["-ss", shot["in"], "-t", seconds * speed + 0.5, "-i", source]
        chain += [f"setpts=(PTS-STARTPTS)/{speed}", f"fps={edit.fps}"]
    for name in shot.get("mask", []):
        x, y, w, h = edit.cfg["masks"][name]
        chain.append(f"delogo=x={x}:y={y}:w={w}:h={h}")
    if "crop" in shot:
        x, y, w, h = shot["crop"]
        chain.append(f"crop={w}:{h}:{x}:{y}")
    # Game captures are full-range BT.601 and the film is limited BT.709: deliver one space.
    chain.append(f"scale={width}:{height}:flags=lanczos:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1")
    if "push" in shot:
        chain.append(f"scale=w='2*trunc({width}*(1+{shot['push']}*n/{shot['frames']})/2)':h=-2:eval=frame:flags=bicubic,"
                     f"crop={width}:{height}")
    if "flash" in shot:
        chain.append(f"fade=t=in:st=0:d={shot['flash']}:color=0xF4E6FF")
    graph, last, pngs = [f"[0:v]{','.join(chain)}[v]"], "v", []
    for i, (title, begin, end) in enumerate(titles_in(edit, shot), 1):
        png = path.with_name(f"{path.stem}_title{i}.png")
        draw_title(edit, title)[0].save(png)
        shown = max(0, begin)
        pngs += ["-loop", 1, "-framerate", edit.fps, "-t", f"{min(end, seconds) - shown:.4f}", "-i", png]
        look = "scale=out_range=tv:out_color_matrix=bt709,format=yuva420p"
        # A title that carries over a cut fades only at its own ends.
        if begin >= 0:
            look += ",fade=t=in:st=0:d=0.14:alpha=1"
        if end <= seconds + 0.001 and "fade_out" not in shot:
            look += f",fade=t=out:st={end - shown - 0.1:.4f}:d=0.1:alpha=1"
        graph.append(f"[{i}:v]{look},setpts=PTS+{shown:.4f}/TB[t{i}]")
        graph.append(f"[{last}][t{i}]overlay=x=0:y='18*pow(max(0,1-(t-({begin:.4f}))/0.28),3)':eof_action=pass:format=yuv420[o{i}]")
        last = f"o{i}"
    if "fade_out" in shot:
        graph.append(f"[{last}]fade=t=out:st={seconds - shot['fade_out']}:d={shot['fade_out']}[end]")
        last = "end"
    ff(*before, *pngs, "-filter_complex", ";".join(graph), "-map", f"[{last}]", "-frames:v", shot["frames"], "-r", edit.fps,
       "-c:v", "libx264", "-preset", "veryfast", "-crf", 20 if draft else 8,
       "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
       "-video_track_timescale", 60000, path)


# ---------------------------------------------------------------- sound

def decode(path, start=0.0, seconds=None):
    args = [FFMPEG, "-v", "error", "-ss", str(start)]
    if seconds:
        args += ["-t", str(seconds)]
    args += ["-i", str(path), "-vn", "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(args, capture_output=True, check=True).stdout, "<f4").reshape(-1, 2).copy()


def ramp(samples, fade_in, fade_out):
    for seconds, edge in ((fade_in, 0), (fade_out, 1)):
        count = min(int(seconds * RATE), len(samples))
        if count:
            curve = np.sin(np.linspace(0, np.pi / 2, count))[:, None]
            if edge:
                samples[-count:] *= curve[::-1]
            else:
                samples[:count] *= curve
    return samples


def mix(edit, path):
    total = int(edit.length * RATE)
    music, effects = np.zeros((total, 2)), np.zeros((total, 2))
    duck = np.zeros(total)  # decibels taken off the music under voices

    def lay(bus, samples, when, gain):
        first = round(when * RATE)
        samples = samples[: max(0, total - first)]
        bus[first:first + len(samples)] += samples * 10 ** (gain / 20)

    join = 0.012  # overlap that hides a music edit on the downbeat
    for cue in edit.cfg["music"]:
        tail = cue.get("tail", join)
        samples = decode(edit.assets / cue["file"], cue["in"], cue["bars"] * edit.bar + tail)
        lay(music, ramp(samples, join, tail), cue["at_bar"] * edit.bar, cue["gain_db"])
    for shot in edit.shots:
        if "audio" in shot:
            samples = ramp(decode(edit.sources[shot["source"]], shot["in"], shot["frames"] / edit.fps), 0.01, shot.get("fade_out", 0.05))
            lay(effects, samples, edit.start(shot), shot["audio"])
        for file, when, gain, voice in edit.sounds(shot):
            samples = decode(file)
            begin = edit.at(shot, when)
            lay(effects, samples, begin, gain)
            if voice:
                span = slice(max(0, int((begin - 0.08) * RATE)), int((begin + len(samples) / RATE) * RATE))
                duck[span] = 7
    smooth = int(0.12 * RATE)
    duck = np.convolve(duck, np.ones(smooth) / smooth, "same")
    master = music * 10 ** (-duck[:, None] / 20) + effects
    ramp(master, 0.005, 1.8)
    master *= 0.7 / max(1e-6, np.abs(master).max())
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((master * 32767).astype("<i2").tobytes())


def build(edit, draft):
    check(edit)
    work = edit.out / "work"
    work.mkdir(parents=True, exist_ok=True)
    listing = []
    for i, shot in enumerate(edit.shots):
        print("shot", shot["id"], flush=True)
        path = work / f"{i:02d}_{shot['id']}.mp4"
        render_shot(edit, shot, path, draft)
        listing.append(f"file '{path.name}'")
    (work / "shots.txt").write_text("\n".join(listing), encoding="utf-8")
    print("sound", flush=True)
    mix(edit, work / "mix.wav")
    target = f"loudnorm=I={edit.cfg['loudness_lufs']}:TP={edit.cfg['true_peak_db']}:LRA=11"
    log = ff("-i", work / "mix.wav", "-af", f"{target}:print_format=json", "-f", "null", "-")
    seen = json.loads(log[log.rindex("{"): log.rindex("}") + 1])
    loud = (f"{target}:measured_I={seen['input_i']}:measured_TP={seen['input_tp']}:measured_LRA={seen['input_lra']}"
            f":measured_thresh={seen['input_thresh']}:offset={seen['target_offset']},aresample={RATE}")

    print("encode", flush=True)
    movie = edit.out / ("gravity_well_trailer_draft.mp4" if draft else "gravity_well_trailer.mp4")
    ff("-f", "concat", "-safe", 0, "-i", work / "shots.txt", "-i", work / "mix.wav",
       "-map", "0:v", "-map", "1:a", "-af", loud,
       "-vf", "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709", "-frames:v", edit.frames,
       "-c:v", "libx264", "-preset", "veryfast" if draft else "slow", "-crf", 24 if draft else 17, "-profile:v", "high", "-pix_fmt", "yuv420p",
       "-g", edit.fps * 2, "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
       "-c:a", "aac", "-b:a", "256k", "-t", f"{edit.length:.4f}", "-movflags", "+faststart", movie)
    print(movie)


def sheet(edit, source, start, seconds, target, count=40, columns=5):
    step = seconds / count
    ff("-ss", start, "-t", seconds, "-i", source, "-frames:v", 1, "-q:v", 3, "-vf",
       f"fps={1 / step:.6f},scale=480:-2,tile={columns}x{math.ceil(count / columns)}:padding=4", target)
    image = Image.open(target)
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(edit.assets / "fonts" / "BarlowCondensed-700.woff2"), 26)
    wide, high = image.width // columns, image.height // math.ceil(count / columns)
    for i in range(count):
        at = (i % columns * wide + 8, i // columns * high + 8)
        draw.text(at, f"{start + (i + 0.5) * step:.2f}", fill="yellow", stroke_width=2, stroke_fill="black",
                  font=font)
    image.save(target, quality=88)
    print(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check", "build", "sheet", "review"])
    parser.add_argument("args", nargs="*")
    parser.add_argument("--edit", default=HERE / "trailer.json")
    parser.add_argument("--inputs", default=HERE / "inputs.json")
    parser.add_argument("--out", default=HERE / "out")
    parser.add_argument("--draft", action="store_true", help="faster, rougher encode under a _draft name")
    options = parser.parse_args()
    edit = Edit(options.edit, options.inputs, options.out)
    edit.out.mkdir(parents=True, exist_ok=True)
    if options.command == "check":
        check(edit)
    elif options.command == "build":
        build(edit, options.draft)
    elif options.command == "sheet":
        if len(options.args) != 3:
            parser.error("sheet needs SOURCE START SECS")
        name, start, seconds = options.args
        sheet(edit, edit.sources[name], float(start), float(seconds), edit.out / f"sheet_{name}.jpg")
    else:
        movie = edit.out / ("gravity_well_trailer_draft.mp4" if options.draft else "gravity_well_trailer.mp4")
        sheet(edit, movie, 0, duration(movie), edit.out / "review.jpg", count=60, columns=6)


if __name__ == "__main__":
    main()
