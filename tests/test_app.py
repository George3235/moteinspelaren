import json
import threading
import time
from datetime import datetime

import pytest

from moteinspelaren import app, meetings, paths, templates, transcribe
from moteinspelaren.recording import RecordingError
from moteinspelaren.tiers import Tier


class FakeRecorder:
    """Stands in for the real recorder: no sound card needed."""

    def __init__(self, folder, mode, fail=None, length=30.0):
        self.folder, self.mode = folder, mode
        self.fail, self.length = fail, length
        self.paused, self.sensitive_pauses = False, 0
        self.elapsed_s = 0.0
        self.device_switches = []

    def start(self):
        if self.fail:
            raise self.fail

    def tick(self):
        return {"mic": 0.1}

    def pause(self, sensitive=False):
        self.paused = True
        self.sensitive_pauses += sensitive

    def resume(self):
        self.paused = False

    def stop(self):
        meta = meetings.read_meta(self.folder) | {"langd_s": self.length, "status": "inspelad"}
        meetings.write_meta(self.folder, meta)
        return meta


class FakeProcess:
    def __init__(self, error=None):
        self.error, self.calls = error, []
        self.done = threading.Event()

    def __call__(self, folder, tier, gpu, template, present, count, **progress):
        self.calls.append((folder.name, template.name, count))
        progress["report"]("Skriver ut vad som sades …")
        self.done.set()
        if self.error:
            raise self.error


def make_api(process=None, recorder=FakeRecorder):
    api = app.Api(recorder_factory=recorder, process=process or FakeProcess())
    api._tier = Tier.LATT  # no hardware detection in tests
    return api


def wait_until_done(api):
    for _ in range(200):
        if api.processing_state()["klar"]:
            return api.processing_state()
        time.sleep(0.01)
    raise AssertionError("processing never finished")


@pytest.fixture
def meeting():
    folder = meetings.new_meeting("samtal")
    lines = [
        {"start_s": 1, "slut_s": 2, "spar": "system", "text": "Hej", "talare": "Talare 1"},
        {"start_s": 3, "slut_s": 4, "spar": "mic", "text": "Hallå", "talare": "Du"},
    ]
    transcribe.write_transcript(folder, {"modell": "t", "segment": lines, "namn": {}})
    notes = "# Anteckningar\n\n## §1 Öppnande\n\n---\n## Transkript\n\n[00:00:01] Hej"
    (folder / templates.NOTES).write_text(notes, "utf-8")
    return folder


def test_overview_lists_meetings_newest_first_with_the_standard_template(meeting):
    meetings.new_meeting("fysiskt", now=datetime(2020, 1, 1, 10, 0).astimezone())
    data = make_api().overview()
    assert [m["id"] for m in data["moten"]][0] == meeting.name
    assert data["mallar"][0] == templates.STANDARD
    assert data["moten"][0]["klar"] is False


def test_meeting_splits_off_the_transcript_and_lists_speakers(meeting):
    (paths.data_dir() / "styrelse.txt").write_text("Anna Ek\n", "utf-8")
    data = make_api().meeting(meeting.name)
    assert "Transkript" not in data["anteckningar"]
    assert [s["etikett"] for s in data["talare"]] == ["Talare 1", "Du"]
    assert data["transkript"][0] == {
        "tid": "00:00:01",
        "talare": "Talare 1",
        "namn": "Talare 1",
        "text": "Hej",
    }
    assert data["forslag"] == ["Anna Ek"]


def test_an_unknown_meeting_is_a_message_not_a_crash():
    api = make_api()
    assert "fel" in api.meeting("2020-01-01_0000")
    assert "fel" in api.rename("2020-01-01_0000", "Talare 1", "Anna")
    assert "fel" in api.process("2020-01-01_0000")


def test_rename_gives_the_speaker_a_name(meeting):
    data = make_api().rename(meeting.name, "Talare 1", "  Anna  ")
    assert data["talare"][0]["namn"] == "Anna"
    assert (
        json.loads((meeting / "transkript.json").read_text("utf-8"))["namn"]["Talare 1"] == "Anna"
    )


def test_recording_stores_template_and_count_then_processes_on_stop():
    process = FakeProcess()
    api = make_api(process)
    state = api.start_recording("fysiskt", "", 3)
    assert state["aktiv"] and state["lage"] == "fysiskt"
    meta = meetings.read_meta(meetings.find(state["mote"]))
    assert meta["antal"] == 3 and meta["mall"] is None
    assert "fel" in api.start_recording("samtal", None, None)  # one at a time

    api.pause()
    assert api.recording_state()["pausad"]
    api.pause()
    assert not api.recording_state()["pausad"]

    assert api.stop()["aktiv"] is False
    assert wait_until_done(api)["fel"] is None
    assert process.calls == [(state["mote"], templates.STANDARD, 3)]


def test_a_sensitive_point_pauses_once():
    api = make_api()
    api.start_recording("samtal", None, None)
    recorder = api._recorder
    api.sensitive()
    api.sensitive()
    assert recorder.paused and recorder.sensitive_pauses == 1
    api.stop()


def test_a_too_short_recording_is_not_processed():
    process = FakeProcess()
    api = make_api(process, lambda folder, mode: FakeRecorder(folder, mode, length=0.4))
    api.start_recording("samtal", None, None)
    api.stop()
    assert process.calls == []


def test_a_device_that_fails_to_open_leaves_no_empty_meeting():
    def broken(folder, mode):
        return FakeRecorder(folder, mode, fail=OSError("no device"))

    api = make_api(recorder=broken)
    assert api.start_recording("samtal", None, None) == {"fel": app.DEVICE_ERROR}
    assert api.overview()["moten"] == []

    def refused(folder, mode):
        return FakeRecorder(folder, mode, fail=RecordingError("Ingen mikrofon hittades."))

    assert make_api(recorder=refused).start_recording("samtal", None, None) == {
        "fel": "Ingen mikrofon hittades."
    }


def test_a_failed_step_is_shown_and_an_unexpected_error_hides_details(meeting, caplog):
    from moteinspelaren import summarize

    api = make_api(FakeProcess(summarize.SummarizeError("Språkmodellen saknas.")))
    api.process(meeting.name)
    assert wait_until_done(api)["fel"] == "Språkmodellen saknas."

    api = make_api(FakeProcess(ValueError("Anna sa något hemligt")))
    api.process(meeting.name)
    assert "Anna" not in wait_until_done(api)["fel"]
    assert "Anna" not in caplog.text and "ValueError" in caplog.text


def test_only_one_meeting_is_processed_at_a_time(meeting):
    process = FakeProcess()
    api = make_api(process)
    api._work["klar"] = False
    assert "fel" in api.process(meeting.name)
    assert "fel" in api.start_recording("samtal", None, None)


def test_the_page_is_opened_as_a_file_so_no_web_server_starts():
    from webview.util import is_local_url

    assert app.PAGE.exists()
    assert not is_local_url(app.PAGE.as_uri())  # pywebview only serves "local" urls


def test_export_asks_where_and_writes_the_file(meeting, tmp_path, monkeypatch):
    api = make_api()
    target = tmp_path / "ut"
    monkeypatch.setattr(api, "_ask_path", lambda name, fmt: target.with_suffix(f".{fmt}"))
    assert api.export(meeting.name, "anteckningar", "md") == {"fil": "ut.md"}
    assert "## Transkript" in target.with_suffix(".md").read_text("utf-8")
    assert api.export(meeting.name, "anteckningar", "docx") == {"fil": "ut.docx"}
    assert "fel" in api.export(meeting.name, "sammanfattning", "md")  # not written yet
    assert "fel" in api.export(meeting.name, "anteckningar", "exe")

    monkeypatch.setattr(api, "_ask_path", lambda name, fmt: None)
    assert api.export(meeting.name, "anteckningar", "md") == {"avbrutet": True}


def test_document_gives_markdown_for_notion(meeting):
    text = make_api().document(meeting.name, "anteckningar")["text"]
    assert text.startswith("# Anteckningar\n\n## §1")
    assert make_api().meeting(meeting.name)["finns"] == {
        "sammanfattning": False,
        "anteckningar": True,
    }
