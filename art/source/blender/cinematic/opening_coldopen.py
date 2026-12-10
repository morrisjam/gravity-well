"""Opening cinematic, beat 0: the cold open (layout).

Black, a low hum, then four slow moves across the Well: the purple-and-black vortex
turning, its bright throat, mist. No dialogue (James, 2026-12-09): nothing is held for a
spoken line. Cut to the temp score on its beat grid (opening_rite_timing.py).
The Well is the approved Hollow look test's builder, scaled to the arena
(opening_rite_common.build_well). Picture is 226 frames from beat 2; the edit puts the
first half-bar (21 frames) of black ahead of it, so the beat fills score 0-10.286 s.

  BL=~/opt/blender-5.2.0-linux-x64/blender
  S=art/source/blender/cinematic/opening_coldopen.py
  $BL -b --factory-startup --python $S -- --frames 1-226            # EEVEE layout frames, 720p
  $BL -b --factory-startup --python $S -- --stills 30,100,150,200   # stills
  desk_render.sh rite_coldopen /tmp/gwrev/opening/rite/desk art/source/blender/cinematic/opening_coldopen.py --cycles-stills
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opening_rite_common as C  # noqa: E402
import opening_rite_timing as T  # noqa: E402
from mathutils import Vector  # noqa: E402

PICTURE_END = T.COLD_PICTURE
CYCLES_STILLS = ((40, "coldopen_wide"),)


def funnel_height(r: float) -> float:
    rl = r / C.WELL_XY
    return C.WELL_Z * (-0.05 + 0.085 * max(0.0, rl - (1.08 + 0.06 + 0.15)) ** 2)


def shots():
    S = C.Shot

    def deep(u, t):
        a = math.radians(-100 + 9 * C.smooth(u))
        r = C.lerp(175.0, 150.0, C.smooth(u))
        loc = Vector((r * math.cos(a), r * math.sin(a), C.lerp(105.0, 86.0, C.smooth(u))))
        return loc, (0.0, 0.0, -6.0), C.lerp(-4.0, -1.0, u), None, None

    def bands(u, t):
        e = C.smooth(u) * 0.85 + u * 0.15
        p = C.vlerp((-64.0, -26.0, 0.0), (-40.0, -11.0, 0.0), e)
        loc = Vector((p.x, p.y, funnel_height(p.length) + C.lerp(7.0, 4.6, e))) + C.shake(t, 0.05, 0.6, 3)
        return loc, (6.0, 4.0, -2.0), C.lerp(6.0, 2.0, u), None, None

    def lip(u, t):
        a = math.radians(-60 - 10 * u)
        r = C.lerp(27.0, 23.5, C.smooth(u))
        loc = Vector((r * math.cos(a), r * math.sin(a), C.lerp(3.6, 2.8, C.smooth(u))))
        tgt = Vector((-6.0 * math.cos(a + 0.4), -6.0 * math.sin(a + 0.4), -0.6))
        return loc, tgt, -3.0, None, None

    def throat(u, t):
        e = C.smooth(u) * 0.7 + u * 0.3
        loc = Vector((C.lerp(5.0, 1.2, e), C.lerp(-12.0, -2.6, e), C.lerp(52.0, 28.0, e)))
        return loc, (0.0, 0.0, C.POOL_TOP), 20.0 * u, None, None

    spec = {
        "C01_the_deep": dict(lens=24, framing="extreme wide, high", move="slow descending orbit (9 deg)",
                             note="fades up from black; the whole vortex turning, throat at frame centre", cam=deep),
        "C02_across_the_bands": dict(lens=28, framing="wide, low over the swirl", move="glide in toward the throat, slight drift",
                                     note="mist wisps pass close to lens; bands stream past", cam=bands),
        "C03_the_lip": dict(lens=40, fstop=8.0, framing="medium, eye level on the lip", move="slow lateral creep round the lip",
                            note="the dark lip edge-lit by the throat; mist curling over it; ends on the score's dip (bar 4)", cam=lip),
        "C04_the_throat": dict(lens=32, framing="top-down over the throat", move="push down and slow roll with the spin",
                               note="rides the score's second swell; ends on the white-violet core", cam=throat),
    }
    return [S(row["name"], row["frames"], row["start"], **spec[row["name"]]) for row in T.COLD]


def build(opts) -> list:
    C.clear_scene()
    C.build_world(stars=0.8)
    C.build_well(spin_per_frame=0.016, frames=PICTURE_END + 2)
    lights = C.build_well_lights(1.0)
    C.build_mist(radius=150.0, top=34.0, density=0.006, swirl_rate=0.012, frames=PICTURE_END + 2)
    sh = shots()
    end = C.layout_shots(sh)
    assert end == PICTURE_END and all(s.start == row["start"] for s, row in zip(sh, T.COLD))
    C.build_cameras(sh)
    for f, s in C.edit_samples(sh):
        C.key_camera(s, f, s.action_time(f))
    for s in sh:
        C.set_interp(s.camera, "LINEAR")
        C.set_interp(s.camera.data, "LINEAR")
    C.setup_render(PICTURE_END, int(opts["res"]), opts["samples"], exposure=-0.2)
    return sh


def main() -> None:
    opts = C.parse_args({})
    out = Path(opts["out"] or (C.OUT_ROOT / "coldopen"))
    sh = build(opts)
    C.run_modes(opts, out, PICTURE_END, CYCLES_STILLS, "coldopen")


if __name__ == "__main__":
    main()
