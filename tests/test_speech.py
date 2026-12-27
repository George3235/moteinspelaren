import json
import wave

import numpy as np
import pytest

from moteinspelaren import speech

STEPS = speech.RATE / speech.VAD_STEP  # probabilities per second


def probabilities(*parts):
    """(seconds, probability) pairs as the array the speech detector gives."""
    return np.concatenate([np.full(int(s * STEPS), p, np.float32) for s, p in parts])


def seconds(windows):
    return [(round(a / speech.RATE), round(b / speech.RATE)) for a, b in windows]


def test_only_the_apps_own_kind_of_track_is_read(tmp_path):
    with wave.open(str(tmp_path / "a.wav"), "wb") as track:
        track.setparams((1, 2, speech.RATE, 0, "NONE", ""))
        track.writeframes(np.array([0, 16384], np.int16).tobytes())
    assert list(speech.read_wav(tmp_path / "a.wav")) == [0, 0.5]
    with wave.open(str(tmp_path / "b.wav"), "wb") as track:
        track.setparams((2, 2, 44100, 0, "NONE", ""))
        track.writeframes(b"")
    with pytest.raises(ValueError):
        speech.read_wav(tmp_path / "b.wav")


def test_silence_and_short_clicks_give_nothing():
    p = probabilities((10, 0.1), (0.1, 0.9), (10, 0.1))
    assert speech.windows(p, 320_000) == []


def test_speech_close_together_shares_a_window_and_long_silence_is_left_out():
    p = probabilities((5, 0.9), (1, 0.1), (5, 0.9), (60, 0.1), (5, 0.9))
    assert seconds(speech.windows(p, 76 * speech.RATE)) == [(0, 11), (71, 76)]


def test_speech_without_a_pause_is_cut_where_it_is_quietest():
    p = probabilities((25, 0.9), (0.2, 0.6), (25, 0.9))
    parts = speech.windows(p, len(p) * speech.VAD_STEP)
    assert seconds(parts) == [(0, 25), (25, 50)]
    assert all(b - a <= speech.WINDOW_S * speech.RATE for a, b in parts)


def test_the_sound_picture_has_whispers_shape():
    tone = np.sin(np.arange(speech.RATE) * 0.3).astype(np.float32)
    assert speech.features(tone, 80).shape == (1, 80, 3000)
    assert speech.features(tone, 128).shape == (1, 128, 3000)


def test_a_stuck_model_is_noticed():
    assert speech.is_looping([1, 2] + [7, 8, 9] * 6)
    assert not speech.is_looping([7, 8, 9] * 3)


@pytest.fixture
def recognizer(tmp_path):
    # As in the real word list: one character per byte, Ġ is a space.
    words = {"<|endoftext|>": 0, "Hej": 1, "ĠdÃ¥": 2, "Ã¶": 3}
    special = {
        "<|startoftranscript|>": 4,
        "<|sv|>": 5,
        "<|transcribe|>": 6,
        "<|notimestamps|>": 7,
    }
    files = {
        "config.json": {
            "num_mel_bins": 80,
            "decoder_attention_heads": 2,
            "d_model": 4,
            "eos_token_id": 0,
        },
        "generation_config.json": {},
        "vocab.json": words,
        "added_tokens.json": special,
    }
    for name, content in files.items():
        (tmp_path / name).write_text(json.dumps(content), "utf-8")
    return speech.Recognizer(tmp_path, tmp_path / "vad.onnx", False, session=lambda m, g: None)


def at(recognizer, s):
    return recognizer.first_time + round(s / 0.02)


def test_time_tokens_cut_the_text_into_lines(recognizer):
    tokens = [at(recognizer, 0), 1, at(recognizer, 2), at(recognizer, 3), 2, at(recognizer, 5)]
    assert recognizer._split(tokens, 10) == ([(0, 2, "Hej"), (3, 5, "då")], 10)


def test_a_line_cut_off_by_the_window_is_heard_again(recognizer):
    tokens = [at(recognizer, 0), 1, at(recognizer, 20), at(recognizer, 27), 2]
    assert recognizer._split(tokens, 30) == ([(0, 20, "Hej")], 20)


def test_swedish_letters_come_back_from_their_bytes(recognizer):
    assert recognizer.text([3]) == "ö"


def test_each_window_gets_its_place_in_the_recording(recognizer, monkeypatch):
    monkeypatch.setattr(
        recognizer, "_decode", lambda audio: [at(recognizer, 1), 1, at(recognizer, 2)]
    )
    audio = np.zeros(100 * speech.RATE, np.float32)
    done = []
    lines = recognizer.lines(
        audio, [(0, 10 * speech.RATE), (50 * speech.RATE, 60 * speech.RATE)], done.append
    )
    assert lines == [(1, 2, "Hej"), (51, 52, "Hej")]
    assert done == [10, 60]


def test_a_full_stop_must_be_followed_by_a_time(recognizer):
    recognizer.words[2] = "."  # below first_time, so a word
    scores = np.zeros(recognizer.first_time + 10)
    recognizer._after_a_sentence_comes_a_time(scores, [1])
    assert np.isfinite(scores).all()
    recognizer._after_a_sentence_comes_a_time(scores, [1, 2])
    assert set(np.flatnonzero(np.isfinite(scores))) == {
        0,
        *range(recognizer.first_time, len(scores)),
    }


def test_short_dips_do_not_make_speech_look_too_short():
    p = probabilities(*[(0.2, 0.9), (0.05, 0.1)] * 100)
    assert speech.windows(p, len(p) * speech.VAD_STEP)


def test_windows_never_overlap():
    p = probabilities((70, 0.9))
    parts = speech.windows(p, len(p) * speech.VAD_STEP)
    assert all(a[1] <= b[0] for a, b in zip(parts, parts[1:], strict=False))


def test_a_stuck_model_does_not_swallow_the_rest_of_the_window(recognizer):
    start, stop = at(recognizer, 0), at(recognizer, 4)
    lines, used = recognizer._cut_off([start, 1, stop, stop] + [2] * 8, 30)
    assert lines == [(0, 4, "Hej")] and used == 4
    lines, used = recognizer._cut_off([start] + [1] * 8, 30)
    assert lines == [(0, speech.SKIP_S, "Hej")] and used == speech.SKIP_S


def test_a_line_never_ends_before_it_began(recognizer):
    lines, _ = recognizer._split([at(recognizer, 10), 1, at(recognizer, 5)], 30)
    assert lines == [(10, 10, "Hej")]
