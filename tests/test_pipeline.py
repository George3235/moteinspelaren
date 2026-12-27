from datetime import datetime, timedelta

import pytest

from moteinspelaren import meetings, pipeline, retention, summarize, templates, transcribe
from moteinspelaren.tiers import Tier

UNDERLAG = {
    "punkter": [],
    "sammanfattning": {"i_korthet": "Kort.", "oppna_fragor": [], "nasta_mote": "ej angivet"},
}


@pytest.fixture
def meeting():
    folder = meetings.new_meeting("samtal")
    for name in ("mic.wav", "system.wav"):
        (folder / name).write_bytes(b"RIFF")
    meetings.write_meta(folder, meetings.read_meta(folder) | {"status": "inspelad", "langd_s": 60})
    line = {"start_s": 1, "slut_s": 2, "spar": "mic", "text": "Hej", "talare": "Du"}
    transcribe.write_transcript(folder, {"modell": "t", "segment": [line], "namn": {}})
    meetings.set_step(folder, "transkribering", "klar")
    meetings.set_step(folder, "talare", "klar")
    return folder


def fake_summarize(fail=False):
    def run(folder, tier, gpu, template, progress):
        if fail:
            raise summarize.SummarizeError("Språkmodellen gav inget svar.")
        (folder / summarize.UNDERLAG).write_text(__import__("json").dumps(UNDERLAG), "utf-8")
        return UNDERLAG

    return run


def test_audio_is_deleted_after_every_step_succeeded(meeting, monkeypatch):
    monkeypatch.setattr(summarize, "summarize_meeting", fake_summarize())
    pipeline.process(meeting, Tier.LATT, False, templates.load())
    assert not (meeting / "mic.wav").exists() and not (meeting / "system.wav").exists()
    assert (meeting / templates.NOTES).exists() and (meeting / templates.SUMMARY).exists()
    assert "ljud_raderat" in meetings.read_meta(meeting)


def test_audio_stays_when_a_step_failed(meeting, monkeypatch):
    monkeypatch.setattr(summarize, "summarize_meeting", fake_summarize(fail=True))
    with pytest.raises(summarize.SummarizeError):
        pipeline.process(meeting, Tier.LATT, False, templates.load())
    assert (meeting / "mic.wav").exists() and (meeting / "system.wav").exists()
    assert not pipeline.delete_audio(meeting)


def test_attendance_without_a_list_never_guesses_who_was_absent():
    data = {"segment": [{"talare": "Talare 1"}, {"talare": "Du"}], "namn": {"Talare 1": "Anna"}}
    assert pipeline._attendance(data, None) == {"deltagare": "Anna", "franvarande": "ej angivet"}


def test_attendance_list_gives_the_absent_from_the_board(tmp_path, monkeypatch):
    from moteinspelaren import paths

    paths.data_dir().mkdir(parents=True, exist_ok=True)
    (paths.data_dir() / "styrelse.txt").write_text("Anna\nBertil\nCecilia\n", "utf-8")
    result = pipeline._attendance({"segment": []}, ["Anna", "Cecilia"])
    assert result == {"deltagare": "Anna, Cecilia", "franvarande": "Bertil"}


def test_15_day_deletion_with_a_fake_clock(meeting, monkeypatch):
    monkeypatch.setattr(summarize, "summarize_meeting", fake_summarize())
    pipeline.process(meeting, Tier.LATT, False, templates.load())
    started = datetime.fromisoformat(meetings.read_meta(meeting)["startad"])

    assert retention.purge_expired(started + timedelta(days=14, hours=23)) == []
    assert (meeting / "transkript.json").exists()

    assert retention.purge_expired(started + timedelta(days=15)) == [meeting.name]
    left = sorted(p.name for p in meeting.iterdir())
    assert left == ["meta.json", "sammanfattning.md"]
    log = (meeting.parent.parent / "loggar" / "radering.log").read_text("utf-8")
    assert f"{meeting.name}: transkript, anteckningar, underlag" in log
    assert "Hej" not in log  # never what was said
    assert retention.purge_expired(started + timedelta(days=16)) == []


def test_a_new_transcript_puts_the_later_steps_back_to_waiting(meeting, monkeypatch):
    monkeypatch.setattr(summarize, "summarize_meeting", fake_summarize())
    meetings.set_step(meeting, "dokument", "klar")
    monkeypatch.setattr(transcribe, "model_path", lambda tier: meeting / "m.bin")
    monkeypatch.setattr(transcribe._Listener, "segments", lambda *a: [])
    transcribe.transcribe_meeting(meeting, Tier.LATT, False)
    steps = meetings.read_meta(meeting)["steg"]
    assert steps == {"transkribering": "klar", "talare": "väntar", "dokument": "väntar"}
    assert not pipeline.delete_audio(meeting) and (meeting / "mic.wav").exists()


def test_deletion_takes_whisper_leftovers_and_survives_a_locked_file(meeting, monkeypatch):
    (meeting / "mic.whisper.json").write_text("{}", "utf-8")
    real_unlink = type(meeting).unlink

    def unlink(path, *args, **kwargs):
        if path.name == "transkript.json":
            raise PermissionError("open in an editor")
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(type(meeting), "unlink", unlink)
    started = datetime.fromisoformat(meetings.read_meta(meeting)["startad"])
    assert retention.purge_expired(started + timedelta(days=15)) == [meeting.name]
    assert not (meeting / "mic.whisper.json").exists()
    assert (meeting / "transkript.json").exists()  # tried again at the next command


def test_a_meeting_without_speech_is_done_and_its_audio_deleted(meeting):
    transcribe.write_transcript(meeting, {"modell": "t", "segment": [], "namn": {}})
    # No language model is installed here, so this also shows it is never started.
    pipeline.process(meeting, Tier.LATT, False, templates.load())
    assert meetings.read_meta(meeting)["steg"]["dokument"] == "klar"
    assert not (meeting / "mic.wav").exists()
    summary = (meeting / templates.SUMMARY).read_text("utf-8")
    assert "Inget tal hittades" in summary and "AI-genererat utkast" in summary


def test_agenda_and_attendance_go_with_the_notes_after_15_days(meeting):
    (meeting / "dagordning.txt").write_text("1. Läger\n", "utf-8")
    meetings.write_meta(meeting, meetings.read_meta(meeting) | {"narvaro": ["Anna"]})
    later = datetime.now().astimezone() + timedelta(days=16)
    retention.purge_expired(later)
    assert not (meeting / "dagordning.txt").exists()
    assert "narvaro" not in meetings.read_meta(meeting)
    assert "närvaro" in (meeting.parent.parent / "loggar" / "radering.log").read_text("utf-8")


def test_reminder_three_days_before_deletion_is_given_once(meeting):
    started = datetime.fromisoformat(meetings.read_meta(meeting)["startad"])
    assert retention.reminders_due(started + timedelta(days=11)) == []
    assert retention.reminders_due(started + timedelta(days=12, minutes=1)) == [meeting.name]
    assert retention.reminders_due(started + timedelta(days=13)) == []  # only once


def test_no_reminder_when_the_notes_are_already_gone(meeting):
    (meeting / "transkript.json").unlink()
    started = datetime.fromisoformat(meetings.read_meta(meeting)["startad"])
    assert retention.reminders_due(started + timedelta(days=14)) == []
