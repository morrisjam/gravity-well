"""Cut the RITE agent's three beats into one layout animatic over the temp score.

Beat 0 (cold open), 1 s of black, beat 4 (the Rite), the stinger's pre-roll over black,
beat 6 (the logo). Timing comes from opening_rite_timing.py (the score's 140 BPM grid):

  * the cold open runs score 0.000-10.286 s (its first half-bar is black);
  * the Rite runs score 75.429-96.000 s, the white-out on bar 54's downbeat (92.571 s);
  * the logo's flash lands on logo_stinger_take2.mp3's hit (1.17 s in).

The bed is the score (opening_score_smooth_edit.mp3) and the stinger (logo_stinger_take2.mp3), from ~/gwrev-render/music_opening/, with the game's own SFX
(apps/game-web/public/assets/audio/sfx) laid under them; nothing is generated. Shot names
appear on the contact sheets only: per James, nothing but the logo is text in the opening,
so nothing is burned into the videos (BURN_IN). Encodes through Blender's sequencer:

  review  1920x1080 (the 720p layout frames scaled up), 24 fps, H.264 CRF 15, AAC 320k
  share   1280x720, 24 fps, H.264 CRF 28, AAC 128k

  BL=~/opt/blender-5.2.0-linux-x64/blender
  $BL -b --factory-startup --python art/source/blender/cinematic/opening_rite_edit.py
  python3 art/source/blender/cinematic/opening_rite_edit.py --sheets     # contact sheets (Pillow)
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import opening_rite_timing as T  # noqa: E402

REPO = SCRIPT.parents[4]
SFX = REPO / "apps" / "game-web" / "public" / "assets" / "audio" / "sfx"
RENDER = Path.home() / "gwrev-render"
MUSIC = RENDER / T.MUSIC_DIR_NAME
FRAMES = RENDER / "rite"
DELIVER = RENDER / "rite" / "delivered"
FPS = T.FPS
RATE = 48000
NAME = "opening_rite_beats_0-4-6_v3_void-seer"
# James (2026-12-09): no text in the opening but the logo. Nothing is burned into the
# videos; shot names live on the contact sheets only.
BURN_IN = False

# (name, frames dir, picture frames)
BEATS = (("coldopen", FRAMES / "coldopen" / "frames", T.COLD_PICTURE),
         ("rite", FRAMES / "v3" / "frames", T.RITE_TOTAL),
         ("logo", FRAMES / "logo" / "frames", T.LOGO_PICTURE))
COLD = tuple((s["label"], s["start"]) for s in T.COLD)
RITE = tuple((s["label"], s["start"]) for s in T.RITE)
LOGO = (("L01 logo", 1),)


def sound_bed(path: Path) -> Path:
    import aud
    import numpy as np

    s0, s1, s2, end = T.edit_starts()
    total = end / FPS + 0.5
    n = int(total * RATE)
    music = np.zeros((n, 2), dtype=np.float32)
    fx = np.zeros((n, 2), dtype=np.float32)

    def load(p):
        return aud.Sound(str(p)).resample(RATE, True).rechannel(aud.CHANNELS_STEREO)

    def sfx(name):
        return load(SFX / f"{name}.mp3")

    def at(frame):   # absolute edit frame (1-based) -> seconds
        return (frame - 1) / FPS

    def place(bus, sound, t, vol=1.0, until=None):
        data = sound.resample(RATE, True).rechannel(aud.CHANNELS_STEREO).data().astype(np.float32) * vol
        a = int(round(t * RATE))
        if a < 0:
            data, a = data[-a:], 0
        b = min(n, a + len(data), int(round((until if until else total) * RATE)))
        if b > a:
            bus[a:b] += data[: b - a]

    def excerpt(src, t0, t1, at_s, fade_in=0.02, fade_out=0.02, vol=1.0):
        seg = load(src).data().astype(np.float32)[int(t0 * RATE):int(t1 * RATE)] * vol
        fi, fo = int(fade_in * RATE), int(fade_out * RATE)
        seg[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
        seg[len(seg) - fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
        a = int(round(at_s * RATE))
        b = min(n, a + len(seg))
        music[a:b] += seg[: b - a]

    def hum(bus, t0, t1, vol, pitch=0.55, cutoff=900.0):
        amb = sfx("vortex_ambience_1").lowpass(cutoff / pitch, 0.7).pitch(pitch)
        length = amb.data().shape[0] / RATE
        t = t0
        while t < t1:
            place(bus, amb.fadein(0.0, 0.6).fadeout(max(0.0, length - 0.8), 0.8), t, vol, t1)
            t += max(1.0, length - 0.8)

    # Music: the score's cold-open bars, its Rite bars, and the stinger with its hit on the flash.
    score = MUSIC / T.SCORE
    excerpt(score, T.SCORE_COLD[0], T.SCORE_COLD[1], 0.0, fade_out=0.25)
    excerpt(score, T.SCORE_RITE[0], T.SCORE_RITE[1] + 0.03, at(s1), fade_out=0.28)   # the smooth edit plays on: fade into the black
    place(music, load(MUSIC / T.STINGER), at(s2) - T.STINGER_HIT_S, 1.0)

    # Beat 0: the Well's hum under the score, rising out of the black.
    hum(fx, 0.0, at(s1) - 0.6, 1.0)
    place(fx, sfx("well_fall_2").lowpass(400.0 / 0.6, 0.7).pitch(0.6), at(s0 - 1 + T.COLD[3]["start"] + 20), 0.2)

    # Beat 4: SFX on the action, wherever the beat grid put it.
    def rf(name, action_t):
        return at(s1 - 1 + T.rite_frame(name, action_t))

    def rs(name, offset=0):
        return at(s1 - 1 + next(r["start"] for r in T.RITE if r["name"] == name) + offset)

    place(fx, sfx("thruster_loop_1").lowpass(3000, 0.7), rs("R01_overture"), 0.10, rs("R02_vanguard_charges"))
    place(fx, sfx("vanguard_servo_1"), rf("R02_vanguard_charges", 42), 0.5)
    place(fx, sfx("boost_1"), rf("R02_vanguard_charges", 50), 0.55)
    place(fx, sfx("super_boost_1").pitch(0.8), rf("R02_vanguard_charges", 62), 0.35)
    place(fx, sfx("lightning_crackle_1"), rf("R03_seer_ignites", 46.5), 0.5)
    place(fx, sfx("projectile_fire_1").pitch(0.7), rf("R03_seer_ignites", 49.5), 0.35)    # the vanes snap open
    place(fx, sfx("boost_2"), rf("R04_clash", 75), 0.45)
    place(fx, sfx("clash_1"), rf("R04_clash", 84), 1.0)
    place(fx, sfx("launch_hit_1").pitch(0.75), rf("R04_clash", 84), 0.8)
    place(fx, sfx("dunk_slam_1").lowpass(900 / 0.6, 0.7).pitch(0.6), rf("R04_clash", 84), 0.7)
    place(fx, sfx("clash_2").pitch(0.85), rs("R05_grind", 1), 0.6)
    place(fx, sfx("lightning_crackle_2"), rs("R05_grind", 3), 0.45)
    place(fx, sfx("clash_3").lowpass(1200, 0.7).pitch(0.7), rs("R06_vanguard_pilot"), 0.35)
    place(fx, sfx("vanguard_servo_2").lowpass(1500, 0.7).pitch(0.8), rs("R06_vanguard_pilot", 2), 0.5)
    place(fx, sfx("parry_1"), rf("R07_break", 110), 0.8)
    # The Void Step: the crouch, the smear out, the snap back in behind him.
    place(fx, sfx("lightning_crackle_2").pitch(0.8), rf("R08_void_step", 118.5), 0.35)
    place(fx, sfx("super_boost_1").pitch(1.35), rf("R08_void_step", 121.5), 0.55)
    place(fx, sfx("well_flash_2").pitch(1.5), rf("R08_void_step", 126), 0.45)
    # The Tail Lash: the wind-up, the whip round, the barb cracking on the wing wall at 138.
    place(fx, sfx("launch_swing_1").pitch(0.85), rf("R09_wall", 132.5), 0.5)
    place(fx, sfx("launch_swing_3"), rf("R09_wall", 135.5), 0.6)
    place(fx, sfx("break_1"), rf("R09_wall", 138), 0.75)
    place(fx, sfx("vanguard_metal_1"), rf("R09_wall", 138), 0.6)
    place(fx, sfx("clash_2").pitch(1.1), rf("R09_wall", 138), 0.4)
    place(fx, sfx("super_boost_2"), rf("R10_boost", 156), 0.8)
    place(fx, sfx("launch_swing_2"), rs("R11_strike"), 0.6)
    place(fx, sfx("launch_hit_2"), rf("R11_strike", 176), 1.0)
    place(fx, sfx("launch_hit_3").lowpass(700 / 0.7, 0.7).pitch(0.7), rs("R12_seer_recoils"), 0.5)
    place(fx, sfx("launch_swing_1"), rs("R13_parry"), 0.5)
    place(fx, sfx("parry_2"), rf("R13_parry", 198), 0.9)
    place(fx, sfx("clash_3"), rf("R13_parry", 198), 0.5)
    place(fx, sfx("boost_3"), rs("R14_climb"), 0.6)
    place(fx, sfx("vanguard_servo_3"), rs("R15_lance_up"), 0.5)
    place(fx, sfx("lightning_crackle_3"), rs("R16_blade_up"), 0.6)
    place(fx, sfx("launch_swing_3").pitch(0.8), rs("R17_dunk"), 0.6)
    stop = rs("R18_silhouette")                       # bar 54's downbeat (the dunk)
    place(fx, sfx("dunk_slam_3"), stop, 1.0)
    place(fx, sfx("well_flash_1"), stop, 0.9)
    place(fx, sfx("well_fall_1"), stop + 0.25, 0.8)
    hum(fx, stop + 0.3, at(s2) - 1.3, 0.9)            # the Well under the fall (the smooth edit plays on)
    place(fx, sfx("well_flash_2"), rf("R19_the_fall", 286), 0.8)
    place(fx, sfx("dunk_slam_2").lowpass(600 / 0.5, 0.7).pitch(0.5), rf("R19_the_fall", 286), 0.6)

    # Beat 6: the stinger carries it; a low hit and the Well's flash under its hit.
    place(fx, sfx("well_flash_1").pitch(0.8), at(s2) - 0.03, 0.45)
    place(fx, sfx("dunk_slam_2").lowpass(700 / 0.5, 0.7).pitch(0.5), at(s2), 0.5)
    hum(fx, at(s2), at(end) - 0.2, 0.5)

    # The score sits on top; SFX underneath it.
    bed = music + 0.5 * fx
    cut = int(at(end + 1) * RATE)
    fade = int(0.3 * RATE)
    bed[cut - fade:cut] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    bed[cut:] = 0.0
    peak = float(np.abs(bed).max()) or 1.0
    bed *= 10 ** (-1.0 / 20.0) / peak
    path.parent.mkdir(parents=True, exist_ok=True)
    aud.Sound.buffer(bed, RATE).write(str(path), rate=RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16,
                                      container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    print("AUDIO", path, f"music peak {float(np.abs(music).max()):.2f} fx peak {float(np.abs(0.5 * fx).max()):.2f}")
    return path


def text_strip(strips, name, channel, start, length, text, size, colour, location, anchor):
    txt = strips.new_effect(name, "TEXT", channel, start, length=length)
    txt.text = text
    txt.font_size = size
    txt.color = colour
    txt.location = location
    for attr, value in (("anchor_x", anchor[0]), ("anchor_y", anchor[1]), ("alignment_x", anchor[0]), ("use_shadow", True)):
        try:
            setattr(txt, attr, value)
        except (AttributeError, TypeError):
            pass
    return txt


def encode(audio: Path, target: Path, share: bool) -> None:
    import bpy

    starts = T.edit_starts()
    end = starts[3]
    sc = bpy.data.scenes.new(f"edit_{target.stem}")
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, end
    sc.render.resolution_x, sc.render.resolution_y = (1280, 720) if share else (1920, 1080)
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    strips = se.strips
    bg = strips.new_effect("black", "COLOR", 1, 1, length=end)
    bg.color = (0.0, 0.0, 0.0)
    scale = 1.0 if share else 1.5
    for (name, folder, n), start, shots in zip(BEATS, starts[:3], (COLD, RITE, LOGO)):
        files = sorted(folder.glob("*.png"))[:n]
        if len(files) < n:
            raise SystemExit(f"{folder} has {len(files)} frames, expected {n}")
        img = strips.new_image(name, str(files[0]), 2, start)
        for f in files[1:]:
            img.elements.append(f.name)
        img.transform.filter = "BILINEAR"
        img.transform.scale_x = img.transform.scale_y = scale
        if name == "coldopen":   # fades up out of the black
            img.blend_alpha = 0.0
            img.keyframe_insert("blend_alpha", frame=start)
            img.blend_alpha = 1.0
            img.keyframe_insert("blend_alpha", frame=start + 16)
        for k, (label, f0) in enumerate(shots if BURN_IN else ()):
            f1 = shots[k + 1][1] if k + 1 < len(shots) else n + 1
            text_strip(strips, f"lbl_{name}_{k}", 3 + (k % 2), start + f0 - 1, f1 - f0, label, 22 if share else 32,
                       (1.0, 0.86, 0.45, 0.85), (0.02, 0.03), ("LEFT", "BOTTOM"))
        if name == "rite" and BURN_IN:
            text_strip(strips, "placeholder_caption", 5, start, n,
                       "VOID SEER: void_seer_model_v1 (layout animation)", 20 if share else 30,
                       (0.85, 0.7, 1.0, 0.85), (0.98, 0.95), ("RIGHT", "TOP"))
    strips.new_sound("bed", str(audio), 8, 1)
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


def sheets() -> None:
    from PIL import Image, ImageDraw, ImageFont

    def font(size):
        p = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        return ImageFont.truetype(p, size) if Path(p).exists() else ImageFont.load_default()

    for (name, folder, n), shots in zip(BEATS, (COLD, RITE, LOGO)):
        picks = []
        for k, (label, f0) in enumerate(shots):
            f1 = shots[k + 1][1] if k + 1 < len(shots) else n + 1
            picks.append((label, (f0 + f1) // 2))
        if name == "logo":
            picks = [("L01 flash", 3), ("L01 rings bloom", 14), ("L01 title tracks in", 32), ("L01 pulse", 66), ("L01 hold", 100), ("L01 end", 120)]
        cols = 6 if len(picks) > 8 else len(picks) if len(picks) <= 4 else 3
        w, h = 426, 240
        rows = (len(picks) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (w + 6) + 6, rows * (h + 26) + 40), (10, 8, 14))
        d = ImageDraw.Draw(sheet)
        d.text((8, 8), f"Opening, {name}: layout animatic v3 (real Void Seer), cut to the score (EEVEE 720p), one frame per shot", fill=(230, 220, 245), font=font(20))
        for i, (label, f) in enumerate(picks):
            im = Image.open(folder / f"{f:04d}.png").convert("RGB").resize((w, h), Image.LANCZOS)
            x, y = 6 + (i % cols) * (w + 6), 40 + (i // cols) * (h + 26)
            sheet.paste(im, (x, y))
            d.text((x + 2, y + h + 4), f"{label}  f{f}", fill=(255, 220, 120), font=font(15))
        DELIVER.mkdir(parents=True, exist_ok=True)
        sheet.save(DELIVER / f"contact_{name}_v3.jpg", quality=90)
        print("SHEET", DELIVER / f"contact_{name}_v3.jpg")


def main() -> None:
    audio = sound_bed(FRAMES / "audio" / "rite_beats_v3_bed.wav")
    if "--bed-only" in sys.argv:
        return
    encode(audio, DELIVER / f"{NAME}_review_1080p.mp4", share=False)
    encode(audio, DELIVER / f"{NAME}_share_720p.mp4", share=True)


if __name__ == "__main__":
    if "--sheets" in sys.argv:
        sheets()
    else:
        main()
