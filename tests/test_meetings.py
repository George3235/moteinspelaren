from datetime import datetime

import pytest

from moteinspelaren import meetings


@pytest.fixture(autouse=True)
def data_home(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTEINSPELAREN_HOME", str(tmp_path))


NOW = datetime(2026, 12, 19, 18, 30).astimezone()


def test_new_meeting_writes_meta():
    folder = meetings.new_meeting("samtal", NOW)
    meta = meetings.read_meta(folder)
    assert folder.name == "2026-12-19_1830"
    assert meta["lage"] == "samtal"
    assert meta["status"] == "spelar in"
    assert meta["pauser"] == []


def test_same_minute_gets_new_folder():
    first = meetings.new_meeting("samtal", NOW)
    second = meetings.new_meeting("fysiskt", NOW)
    assert second.name == "2026-12-19_1830-2"
    assert first != second


def test_unknown_mode_is_refused():
    with pytest.raises(ValueError):
        meetings.new_meeting("zoom", NOW)


def test_meta_round_trip_keeps_swedish_letters():
    folder = meetings.new_meeting("samtal", NOW)
    meta = meetings.read_meta(folder) | {"status": "inspelad", "anteckning": "åäö"}
    meetings.write_meta(folder, meta)
    assert meetings.read_meta(folder)["anteckning"] == "åäö"
    assert "åäö" in (folder / "meta.json").read_text("utf-8")


def test_remove_if_empty_never_deletes_audio():
    folder = meetings.new_meeting("samtal")
    (folder / "mic.wav").write_bytes(b"audio")
    with pytest.raises(OSError):
        meetings.remove_if_empty(folder)
    assert (folder / "mic.wav").exists()
    (folder / "mic.wav").unlink()
    meetings.remove_if_empty(folder)
    assert not folder.exists()


def test_latest_is_the_newest_meeting():
    from datetime import datetime

    for month in (1, 3):
        newest = meetings.new_meeting("samtal", datetime(2026, month, 1, 18, 0))
        (newest / "mic.wav").write_bytes(b"")
    assert meetings.latest() == newest


def test_latest_skips_folders_without_audio():
    from datetime import datetime

    with_audio = meetings.new_meeting("samtal", datetime(2026, 1, 1, 18, 0))
    (with_audio / "mic.wav").write_bytes(b"")
    meetings.new_meeting("samtal", datetime(2026, 3, 1, 18, 0))  # newer, but empty
    assert meetings.latest() == with_audio


def test_find_never_leaves_the_meetings_folder():
    folder = meetings.new_meeting("samtal")
    assert meetings.find(folder.name) == folder
    for bad in ("..", "../modeller", "C:\\Windows", "nope"):
        assert meetings.find(bad) is None
