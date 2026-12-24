"""Measure how far apart the two tracks of a recording are, at the start and at the end.

Only works if the microphone also heard the computer's sound, so record the
test with speakers (not headphones) and let some talk or music play.
Usage: uv run python scripts/synk.py <mötesmapp>
"""

import sys
import wave
from pathlib import Path

import numpy as np

from moteinspelaren.audio import RATE

WINDOW_S = 30
MAX_LAG_S = 1.0


def read(path: Path) -> np.ndarray:
    with wave.open(str(path)) as wav:
        return np.frombuffer(wav.readframes(wav.getnframes()), np.int16).astype(np.float32)


def offset_s(mic: np.ndarray, system: np.ndarray) -> float:
    """How many seconds the mic track lags behind the system track (cross-correlation)."""
    size = 1 << (len(mic) + len(system)).bit_length()
    corr = np.fft.irfft(np.fft.rfft(mic, size) * np.conj(np.fft.rfft(system, size)), size)
    max_lag = int(MAX_LAG_S * RATE)
    lags = np.concatenate([corr[-max_lag:], corr[: max_lag + 1]])
    return (np.argmax(lags) - max_lag) / RATE


def main(folder: Path) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    mic, system = read(folder / "mic.wav"), read(folder / "system.wav")
    window = WINDOW_S * RATE
    print(f"Längd: mikrofon {len(mic) / RATE:.1f} s, datorljud {len(system) / RATE:.1f} s")
    print(f"Skillnad i början: {offset_s(mic[:window], system[:window]) * 1000:+.0f} ms")
    print(f"Skillnad i slutet: {offset_s(mic[-window:], system[-window:]) * 1000:+.0f} ms")
    print("Krav: högst ±100 ms. Ljudets väg från högtalare till mikrofon lägger till några ms.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
