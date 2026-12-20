import json

import pytest

from moteinspelaren import meetings, paths, transcribe
from moteinspelaren.tiers import Tier


def whisper_json(*lines):
    """What whisper-cli writes with -oj: (from_ms, to_ms, text) per line."""
    return {
        "transcription": [{"offsets": {"from": a, "to": b}, "text": f" {t}"} for a, b, t in lines]
    }


@pytest.fixture
def meeting(monkeypatch):
    folder = meetings.new_meeting("samtal")
    (folder / "mic.wav").write_bytes(b"")
    (folder / "system.wav").write_bytes(b"")
    meta = meetings.read_meta(folder)
    meetings.write_meta(folder, meta | {"status": "inspelad"})
    monkeypatch.setattr(transcribe, "model_path", lambda tier: paths.data_dir() / "model.bin")
    monkeypatch.setattr(
        transcribe, "whisper_exe", lambda gpu: f"whisper-{'vulkan' if gpu else 'cpu'}"
    )
    return folder


class FakeWhisper:
    def __init__(self, outputs, fail_on_gpu=False):
        self.outputs, self.fail_on_gpu, self.calls = outputs, fail_on_gpu, []

    def __call__(self, exe, model, wav, out, progress):
        self.calls.append((exe, wav.name))
        if self.fail_on_gpu and exe == "whisper-vulkan":
            return False
        progress(100)
        out.write_text(json.dumps(self.outputs[wav.name]), "utf-8")
        return True


def test_tracks_are_merged_in_time_order_and_saved(meeting):
    fake = FakeWhisper(
        {
            "mic.wav": whisper_json((5000, 7000, "Jag håller med.")),
            "system.wav": whisper_json((1000, 4000, "Ska vi köpa en grill?"), (8000, 9000, "Bra.")),
        }
    )
    transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=True, run=fake)
    saved = json.loads((meeting / "transkript.json").read_text("utf-8"))
    assert saved["modell"] == "kb-whisper-small-q5_0"
    assert [(s["start_s"], s["spar"], s["text"]) for s in saved["segment"]] == [
        (1.0, "system", "Ska vi köpa en grill?"),
        (5.0, "mic", "Jag håller med."),
        (8.0, "system", "Bra."),
    ]
    assert meetings.read_meta(meeting)["steg"] == {"transkribering": "klar"}
    assert not list(meeting.glob("*.whisper.json"))  # no extra copies of the text


def test_falls_back_to_cpu_when_vulkan_fails(meeting):
    fake = FakeWhisper({"mic.wav": whisper_json(), "system.wav": whisper_json()}, fail_on_gpu=True)
    transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=True, run=fake)
    assert [exe for exe, _ in fake.calls] == ["whisper-vulkan", "whisper-cpu"] * 2


def test_failure_keeps_audio_and_marks_the_step(meeting):
    def broken(*args):
        return False

    with pytest.raises(transcribe.TranscribeError):
        transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=False, run=broken)
    assert meetings.read_meta(meeting)["steg"] == {"transkribering": "misslyckades"}
    assert (meeting / "mic.wav").exists()
    assert not (meeting / "transkript.json").exists()


def test_missing_model_gives_a_swedish_hint():
    with pytest.raises(transcribe.TranscribeError, match="models download --tier mellan"):
        transcribe.model_path(Tier.MELLAN)


def test_missing_vulkan_build_falls_back_to_cpu(meeting, monkeypatch):
    def exe(gpu):
        if gpu:
            raise transcribe.TranscribeError("saknas")
        return "whisper-cpu"

    monkeypatch.setattr(transcribe, "whisper_exe", exe)
    fake = FakeWhisper({"mic.wav": whisper_json(), "system.wav": whisper_json()})
    transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=True, run=fake)
    assert [exe for exe, _ in fake.calls] == ["whisper-cpu", "whisper-cpu"]


def test_a_meeting_still_recording_is_refused(meeting):
    meetings.write_meta(meeting, meetings.read_meta(meeting) | {"status": "spelar in"})
    with pytest.raises(transcribe.TranscribeError, match="spelas in"):
        transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=False, run=FakeWhisper({}))


def test_unreadable_whisper_output_gives_a_swedish_error(meeting):
    def garbage(exe, model, wav, out, progress):
        out.write_bytes(b"{not json \xff")
        return True

    with pytest.raises(transcribe.TranscribeError, match="inte gick att läsa"):
        transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=False, run=garbage)
    assert meetings.read_meta(meeting)["steg"] == {"transkribering": "misslyckades"}
    assert not list(meeting.glob("*.whisper.json"))


def test_leftovers_from_a_crash_are_removed(meeting):
    (meeting / "mic.whisper.json").write_text("text", "utf-8")
    (meeting / "transkript.json.tmp").write_text("text", "utf-8")
    fake = FakeWhisper({"mic.wav": whisper_json(), "system.wav": whisper_json()})
    transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=False, run=fake)
    assert sorted(p.name for p in meeting.iterdir()) == [
        "meta.json",
        "mic.wav",
        "system.wav",
        "transkript.json",
    ]


def test_start_after_a_long_silence_comes_from_the_word_times():
    # Real whisper -ojf output after 60 s of silence: from=43.67 s is wrong, to=106.31 s is right.
    def token(text, a, b):
        return {"text": text, "offsets": {"from": a, "to": b}}

    item = {
        "offsets": {"from": 43670, "to": 106310},
        "text": " Finns det några övriga frågor?",
        "tokens": [token("[_BEG_]", 0, 0), token(" Fin", 13020, 13250), token("?", 14700, 14930)],
    }
    assert transcribe._start_s(item) == pytest.approx(104.4, abs=0.01)
