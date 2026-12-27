import errno
import json
import threading
import time
from datetime import datetime

import pytest

from moteinspelaren import app, meetings, paths, templates, transcribe
from moteinspelaren.hardware import Hardware
from moteinspelaren.recording import DiskFullError, RecordingError
from moteinspelaren.tiers import GIB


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
    api._info = Hardware(8 * GIB, [])  # no hardware detection in tests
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
    assert data["mallar"][0]["id"] == templates.STANDARD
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


class FakeTask:
    """A .NET task. Reading Result too early freezes the real window, so here it fails."""

    def __init__(self, polls=0, faulted=False, result=True):
        self.polls, self.IsFaulted, self.IsCanceled = polls, faulted, False
        self._result = result

    @property
    def IsCompleted(self):
        self.polls -= 1
        return self.polls < 0

    @property
    def Result(self):
        assert self.polls < 0 and not self.IsFaulted
        return self._result


def test_the_pdf_is_awaited_without_blocking_the_window():
    assert app._finished(FakeTask(polls=3))
    assert not app._finished(FakeTask(result=False))
    assert not app._finished(FakeTask(faulted=True))
    assert not app._finished(FakeTask(polls=1000), timeout_s=0.1)


def test_document_gives_markdown_for_notion(meeting):
    text = make_api().document(meeting.name, "anteckningar")["text"]
    assert text.startswith("# Anteckningar\n\n## §1")
    assert make_api().meeting(meeting.name)["finns"] == {
        "sammanfattning": False,
        "anteckningar": True,
    }


def test_templates_through_the_bridge(tmp_path, monkeypatch):
    api = make_api()
    copy_id = api.copy_template(templates.STANDARD)["id"]
    data = api.template(copy_id)
    assert data["egen"] and "datum" in data["falt"]
    assert api.save_template(copy_id, data | {"namn": "Årsmöte"}) == {"id": copy_id}
    assert [m["namn"] for m in api.overview()["mallar"]] == ["Styrelsemöte", "Årsmöte"]
    assert "fel" in api.save_template(templates.STANDARD, data)

    monkeypatch.setattr(api, "_ask_path", lambda name, fmt: tmp_path / name)
    assert api.export_template(copy_id) == {"fil": "Mall Årsmöte.toml"}
    monkeypatch.setattr(api, "_ask_open", lambda fmt: tmp_path / "Mall Årsmöte.toml")
    assert api.import_template()["id"] == "Årsmöte"  # the copy kept its file name
    assert api.delete_template(copy_id) == {}
    assert "fel" in api.delete_template(copy_id)


def test_rewrite_with_another_template_keeps_the_transcript(meeting):
    process = FakeProcess()
    api = make_api(process)
    copy_id = api.copy_template(templates.STANDARD)["id"]
    assert "fel" in api.rewrite(meeting.name, "finns-inte")
    api.rewrite(meeting.name, copy_id)
    wait_until_done(api)
    assert process.calls == [(meeting.name, copy_id, None)]
    assert api.meeting(meeting.name)["mall"] == copy_id
    (meeting / transcribe.TRANSCRIPT).unlink()
    assert "raderat" in api.rewrite(meeting.name, copy_id)["fel"]


def test_attendance_and_agenda_reach_the_processing():
    process = FakeProcess()
    calls = []
    original = process.__call__

    def record_present(folder, tier, gpu, template, present, count, **progress):
        calls.append(present)
        return original(folder, tier, gpu, template, present, count, **progress)

    api = make_api(record_present)
    state = api.start_recording(
        "fysiskt", None, None, [" Anna  Ek", "Bertil", "Bertil"], "1. Läger\n"
    )
    folder = meetings.find(state["mote"])
    assert (folder / "dagordning.txt").read_text("utf-8") == "1. Läger\n"
    api.stop()
    wait_until_done(api)
    assert calls == [["Anna Ek", "Bertil"]]

    assert api.set_attendance(folder.name, []) == {}
    assert "narvaro" not in meetings.read_meta(folder)  # nobody ticked: not known


def test_association_through_the_bridge():
    api = make_api()
    assert "fel" in api.save_association({"styrelse": [{"namn": "Ek, Anna"}]})
    saved = api.save_association({"organisation": "UF", "styrelse": [{"namn": "Anna"}]})
    assert saved["styrelse"] == [{"namn": "Anna", "roll": ""}]


def test_busy_while_recording_and_told_when_processing_ends():
    api = make_api()
    told = []
    api._on_processed = lambda meeting_id, ok: told.append(ok)
    assert not api.is_busy()
    state = api.start_recording("fysiskt", None, None)
    assert api.is_busy()
    api.stop()
    wait_until_done(api)
    assert not api.is_busy()
    assert told == [True]
    assert state["mote"]


def test_told_when_processing_fails():
    api = make_api(FakeProcess(error=RuntimeError("Anna sa något hemligt")))
    told = []
    api._on_processed = lambda meeting_id, ok: told.append(ok)
    api.start_recording("fysiskt", None, None)
    api.stop()
    wait_until_done(api)
    assert told == [False]


def test_edits_through_the_bridge(meeting):
    api = make_api()
    assert api.editable(meeting.name, "anteckningar")["text"].startswith("# Anteckningar")
    assert "fel" in api.editable(meeting.name, "okänt")
    assert "fel" in api.delete_lines(meeting.name, [{"index": 0, "text": "fel text"}])
    result = api.delete_lines(meeting.name, [{"index": 0, "text": "Hej"}])
    assert result["antal"] == 1


def test_delete_meeting_through_the_bridge(meeting):
    api = make_api()
    api.start_recording("fysiskt", None, None)
    recording = api.recording_state()["mote"]
    assert "fel" in api.delete_meeting(recording)  # not while it is being recorded
    assert api.delete_meeting(meeting.name) == {}
    assert meetings.find(meeting.name) is None
    api.stop()
    wait_until_done(api)


def test_gdpr_through_the_bridge():
    api = make_api()
    assert api.tick_gdpr("gdpr_informerade", True)["gdpr_informerade"] is True
    assert "fel" in api.tick_gdpr("x", True)
    assert set(api.gdpr()["texter"]) == {"beslut", "information", "samtycke"}


def test_failed_start_leaves_no_agenda_behind():
    def broken(folder, mode):
        return FakeRecorder(folder, mode, fail=RecordingError("Ingen mikrofon."))

    api = make_api(recorder=broken)
    assert api.start_recording("fysiskt", None, None, ["Anna"], "1. Hemligt\n")["fel"]
    assert list(meetings.meetings_dir().iterdir()) == []


def test_setup_suggests_a_tier_and_downloads_nothing_by_itself(monkeypatch):
    api = make_api()
    monkeypatch.setattr(api._downloader, "_fetch", lambda *args: pytest.fail("downloaded"))
    setup = api.setup()
    assert setup["guide_klar"] is False
    assert [t["id"] for t in setup["nivaer"] if t["foreslagen"]] == ["latt"]
    changed = api.choose_tier("mellan")
    assert [t["id"] for t in changed["nivaer"] if t["vald"]] == ["mellan"]
    assert "fel" in api.choose_tier("enorm")
    api.finish_guide()
    assert api.setup()["guide_klar"] is True


def test_unused_models_are_not_deleted_while_the_app_works():
    api = make_api()
    leftover = paths.data_dir() / "modeller" / "kb-whisper-large" / "encoder_model_q4.onnx"
    leftover.parent.mkdir(parents=True)
    leftover.write_bytes(b"x")
    assert api.setup()["oanvant_gb"] == 0.1
    api._work["klar"] = False
    assert "fel" in api.delete_unused_models()
    assert leftover.exists()
    api._work["klar"] = True
    assert api.delete_unused_models()["oanvant_gb"] == 0
    assert not leftover.exists()


def test_update_page_opens_only_after_a_newer_version_was_found(monkeypatch):
    opened = []
    monkeypatch.setattr(app.webbrowser, "open", opened.append)
    monkeypatch.setattr(app.updates, "newer_version", lambda current: "9.0.0")
    api = make_api()
    api.open_update_page()
    assert opened == []
    assert api.check_update() == {"ny": "9.0.0"}
    api.open_update_page()
    assert opened == ["https://github.com/George3235/moteinspelaren/releases/tag/v9.0.0"]


def test_the_app_stops_by_itself_when_the_disk_is_full():
    class FullDisk(FakeRecorder):
        def tick(self):
            raise DiskFullError

    api = make_api(recorder=FullDisk)
    told = []
    api._on_stopped = told.append
    api.start_recording("fysiskt", "", None)
    for _ in range(200):
        if told:
            break
        time.sleep(0.01)
    state = api.recording_state()
    assert not state["aktiv"] and "disken är full" in state["stoppad"]
    assert told == [state["stoppad"]]
    assert state["bearbetning"]["mote"]  # what was recorded is processed as usual


def test_the_recording_survives_an_unexpected_audio_error():
    class Flaky(FakeRecorder):
        ticks = 0

        def tick(self):
            Flaky.ticks += 1
            if Flaky.ticks == 1:
                raise RuntimeError("COM")
            return {"mic": 0.1}

    api = make_api(recorder=Flaky)
    api.start_recording("fysiskt", "", None)
    for _ in range(200):
        if api.recording_state()["nivaer"]:
            break
        time.sleep(0.01)
    assert api.recording_state()["nivaer"] == {"mic": 0.1}
    api.stop()


def test_a_silent_microphone_is_pointed_out(monkeypatch):
    monkeypatch.setattr(app, "MUTED_AFTER_S", 0.05)

    class Muted(FakeRecorder):
        def tick(self):
            return {"mic": 0.0, "system": 0.5}

    api = make_api(recorder=Muted)
    assert api.start_recording("samtal", "", None)["mikrofon_tyst"] is False
    time.sleep(0.2)
    assert api.recording_state()["mikrofon_tyst"] is True
    api.stop()


def test_a_damaged_meeting_does_not_hide_the_others(meeting):
    broken = meetings.meetings_dir() / "2026-01-01_1200"
    broken.mkdir()
    (broken / "meta.json").write_text("", "utf-8")
    overview = make_api().overview()
    assert [m["id"] for m in overview["moten"]] == [meeting.name]
    assert overview["olasbara"] == 1


def test_a_full_disk_during_processing_is_said_in_plain_swedish(meeting):
    api = make_api(FakeProcess(OSError(errno.ENOSPC, "No space left on device")))
    api.process(meeting.name)
    assert wait_until_done(api)["fel"].startswith("Disken är full.")


def test_a_slow_save_is_never_reported_as_too_short():
    saving, go_on = threading.Event(), threading.Event()

    class FullDisk(FakeRecorder):
        def tick(self):
            raise DiskFullError

        def stop(self):
            saving.set()
            go_on.wait(5)
            return super().stop()

    api = make_api(recorder=FullDisk)
    told = threading.Event()
    api._on_stopped = lambda text: told.set()
    api.start_recording("fysiskt", "", None)
    [meeting] = api.overview()["moten"]
    assert saving.wait(5)
    state = api.recording_state()
    assert state["avslutar"] and state["sparat"] is None and api.is_busy()
    assert "fel" in api.start_recording("fysiskt", "", None)
    go_on.set()
    assert told.wait(5)
    state = api.recording_state()
    assert not state["avslutar"] and state["sparat"] == meeting["id"]


def test_a_failed_save_after_an_automatic_stop_is_shown():
    class Broken(FakeRecorder):
        def tick(self):
            raise DiskFullError

        def stop(self):
            raise OSError("disk")

    api = make_api(recorder=Broken)
    told = threading.Event()
    api._on_stopped = lambda text: told.set()
    api.start_recording("fysiskt", "", None)
    assert told.wait(5)
    assert api.recording_state()["fel"] == app.STOP_ERROR


def test_errors_only_promise_the_audio_when_it_is_there():
    def failing(*args, **kwargs):
        raise app.summarize.SummarizeError("Modellen saknas.")

    api = make_api(failing)
    folder = meetings.new_meeting("fysiskt")
    api.process(folder.name)
    assert wait_until_done(api)["fel"] == "Modellen saknas."
    (folder / "mic.wav").write_bytes(b"x")
    api.process(folder.name)
    assert wait_until_done(api)["fel"] == "Modellen saknas. Ljudet finns kvar."
