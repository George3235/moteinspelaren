from types import SimpleNamespace

import numpy as np
import pytest

from moteinspelaren import audio, meetings, recording


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class FakeSource:
    def __init__(self):
        self.pending = []
        self.alive = True
        self.name = "Fake device"

    def give(self, seconds, value=1000):
        self.pending.append(np.full(round(seconds * audio.RATE), value, np.int16))

    def read(self):
        out = np.concatenate(self.pending) if self.pending else np.array([], np.int16)
        self.pending = []
        return out


class FakeBackend:
    def __init__(self, mode):
        self.names = {"mic": "Headset"} | (
            {"system": "Headset [Loopback]"} if mode == "samtal" else {}
        )
        self.opened = []
        self.fail_next_open = False

    def default_ids(self, mode):
        return dict(self.names)

    def open(self, mode):
        if self.fail_next_open:
            self.fail_next_open = False
            raise OSError("device not ready")
        sources = {name: FakeSource() for name in self.names}
        self.opened.append(sources)
        return sources

    def close(self, sources):
        pass


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTEINSPELAREN_HOME", str(tmp_path))

    def make(mode="samtal"):
        clock, backend = FakeClock(), FakeBackend(mode)
        folder = meetings.new_meeting(mode)
        recorder = recording.Recorder(folder, mode, backend=backend, clock=clock)
        recorder.start()
        return recorder, clock, backend, folder

    return make


def wav_seconds(path):
    import wave

    with wave.open(str(path)) as wav:
        return wav.getnframes() / wav.getframerate()


def test_silent_system_track_stays_in_sync(setup):
    recorder, clock, backend, folder = setup()
    sources = backend.opened[0]
    for _ in range(50):  # 5 s: the mic delivers, loopback stays silent
        clock.now += 0.1
        sources["mic"].give(0.1)
        recorder.tick()
    meta = recorder.stop()
    assert meta["langd_s"] == 5.0
    assert wav_seconds(folder / "mic.wav") == wav_seconds(folder / "system.wav") == 5.0


def test_pause_is_left_out_and_noted(setup):
    recorder, clock, backend, folder = setup()
    sources = backend.opened[0]
    clock.now = 2.0
    sources["mic"].give(2.0)
    recorder.pause(sensitive=True)
    clock.now = 10.0
    sources["mic"].give(8.0, value=5)  # spoken during the pause: must not be saved
    recorder.resume()
    clock.now = 12.0
    sources["mic"].give(2.0)
    meta = recorder.stop()
    assert meta["langd_s"] == 4.0
    assert meta["pauser"] == [{"start_s": 2.0, "kanslig": True}]
    assert meta["status"] == "inspelad"


def test_device_switch_reopens_and_fills_gap(setup):
    recorder, clock, backend, folder = setup()
    clock.now = 3.0
    backend.opened[0]["mic"].give(3.0)
    recorder.tick()
    backend.names["mic"] = "Laptop mic"  # user plugs out the headset
    clock.now = 6.0
    recorder.tick()
    assert len(backend.opened) == 2
    assert recorder.device_switches == [6.0]
    clock.now = 7.0
    backend.opened[1]["mic"].give(0.5)  # new device starts late
    recorder.stop()
    assert wav_seconds(folder / "mic.wav") == 7.0


def test_physical_meeting_records_only_mic(setup):
    recorder, clock, backend, folder = setup("fysiskt")
    clock.now = 1.0
    backend.opened[0]["mic"].give(1.0)
    recorder.stop()
    assert (folder / "mic.wav").exists()
    assert not (folder / "system.wav").exists()


def test_k_during_a_pause_marks_it_sensitive(setup):
    recorder, clock, backend, folder = setup()
    clock.now = 1.0
    recorder.pause()
    recorder.pause(sensitive=True)
    assert recorder.stop()["pauser"] == [{"start_s": 1.0, "kanslig": True}]


def test_failed_reopen_keeps_recording_and_retries(setup):
    recorder, clock, backend, folder = setup()
    backend.names["mic"] = "Laptop mic"
    backend.fail_next_open = True
    clock.now = 1.0
    recorder.tick()  # switch fails: the new device isn't ready
    assert recorder.sources == {}
    clock.now = 2.0
    recorder.tick()  # retried a second later
    assert recorder.device_switches == [2.0]
    clock.now = 3.0
    recorder.stop()
    assert wav_seconds(folder / "mic.wav") == 3.0


def test_crash_keeps_audio_readable(setup):
    recorder, clock, backend, folder = setup()
    for _ in range(12):  # 12 s, then the app "crashes" without stop()
        clock.now += 1.0
        backend.opened[0]["mic"].give(1.0)
        recorder.tick()
    assert wav_seconds(folder / "mic.wav") >= 10.0
    recorder.stop()


def free_disk(monkeypatch, size):
    monkeypatch.setattr(recording.shutil, "disk_usage", lambda path: SimpleNamespace(free=size))


def test_a_full_disk_refuses_to_start(setup, monkeypatch):
    _, clock, _, folder = setup("fysiskt")
    backend = FakeBackend("fysiskt")
    free_disk(monkeypatch, recording.START_FREE - 1)
    with pytest.raises(recording.RecordingError, match="för lite plats"):
        recording.Recorder(folder, "fysiskt", backend, clock).start()
    assert backend.opened == []


def test_a_disk_that_fills_up_stops_the_recording_and_keeps_the_audio(setup, monkeypatch):
    recorder, clock, backend, folder = setup("fysiskt")
    clock.now = 2.0
    backend.opened[-1]["mic"].give(2.0)
    recorder.tick()
    clock.now = 4.0
    free_disk(monkeypatch, recording.STOP_FREE - 1)
    with pytest.raises(recording.DiskFullError, match="disken är full"):
        recorder.tick()
    assert recorder.stop()["status"] == "inspelad"
    assert wav_seconds(folder / "mic.wav") == 4.0


def test_a_recording_cut_off_by_a_crash_can_be_processed():
    folder = meetings.new_meeting("fysiskt")
    header_says_one_second = recording._wav_header(audio.RATE)
    (folder / "mic.wav").write_bytes(header_says_one_second + bytes(3 * audio.RATE * 2))
    recording.recover_interrupted()
    meta = meetings.read_meta(folder)
    assert (meta["status"], meta["langd_s"]) == ("inspelad", 3.0)
    assert wav_seconds(folder / "mic.wav") == 3.0


def test_a_recording_that_is_still_running_is_left_alone(setup):
    recorder, _, _, folder = setup("fysiskt")
    recording.recover_interrupted()
    assert meetings.read_meta(folder)["status"] == "spelar in"
    assert (folder / "mic.wav").exists()
    recorder.stop()


def test_a_start_that_fails_halfway_leaves_only_an_empty_meeting(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTEINSPELAREN_HOME", str(tmp_path))
    folder = meetings.new_meeting("samtal")
    (folder / "system.wav").mkdir()  # makes the second track impossible to open
    recorder = recording.Recorder(folder, "samtal", FakeBackend("samtal"), FakeClock())
    with pytest.raises(OSError):
        recorder.start()
    assert not (folder / "mic.wav").exists()
    (folder / "system.wav").rmdir()
    meetings.remove_if_empty(folder)
    assert not folder.exists()
