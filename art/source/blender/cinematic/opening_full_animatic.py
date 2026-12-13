"""The first full opening animatic: every segment's latest picture, start to finish, on the
music master (opening_score_smooth_edit.mp3, 114.864 s).

Picture comes from each segment's delivered review video (or, for the RITE agent's own
beats, its 720p frames). Sound is the score at unity with each segment's own SFX laid
under it at the level that segment mixed them against the score. The SFX stems are
recovered from each segment's bed: where a bed is score + SFX (Vigil, Oil Lake, Sight),
the exact score excerpt it used is fitted and subtracted; the Bell and the Hollow wrote
their SFX alone; the RITE beats export theirs (opening_rite_edit.py --fx-stem).

No text: nothing is burned in (the logo is the only text). Labels live on the contact sheet.

  HB=/home/james/gwrev-render/bin/hb_blender
  $HB -b --factory-startup --python art/source/blender/cinematic/opening_rite_edit.py -- --bed-only --fx-stem ~/gwrev-render/opening/audio/rite_fx_stem.wav
  $HB -b --factory-startup --python art/source/blender/cinematic/opening_full_animatic.py -- --bed      # the mix only
  $HB -b --factory-startup --python art/source/blender/cinematic/opening_full_animatic.py              # mix + both MP4s
  $HB -b --factory-startup --python art/source/blender/cinematic/opening_full_animatic.py -- --seams   # join frames from the share MP4
  python3 art/source/blender/cinematic/opening_full_animatic.py --sheet                                 # contact sheet (Pillow)
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import opening_rite_timing as T  # noqa: E402

FPS = 24
RATE = 48000
R = Path.home() / "gwrev-render"
MUSIC = R / "music_opening"
SCORE = MUSIC / "opening_score_smooth_edit.mp3"
SCORE_LEN = 114.864
TAKE3 = MUSIC / "opening_score_take3_edit.mp3"
OUT = R / "opening"
DELIVER = OUT / "delivered"
NAME = "gravity_well_opening_animatic_v1"
# Frames added to the end of the Oil Lake (its last shot, 3D crown); everything after it slides
# later by the same amount, and the score must carry the same gap (Oil Lake v4: 82 frames, 2 bars
# in which its music rings out before the Bell; score opening_score_E_ringout.mp3).
OIL_EXT = 0
OIL_SFX = None                               # an SFX-only Oil Lake stem in score units; None = fit it out of the bed
X = OIL_EXT / FPS
END = 2757 + OIL_EXT                         # frames: 114.875 s (+ X) covers the score

# 0-based edit frames. Each slot starts on the frame nearest its score time.
HOLLOW_SLIDE = 2                             # its eyes flare (frame 248) lands on the score's hit, 106.40 s (+ X)
HOLLOW_AT = 2304 + OIL_EXT
LOGO_AT = 2594 + OIL_EXT                     # 108.083 s (+ X): the score's logo hit (108.07 s); 0.75 s of black before it
SEGMENTS = [
    # name, label, kind, source, first edit frame, frames used, score slot (s)
    ("coldopen", "Cold open", "frames", R / "rite" / "coldopen" / "frames", 21, T.COLD_PICTURE, (0.0, 10.286)),
    ("vigil", "Vigil", "movie", R / "vanguard" / "delivered" / "vanguard_vigil_review_1080p.mp4", 247, 494, (10.286, 30.857)),
    ("oil", "Oil Lake", "movie", R / "abyssal" / "delivered" / "abyssal_oil_lake_layout_v3_nocard_review_1080p.mp4", 741, 411 + OIL_EXT, (30.857, 48.0 + X)),
    ("bell", "Bell", "movie", R / "bell" / "delivered" / "bell_seer_layout_review_1080p.mp4", 1152 + OIL_EXT, 329, (48.0 + X, 61.714 + X)),
    ("sight", "Sight", "movie", R / "sight" / "delivered" / "sight_review_1080p.mp4", 1481 + OIL_EXT, 329, (61.714 + X, 75.429 + X)),
    ("rite", "Rite", "frames", R / "rite" / "v3" / "frames", 1810 + OIL_EXT, T.RITE_TOTAL, (75.429 + X, 96.0 + X)),
    ("hollow", "Hollow", "movie", R / "hollow" / "delivered" / "hollow_v2_final_review_1080p.mp4", HOLLOW_AT + HOLLOW_SLIDE, 270, (96.0 + X, 108.0 + X)),
    ("logo", "Logo", "frames", R / "rite" / "logo" / "frames", LOGO_AT, T.LOGO_PICTURE, (108.0 + X, SCORE_LEN + X)),
]
SEG = {s[0]: s for s in SEGMENTS}


def sec(f0: int) -> float:
    return f0 / FPS


def build_bed(path: Path) -> Path:
    import aud
    import numpy as np

    n = int(round(END / FPS * RATE))

    def load(p, a=None, b=None):
        s = aud.Sound(str(p)).resample(RATE, True).rechannel(aud.CHANNELS_STEREO)
        if a is not None:
            s = s.limit(a, b)
        return np.nan_to_num(s.data().astype(np.float64))

    score = load(SCORE)
    mix = np.zeros((n, 2))
    m = min(n, len(score))
    mix[:m] += score[:m]
    music_only = mix.copy()
    stems = np.zeros((n, 2))
    take3 = load(TAKE3)
    smooth = score

    def fit_out(bed, ref, fade_s, label):
        """bed = k * fade * (ref + sfx): find the lag and k, return sfx in the score's units."""
        L = min(len(bed), len(ref) + 400)
        bed = bed[:L]
        mono_b = bed.mean(1)
        best = None
        core = slice(RATE, L - int((fade_s + 0.5) * RATE))
        for lag in range(-200, 201):
            r = ref[max(0, lag):max(0, lag) + L] if lag >= 0 else np.pad(ref, ((-lag, 0), (0, 0)))[:L]
            if len(r) < L:
                r = np.pad(r, ((0, L - len(r)), (0, 0)))
            c = float(np.dot(mono_b[core], r.mean(1)[core]))
            if best is None or c > best[0]:
                best = (c, lag, r)
        _, lag, r = best
        fade = np.ones(L)
        if fade_s:
            k0 = int(fade_s * RATE)
            fade[L - k0:] = np.linspace(1.0, 0.0, k0)
        rf = r * fade[:, None]
        # k from the median of half-second fits: loud SFX that happen to correlate with the
        # score bias a single fit, but most windows are score-dominated.
        win = RATE // 2
        ks = [float(np.sum(bed[i:i + win] * rf[i:i + win]) / np.sum(rf[i:i + win] ** 2))
              for i in range(core.start, core.stop - win, win) if np.sum(rf[i:i + win] ** 2) > 1e-3]
        k = float(np.median(ks))
        h = (core.start + core.stop) // 2
        k1 = float(np.sum(bed[core.start:h] * rf[core.start:h]) / np.sum(rf[core.start:h] ** 2))
        k2 = float(np.sum(bed[h:core.stop] * rf[h:core.stop]) / np.sum(rf[h:core.stop] ** 2))
        sfx = bed / k - rf
        rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
        print(f"STEM {label}: lag {lag} samples, k {k:.4f} (halves {k1:.4f} / {k2:.4f}); score {rms(rf):.1f} dB, SFX {rms(sfx):.1f} dB")
        return sfx

    def lay(stem, f0, label, until=None, tail=0.25):
        a = int(round(sec(f0) * RATE))
        stem = np.array(stem, dtype=np.float64)
        b = min(n, a + len(stem))
        if until is not None:   # stop at the slot's end, with a short fade past it
            stop = int(round(until * RATE)) + int(tail * RATE)
            if b > stop:
                b = stop
                k = int(tail * RATE)
                stem[b - a - k:b - a] *= np.linspace(1.0, 0.0, k)[:, None]
        k5 = int(0.005 * RATE)
        stem[:k5] *= np.linspace(0.0, 1.0, k5)[:, None]
        stem[b - a - 2 * k5:b - a] *= np.linspace(1.0, 0.0, 2 * k5)[:, None]   # no click at a hard end
        stems[a:b] += stem[: b - a]
        print(f"LAY {label} {a / RATE:.3f}-{b / RATE:.3f} s")

    # Beat 0, the Rite and the logo: the RITE agent's own SFX bus, cut out of its edit.
    rite_fx = load(OUT / "audio" / "rite_fx_stem.wav")
    s0, s1, s2, _ = T.edit_starts()
    def cut(t0, t1):
        return rite_fx[int(round(t0 * RATE)):int(round(t1 * RATE))]
    lay(cut(0.0, (s1 - 1) / FPS), 0, "coldopen fx", until=sec(247), tail=0.25)
    lay(cut((s1 - 1) / FPS, (s2 - 1 - T.LOGO_PREROLL) / FPS + 0.4), SEG["rite"][4], "rite fx", until=sec(HOLLOW_AT + HOLLOW_SLIDE), tail=0.3)
    lay(cut((s2 - 1 - 4) / FPS, 1e9), LOGO_AT - 4, "logo fx")      # from 4 frames before the flash

    # Vigil: score (take 3 edit, 10.286-30.857 s, gain 1) + SFX, faded over 0.6 s, normalised.
    v = fit_out(load(R / "vanguard" / "desk" / "audio" / "vanguard_vigil_bed.wav"), load(TAKE3, 10.286, 30.857), 0.6, "vigil")
    lay(v, SEG["vigil"][4], "vigil sfx", until=sec(SEG["oil"][4]), tail=0.12)
    # Oil Lake: score (take 3 edit from 30.857 s, scaled) + SFX, normalised; or its SFX-only stem.
    a = int(round(30.857 * RATE))
    o = load(OIL_SFX) if OIL_SFX else fit_out(load(R / "abyssal" / "v3" / "audio" / "abyssal_oil_lake_bed.wav"), take3[a:a + int(17.2 * RATE)], 0.0, "oil")
    # No tail: the bed runs 16 ms past its slot with the score already gone, so the stem there is
    # inverted score, a pop on the cut to the Bell.
    lay(o, SEG["oil"][4], "oil sfx", until=sec(SEG["bell"][4]), tail=0.0)
    # Bell: its tolls alone (peak -1 dB); in its own mix they peak at 0.36 over the score at 0.82.
    tolls = load(R / "opening" / "stems" / "bell_tolls_only.wav")   # copied off the /tmp RAM disk
    tolls *= (0.36 / 0.82) / (np.abs(tolls).max() + 1e-12)
    # The file is cut hard at the Bell's last frame (13.708 s, still at -17 dB): nothing rings past
    # the cut, so end the tolls on it with a 60 ms fade rather than on that step.
    nb = int(round((sec(SEG["sight"][4]) - sec(SEG["bell"][4])) * RATE))
    tolls = tolls[:nb]
    tolls[-int(0.06 * RATE):] *= np.linspace(1.0, 0.0, int(0.06 * RATE))[:, None]
    lay(tolls, SEG["bell"][4], "bell tolls")
    # Sight: score (61.714-75.429 s, gain 1) + SFX, faded over 0.4 s, normalised. Its bed was mixed
    # on the smooth edit from before the Bell fix (2026-12-11), so subtract that, not SCORE.
    si = fit_out(load(R / "sight" / "audio" / "sight_bed.wav"), load(MUSIC / "opening_score_smooth_edit_pre-bellfix.mp3", 61.714, 75.429), 0.4, "sight")
    lay(si, SEG["sight"][4], "sight sfx", until=sec(SEG["rite"][4]), tail=0.12)
    # Hollow: its sound design alone; its mix put the score (96-108 s, peak -3 dB) at 0.40 under it.
    hb = load(R / "opening" / "stems" / "hollow_v2_bed.wav")
    peak_sec = float(np.abs(score[int((96.0 + X) * RATE):int((108.0 + X) * RATE)]).max())
    hb *= peak_sec / (0.40 * 10 ** (-3.0 / 20.0))
    lay(hb, SEG["hollow"][4], "hollow sfx", until=sec(LOGO_AT) - 0.02, tail=0.02)

    mix += stems
    fade = int(0.3 * RATE)
    mix[n - fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    peak = float(np.abs(mix).max()) or 1.0
    g = 10 ** (-1.0 / 20.0) / peak
    mix *= g
    rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
    for name, label, _, _, f0, nf, _ in SEGMENTS:
        a, b = int(sec(f0) * RATE), int(sec(f0 + nf) * RATE)
        print(f"MIX {label:9s} score {rms(music_only[a:b] * g):6.1f} dB  sfx {rms(stems[a:b] * g):6.1f} dB  mix {rms(mix[a:b]):6.1f} dB")
    print(f"MIX gain {20 * np.log10(g):+.1f} dB to -1 dBFS")
    path.parent.mkdir(parents=True, exist_ok=True)
    aud.Sound.buffer(mix.astype(np.float32), RATE).write(str(path), rate=RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16,
                                                       container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    print("AUDIO", path)
    return path


def hollow_first_frame() -> Path:
    """Hollow frame 1 as a still, to hold over the 2 frames the slide opens before it."""
    import bpy

    out = OUT / "scratch" / "hollow_f0001.png"
    if out.exists():
        return out
    sc = bpy.data.scenes.new("grab")
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
    sc.view_settings.view_transform = "Standard"
    sc.frame_start = sc.frame_end = 1
    se = sc.sequence_editor_create()
    se.strips.new_movie("h", str(SEG["hollow"][3]), 1, 1)
    sc.render.use_sequencer = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return out


def encode(audio: Path, target: Path, share: bool) -> None:
    import bpy

    hold = hollow_first_frame()
    sc = bpy.data.scenes.new(f"edit_{target.stem}")
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, END
    W, H = (1280, 720) if share else (1920, 1080)
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    strips = se.strips
    bg = strips.new_effect("black", "COLOR", 1, 1, length=END)
    bg.color = (0.0, 0.0, 0.0)
    for name, label, kind, src, f0, nf, _ in SEGMENTS:
        start = f0 + 1
        if kind == "frames":
            files = sorted(Path(src).glob("*.png"))[:nf]
            if len(files) < nf:
                raise SystemExit(f"{src} has {len(files)} frames, expected {nf}")
            st = strips.new_image(name, str(files[0]), 2, start)
            for f in files[1:]:
                st.elements.append(f.name)
            src_h = 720
        else:
            st = strips.new_movie(name, str(src), 2, start)
            if st.frame_final_duration < nf:
                raise SystemExit(f"{src} has {st.frame_final_duration} frames, expected {nf}")
            st.frame_final_end = start + nf
            src_h = 1080
        st.transform.filter = "BILINEAR"
        st.transform.scale_x = st.transform.scale_y = H / src_h
        if name == "coldopen":   # fades up out of the black, as in beat 0's own cut
            st.blend_alpha = 0.0
            st.keyframe_insert("blend_alpha", frame=start)
            st.blend_alpha = 1.0
            st.keyframe_insert("blend_alpha", frame=start + 16)
    hs = strips.new_image("hollow_hold", str(hold), 3, HOLLOW_AT + 1)
    hs.frame_final_duration = HOLLOW_SLIDE
    hs.transform.filter = "BILINEAR"
    hs.transform.scale_x = hs.transform.scale_y = H / 1080
    strips.new_sound("mix", str(audio), 8, 1)
    r = sc.render
    try:
        r.image_settings.media_type = "VIDEO"
    except (AttributeError, TypeError):
        pass
    r.image_settings.file_format = "FFMPEG"
    ff = r.ffmpeg
    ff.format = "MPEG4"
    ff.codec = "H264"
    ff.constant_rate_factor = "CUSTOM"
    ff.custom_constant_rate_factor = 28 if share else 15
    ff.ffmpeg_preset = "GOOD" if share else "BEST"
    ff.gopsize = FPS
    ff.audio_codec = "AAC"
    ff.audio_bitrate = 128 if share else 320
    ff.audio_channels = "STEREO"
    ff.audio_mixrate = RATE
    r.use_sequencer = True
    r.use_compositing = False
    target.parent.mkdir(parents=True, exist_ok=True)
    r.filepath = str(target)
    t = time.time()
    bpy.ops.render.render(animation=True, scene=sc.name)
    for cand in sorted(target.parent.glob(target.stem + "*")):
        if cand != target and cand.suffix == ".mp4":
            cand.rename(target)
    print(f"ENCODED {target} {time.time() - t:.0f}s")


JOINS = [("black > cold open", 21), ("cold open > Vigil", 247), ("Vigil > Oil Lake", 741), ("Oil Lake > Bell", 1152 + OIL_EXT),
         ("Bell > Sight", 1481 + OIL_EXT), ("Sight > Rite", 1810 + OIL_EXT), ("Rite > Hollow (held f1)", HOLLOW_AT), ("Hollow hold > Hollow", HOLLOW_AT + 2),
         ("Hollow > black", 2576 + OIL_EXT), ("black > logo", LOGO_AT), ("logo > black", LOGO_AT + T.LOGO_PICTURE)]


def seams() -> None:
    """Render the two frames either side of every join out of the share MP4, and report each
    frame's mean level, so a black flash, a repeated frame or an off-by-one shows up."""
    import bpy
    import numpy as np

    src = DELIVER / f"{NAME}_share_720p.mp4"
    clip = bpy.data.movieclips.load(str(src))
    print(f"SEAMS {src.name}: {clip.frame_duration} frames, {tuple(clip.size)}")
    sc = bpy.context.scene      # frame_set on a scene made here renders black in background mode
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 720, 100
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    se.strips.new_movie("m", str(src), 1, 1)
    sc.frame_start, sc.frame_end = 1, END
    sc.render.use_sequencer = True
    sc.render.image_settings.file_format = "PNG"
    d = OUT / "scratch" / "seams"
    d.mkdir(parents=True, exist_ok=True)
    for label, j in JOINS:
        vals = []
        for f in (j - 2, j - 1, j, j + 1):   # 0-based edit frames
            p = d / f"j{j:04d}_{f:04d}.png"
            sc.frame_set(f + 1)
            sc.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(str(p))
            px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)[:, :3]
            vals.append(float(px.mean()))
            bpy.data.images.remove(img)
        print(f"SEAM {label:26s} frames {j - 2}..{j + 1}: mean " + " ".join(f"{v:.3f}" for v in vals))


def sheet() -> None:
    from PIL import Image, ImageDraw, ImageFont

    def font(size):
        p = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        return ImageFont.truetype(p, size) if Path(p).exists() else ImageFont.load_default()

    picks = {"coldopen": 160, "vigil": 420, "oil": 380, "bell": 300, "sight": 300, "rite": 171, "hollow": 250, "logo": 100}
    d = OUT / "scratch" / "sheet"
    w, h, cols = 480, 270, 4
    rows = (len(SEGMENTS) + cols - 1) // cols
    img = Image.new("RGB", (cols * (w + 6) + 6, rows * (h + 46) + 44), (10, 8, 14))
    dr = ImageDraw.Draw(img)
    dr.text((8, 10), f"{NAME}: one frame per segment, on opening_score_smooth_edit.mp3 (24 fps, {END} frames)", fill=(230, 220, 245), font=font(20))
    for i, (name, label, kind, src, f0, nf, slot) in enumerate(SEGMENTS):
        f = picks[name]
        im = Image.open(d / f"{name}.png").convert("RGB").resize((w, h), Image.LANCZOS)
        x, y = 6 + (i % cols) * (w + 6), 44 + (i // cols) * (h + 46)
        img.paste(im, (x, y))
        t = (f0 + f - 1) / FPS
        dr.text((x + 2, y + h + 4), f"{label}  ({slot[0]:.1f}-{slot[1]:.1f} s)", fill=(255, 220, 120), font=font(16))
        dr.text((x + 2, y + h + 24), f"its frame {f}, edit {t:.2f} s", fill=(200, 190, 215), font=font(13))
    DELIVER.mkdir(parents=True, exist_ok=True)
    out = DELIVER / f"{NAME}_contact.jpg"
    img.save(out, quality=90)
    print("SHEET", out)


def sheet_frames() -> None:
    """Grab the contact sheet's frame for each segment out of the review MP4 (Blender)."""
    import bpy

    picks = {"coldopen": 160, "vigil": 420, "oil": 380, "bell": 300, "sight": 300, "rite": 171, "hollow": 250, "logo": 100}
    src = DELIVER / f"{NAME}_review_1080p.mp4"
    sc = bpy.context.scene      # frame_set on a scene made here renders black in background mode
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    se.strips.new_movie("m", str(src), 1, 1)
    sc.frame_start, sc.frame_end = 1, END
    sc.render.use_sequencer = True
    sc.render.image_settings.file_format = "PNG"
    d = OUT / "scratch" / "sheet"
    d.mkdir(parents=True, exist_ok=True)
    for name, _, _, _, f0, _, _ in SEGMENTS:
        sc.frame_set(f0 + picks[name])     # its frame N sits at 0-based edit frame f0 + N - 1
        sc.render.filepath = str(d / f"{name}.png")
        bpy.ops.render.render(write_still=True)


def main() -> None:
    audio = build_bed(OUT / "audio" / f"{NAME}_mix.wav")
    if "--bed" in sys.argv:
        return
    encode(audio, DELIVER / f"{NAME}_review_1080p.mp4", share=False)
    encode(audio, DELIVER / f"{NAME}_share_720p.mp4", share=True)


if __name__ == "__main__":
    if "--sheet" in sys.argv:
        sheet()
    elif "--seams" in sys.argv:
        seams()
        sheet_frames()
    else:
        main()
