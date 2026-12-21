from datetime import datetime

import pytest

from moteinspelaren import association, gdpr, meetings, paths, retention, summarize


def test_texts_use_the_association_or_placeholders():
    texts = gdpr.texts()
    assert "[föreningens namn]" in texts["beslut"] and "[kontaktperson]" in texts["information"]
    association.save({"organisation": "Unga Örnar", "kontakt": "anna@exempel.se"})
    texts = gdpr.texts()
    assert "Unga Örnar" in texts["beslut"] and "anna@exempel.se" in texts["information"]
    assert "15 dagar" in texts["samtycke"] and "Känslig punkt" in texts["samtycke"]


def test_checklist_is_kept_when_the_association_is_saved():
    assert gdpr.checklist() == {"gdpr_beslut": False, "gdpr_informerade": False}
    gdpr.tick("gdpr_beslut", True)
    association.save({"organisation": "UF", "styrelse": [], "ordlista": ""})
    assert gdpr.checklist()["gdpr_beslut"] is True
    assert summarize.organisation() == "UF"
    with pytest.raises(ValueError):
        gdpr.tick("annat", True)


def test_delete_meeting_removes_everything_and_logs_it():
    folder = meetings.new_meeting("samtal")
    (folder / "sammanfattning.md").write_text("Hemligt", "utf-8")
    retention.delete_meeting(folder, datetime(2027, 1, 5, 9, 30))
    assert not folder.exists()
    log = (paths.data_dir() / "loggar" / "radering.log").read_text("utf-8")
    assert log == f"2027-01-05 09:30 {folder.name}: hela mötet\n"


def test_delete_meeting_refuses_other_folders(tmp_path):
    with pytest.raises(ValueError):
        retention.delete_meeting(tmp_path)
    assert tmp_path.exists()


def test_ticks_from_two_threads_are_both_kept():
    import threading

    threads = [threading.Thread(target=gdpr.tick, args=(key, True)) for key in gdpr.CHECKLIST]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert gdpr.checklist() == {"gdpr_beslut": True, "gdpr_informerade": True}


def test_a_locked_file_stops_delete_meeting_before_anything_goes(monkeypatch):
    folder = meetings.new_meeting("samtal")

    def locked(self, target):
        raise PermissionError("open in another program")

    monkeypatch.setattr(type(folder), "rename", locked)
    with pytest.raises(OSError):
        retention.delete_meeting(folder)
    assert (folder / "meta.json").exists()  # still listed, so the user can try again


def test_leftovers_of_a_deleted_meeting_go_at_the_next_check():
    leftover = meetings.meetings_dir() / (retention.DOOMED + "2026-12-01_1800")
    leftover.mkdir(parents=True)
    (leftover / "transkript.json").write_text("{}", "utf-8")
    retention.purge_expired()
    assert not leftover.exists()
