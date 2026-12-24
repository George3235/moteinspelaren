import comtypes
import pytest

from moteinspelaren import devices


def test_reads_default_devices_from_windows():
    ids = devices.default_device_ids("samtal")
    assert set(ids) == {"mic", "system"}
    if ids["system"] is None:
        pytest.skip("this computer has no playback device")
    assert ids["system"].startswith("{0.0.0.")  # playback devices start like this


def test_physical_meeting_asks_only_for_mic():
    assert set(devices.default_device_ids("fysiskt")) == {"mic"}


def test_a_windows_audio_error_becomes_an_oserror(monkeypatch):
    def fail(flow):
        raise comtypes.COMError(-1, "audio service", None)

    monkeypatch.setattr(devices, "default_device_id", fail)
    with pytest.raises(OSError):
        devices.default_device_ids("samtal")
