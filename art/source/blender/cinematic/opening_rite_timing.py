"""Beat grid and shot timing for the RITE agent's beats, fitted to the temp score.

Pure Python (no bpy), shared by opening_coldopen.py, opening_rite.py and opening_rite_edit.py.

Score: ~/gwrev-render/music_opening/opening_score_smooth_edit.mp3 (the master since
2026-12-09 22:05; take 3 edit up to 92.571 s, then take 4's tail with no hard stop), 140 BPM, so a beat is 10.2857 frames and a bar is 41.143 frames at 24 fps.
  * The cold open plays score 0.000-10.286 s (6 bars, 247 frames): take 3's performance,
    rising out of silence, loudest 4.3-6.9 s, dropping to a quieter section at ~7.0 s
    (just after the C03/C04 cut on beat 16).
  * The Rite plays score 75.429-96.000 s (12 bars, 494 frames): take 2's Rite bit for bit,
    moved 13.714 s later (it was 61.714-82.286 s in take 2). Bar 54 (92.571 s), beat 40
    of the Rite, is the dunk's downbeat: the white-out, slam and Well flash land on it. The
    smooth edit plays on through it (no hard stop), so the fall plays under the music and
    the excerpt fades out over its last quarter-second before the logo's black.
  * The logo plays logo_stinger_take2.mp3; its hit (measured onset 1.17 s) lands on the
    flash, the logo's first picture frame.
Cuts sit on beat lines; the slower opening shots sit on half-bars.
"""

FPS = 24
BPM = 140
BEAT_F = FPS * 60.0 / BPM            # 10.2857 frames
BAR_F = 4 * BEAT_F                   # 41.143 frames
MUSIC_DIR_NAME = "music_opening"
SCORE = "opening_score_smooth_edit.mp3"
STINGER = "logo_stinger_take2.mp3"
SCORE_COLD = (0.0, 10.2857)
SCORE_RITE = (75.4286, 96.0)
STINGER_HIT_S = 1.17


def beat_frame(b: float) -> int:
    """Frames elapsed at beat b (0-based), rounded to the nearest frame."""
    return int(round(b * BEAT_F))


def layout(rows, first_beat: float = 0.0):
    """rows of (name, label, beat_start, beat_end, ...) -> list of dicts with 1-based
    picture frame start and frame count, measured from first_beat."""
    out = []
    for row in rows:
        name, label, b0, b1 = row[:4]
        start = beat_frame(b0) - beat_frame(first_beat) + 1
        frames = beat_frame(b1) - beat_frame(b0)
        out.append({"name": name, "label": label, "b0": b0, "b1": b1, "start": start, "frames": frames, "extra": row[4:]})
    return out


# Beat 0. The first half-bar is black (the hum and the score rising out of silence), so
# picture starts on beat 2. No spoken line, ever: nothing is held for one.
COLD_BLACK_BEATS = 2
COLD = layout([
    ("C01_the_deep", "C01 the deep", 2, 6),
    ("C02_across_the_bands", "C02 across the bands", 6, 12),
    ("C03_the_lip", "C03 the lip", 12, 16),
    ("C04_the_throat", "C04 the throat", 16, 24),
], first_beat=COLD_BLACK_BEATS)
COLD_LEAD = beat_frame(COLD_BLACK_BEATS)          # 21 frames of black
COLD_PICTURE = sum(s["frames"] for s in COLD)      # 226
COLD_TOTAL = COLD_LEAD + COLD_PICTURE              # 247 = score 0-10.286 s

# Beat 4. (name, label, beat start, beat end, action t0, action speed)
RITE = layout([
    ("R01_overture", "R01 overture", 0, 6, 4.0, 1.0),
    ("R02_vanguard_charges", "R02 Vanguard charges", 6, 10, 40.0, 0.62),
    ("R03_seer_ignites", "R03 Seer ignites", 10, 14, 46.0, 0.64),
    ("R04_clash", "R04 clash", 14, 18, 72.7, 0.55),                 # impact on beat 16 (bar 4)
    ("R05_grind", "R05 grind", 18, 20, 89.0, 0.75),
    ("R06_vanguard_pilot", "R06 Vanguard pilot (proxy)", 20, 22, 86.0, 1.0),
    ("R07_break", "R07 break", 22, 24, 103.0, 0.75),
    ("R08_void_step", "R08 Void Step", 24, 27, 115.0, 0.7),          # the score's new section
    ("R09_wall", "R09 wall vs Tail Lash", 27, 30, 130.0, 0.75),       # the barb hits the wall at action 141
    ("R10_boost", "R10 boost", 30, 32, 150.0, 0.95),
    ("R11_strike", "R11 strike", 32, 34, 167.8, 0.8),               # hit on beat 33
    ("R12_seer_recoils", "R12 Seer recoils (placeholder)", 34, 35, 176.5, 1.0),
    ("R13_parry", "R13 parry", 35, 36, 193.75, 0.85),
    ("R14_climb", "R14 climb", 36, 37, 206.0, 1.2),
    ("R15_lance_up", "R15 lance up", 37, 38, 215.0, 0.9),
    ("R16_blade_up", "R16 blade up", 38, 39, 215.0, 0.9),
    ("R17_dunk", "R17 dunk / white", 39, 40, 222.0, 0.73),          # white-out on beat 40 = the hard stop
    ("R18_silhouette", "R18 silhouette vs the flash", 40, 44, 230.5, 0.6),
    ("R19_the_fall", "R19 the fall", 44, 48, 259.0, 1.05),
])
RITE_TOTAL = sum(s["frames"] for s in RITE)        # 494 = score 61.714-82.286 s
HARD_STOP_BEAT = 40

# Beat 6: picture starts on the flash, which lands on the stinger's hit.
LOGO_PICTURE = 120
LOGO_PREROLL = int(round(STINGER_HIT_S * FPS))     # 28 frames of black while the stinger rises
GAP_COLD_RITE = 24
TAIL = 12


def rite_frame(name: str, action_t: float) -> float:
    """Edit frame (within the Rite, 1-based) where shot `name` shows action time t."""
    s = next(r for r in RITE if r["name"] == name)
    t0, speed = s["extra"]
    return s["start"] + (action_t - t0) / speed


def edit_starts():
    """1-based edit frames where each beat's picture starts, and the last frame."""
    cold = COLD_LEAD + 1
    rite = COLD_TOTAL + GAP_COLD_RITE + 1
    logo = rite + RITE_TOTAL + LOGO_PREROLL
    end = logo + LOGO_PICTURE - 1 + TAIL
    return cold, rite, logo, end
