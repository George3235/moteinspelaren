import numpy as np

from moteinspelaren import audio


def stereo_48k(values):
    return np.repeat(np.array(values, np.int16), 2).tobytes()


def test_48k_stereo_becomes_16k_mono():
    out = audio.to_mono_16k(stereo_48k([300] * 480), 48000, 2)
    assert len(out) == 160
    assert (out == 300).all()


def test_44_1k_gives_exact_length_per_10_ms():
    pcm = np.full(441, 1000, np.int16).tobytes()
    out = audio.to_mono_16k(pcm, 44100, 1)
    assert len(out) == 160
    assert (out == 1000).all()


def test_left_and_right_are_averaged():
    pcm = np.array([1000, -1000] * 3, np.int16).tobytes()
    assert (audio.to_mono_16k(pcm, 48000, 2) == 0).all()


def test_behind_clock_gets_silence_first():
    new = np.ones(100, np.int16)
    out = audio.fit_to_clock(written=0, samples=new, target=1000, tolerance=50)
    assert len(out) == 1000
    assert (out[:900] == 0).all() and (out[900:] == 1).all()


def test_ahead_of_clock_drops_newest():
    out = audio.fit_to_clock(
        written=1000, samples=np.ones(500, np.int16), target=1100, tolerance=50
    )
    assert len(out) == 100


def test_within_tolerance_is_untouched():
    new = np.ones(100, np.int16)
    assert len(audio.fit_to_clock(written=0, samples=new, target=120, tolerance=50)) == 100


def test_level_of_silence_is_zero():
    assert audio.level(np.zeros(10, np.int16)) == 0.0
    assert audio.level(np.array([], np.int16)) == 0.0
    assert audio.level(np.full(10, 32000, np.int16)) == 1.0
