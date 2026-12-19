"""Pure audio helpers: convert device audio to 16 kHz mono and keep tracks in sync.

Everything here works on int16 numpy arrays and has no side effects, so it is
easy to test without a microphone.
"""

import numpy as np

RATE = 16000  # what whisper.cpp wants


def to_mono_16k(pcm: bytes, rate: int, channels: int) -> np.ndarray:
    """Turn raw int16 device audio into 16 kHz mono int16."""
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    if rate % RATE == 0 and len(samples) % (rate // RATE) == 0:
        # Averaging each group of samples doubles as a simple low-pass filter.
        samples = samples.reshape(-1, rate // RATE).mean(axis=1)
    elif rate != RATE:
        count = round(len(samples) * RATE / rate)
        samples = np.interp(
            np.linspace(0, len(samples) - 1, count), np.arange(len(samples)), samples
        )
    return np.clip(np.round(samples), -32768, 32767).astype(np.int16)


def fit_to_clock(written: int, samples: np.ndarray, target: int, tolerance: int) -> np.ndarray:
    """Return what to append so the track ends close to the recording clock.

    `written` is how many samples the track already holds and `target` is where
    the clock says it should end after this write. A track that fell behind
    (silence gives no data, a device switch leaves a gap) gets silence first;
    a track that runs ahead (device clocks drift apart) loses its newest samples.
    Keeping every track within `tolerance` of the clock keeps them in sync.
    """
    end = written + len(samples)
    if end < target - tolerance:
        return np.concatenate([np.zeros(target - end, np.int16), samples])
    if end > target + tolerance:
        return samples[: max(0, target - written)]
    return samples


def level(samples: np.ndarray) -> float:
    """Loudness from 0 to 1, for the level meter."""
    if len(samples) == 0:
        return 0.0
    rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
    return min(1.0, rms / 8000)
