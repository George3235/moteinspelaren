import json

import pytest

from moteinspelaren import children, hardware, meetings, paths, transcribe
from moteinspelaren.tiers import Tier


@pytest.fixture
def meeting(monkeypatch):
    folder = meetings.new_meeting("samtal")
    (folder / "mic.wav").write_bytes(b"")
    (folder / "system.wav").write_bytes(b"")
    meta = meetings.read_meta(folder)
    meetings.write_meta(folder, meta | {"status": "inspelad"})
    monkeypatch.setattr(transcribe, "model_path", lambda tier: paths.data_dir() / "model")
    hardware.gpu_failed.clear()
    return folder


class FakeSpeech:
    """Stands in for loading the model; lines are (start, end, text) per track file."""

    def __init__(self, lines=None, fail_on_gpu=False, error=None):
        self.lines, self.fail_on_gpu, self.error = lines or {}, fail_on_gpu, error
        self.calls = []

    def __call__(self, model, gpu):
        fake = self

        class Recognizer:
            def transcribe(self, wav, progress):
                fake.calls.append((gpu, wav.name))
                if fake.error or (gpu and fake.fail_on_gpu):
                    raise fake.error or RuntimeError("graphics card")
                progress(100)
                return fake.lines.get(wav.name, [])

        return Recognizer()


def test_tracks_are_merged_in_time_order_and_saved(meeting):
    fake = FakeSpeech(
        {
            "mic.wav": [(5.0, 7.0, "Jag håller med.")],
            "system.wav": [(1.0, 4.0, "Ska vi köpa en grill?"), (8.0, 9.0, "Bra.")],
        }
    )
    transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=True, load=fake)
    saved = json.loads((meeting / "transkript.json").read_text("utf-8"))
    assert saved["modell"] == "kb-whisper-small"
    assert [(s["start_s"], s["spar"], s["text"]) for s in saved["segment"]] == [
        (1.0, "system", "Ska vi köpa en grill?"),
        (5.0, "mic", "Jag håller med."),
        (8.0, "system", "Bra."),
    ]
    assert meetings.read_meta(meeting)["steg"] == {"transkribering": "klar"}


def test_the_processor_takes_over_when_the_graphics_card_fails(meeting):
    fake = FakeSpeech(fail_on_gpu=True)
    transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=True, load=fake)
    assert fake.calls == [(True, "mic.wav"), (False, "mic.wav"), (False, "system.wav")]
    assert hardware.gpu_failed.is_set()


def test_failure_keeps_audio_and_marks_the_step(meeting):
    with pytest.raises(transcribe.TranscribeError, match="misslyckades"):
        fake = FakeSpeech(error=MemoryError())
        transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=False, load=fake)
    assert meetings.read_meta(meeting)["steg"] == {"transkribering": "misslyckades"}
    assert (meeting / "mic.wav").exists()
    assert not (meeting / "transkript.json").exists()


def test_the_message_says_when_windows_blocked_a_file(meeting):
    error = ImportError("DLL load failed: en princip för programkontroll har blockerat filen.")
    with pytest.raises(transcribe.TranscribeError) as raised:
        fake = FakeSpeech(error=error)
        transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=True, load=fake)
    assert str(raised.value) == children.BLOCKED


def test_a_bad_recording_is_not_blamed_on_the_graphics_card(meeting):
    fake = FakeSpeech(error=ValueError())
    with pytest.raises(transcribe.TranscribeError):
        transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=True, load=fake)
    assert fake.calls == [(True, "mic.wav")]
    assert not hardware.gpu_failed.is_set()


def test_missing_model_gives_a_swedish_hint():
    with pytest.raises(transcribe.TranscribeError, match="Ladda ner"):
        transcribe.model_path(Tier.MELLAN)


def test_a_meeting_still_recording_is_refused(meeting):
    meetings.write_meta(meeting, meetings.read_meta(meeting) | {"status": "spelar in"})
    with pytest.raises(transcribe.TranscribeError, match="spelas in"):
        transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=False, load=FakeSpeech())


def test_leftovers_from_a_crash_are_removed(meeting):
    (meeting / "mic.whisper.json").write_text("text", "utf-8")
    (meeting / "transkript.json.tmp").write_text("text", "utf-8")
    transcribe.transcribe_meeting(meeting, Tier.LATT, gpu=False, load=FakeSpeech())
    assert sorted(p.name for p in meeting.iterdir()) == [
        "meta.json",
        "mic.wav",
        "system.wav",
        "transkript.json",
    ]
