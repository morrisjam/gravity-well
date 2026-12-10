"""The Bell's Toll: three short takes of the opening's procedural bell, for the game.

No AI and no credits: `synth_bell` from cinematic/opening_bell.py (inharmonic partials, a
strike knock and a low thump), cut to a game-length ring. Each take is struck a little
differently (prime pitch and seed), shortened with an extra decay so a Toll is over before the
next exchange, peak-normalised to -1 dBFS like the first-pass SFX, and encoded as MP3 with
Blender's FFmpeg/LAME. It prints each take's loudest 50 ms RMS beside the Reel catch takes',
which sets the gains in soundLibrary.ts (the Toll sits with the Reel catch, at about -18 dBFS).

    hb_blender -b --factory-startup --python art/source/blender/bell_toll_sfx.py -- <out dir>
"""

from __future__ import annotations

import sys
from pathlib import Path

import aud
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "cinematic"))
from opening_bell import synth_bell  # noqa: E402

REPO = HERE.parents[2]
SFX = REPO / "apps/game-web/public/assets/audio/sfx"
RATE = 48000
SECONDS = 1.6
FADE = 0.35
# (take, prime Hz, seed): D3 like the opening's great bell, and two strikes a little either side.
TAKES = (("bell_toll_1", 146.83, 11), ("bell_toll_2", 151.0, 23), ("bell_toll_3", 143.0, 37))


def ring(prime: float, seed: int) -> np.ndarray:
    out = synth_bell(RATE, SECONDS, seed, prime)
    t = np.arange(len(out)) / RATE
    # The great bell rings for ten seconds; a fighter's Toll dies in under two.
    envelope = np.exp(-t / 0.55) * 0.85 + 0.15 * np.exp(-t / 0.12)
    tail = np.clip((SECONDS - t) / FADE, 0.0, 1.0)
    out = out * (envelope * tail)[:, None]
    return (out / np.abs(out).max() * 10 ** (-1 / 20)).astype(np.float32)


def loudest_rms(samples: np.ndarray, rate: int) -> float:
    mono = samples.mean(axis=1) if samples.ndim == 2 else samples
    window = int(0.05 * rate)
    power = np.convolve(mono.astype(np.float64) ** 2, np.ones(window) / window, mode="valid")
    return 20 * np.log10(np.sqrt(power.max()) + 1e-12)


def decode(path: Path) -> tuple[np.ndarray, int]:
    sound = aud.Sound(str(path))
    rate = int(sound.specs[0])
    return np.asarray(sound.data()), rate


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out_dir = Path(args[0]) if args else SFX
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, prime, seed in TAKES:
        path = out_dir / f"{name}.mp3"
        aud.Sound.buffer(ring(prime, seed), RATE).write(
            str(path), rate=RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16,
            container=aud.CONTAINER_MP3, codec=aud.CODEC_MP3, bitrate=192000)
        data, rate = decode(path)
        print(f"[toll] {path.name}: {len(data) / rate:.3f} s, peak {20 * np.log10(np.abs(data).max()):.1f} dBFS, "
              f"loudest 50 ms {loudest_rms(data, rate):.1f} dBFS, {path.stat().st_size} bytes")
    for k in (1, 2, 3):
        data, rate = decode(SFX / f"reel_catch_{k}.mp3")
        print(f"[toll] reel_catch_{k}: loudest 50 ms {loudest_rms(data, rate):.1f} dBFS")


main()
