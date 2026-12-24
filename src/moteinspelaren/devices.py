"""Ask Windows which audio devices are the current defaults.

PortAudio only reads the device list once per process, so it cannot tell when
the user switches headphones mid-recording. Windows' own audio API (MMDevice)
always knows. Only the two COM methods we call are declared here.
"""

import ctypes

import comtypes
from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

RENDER, CAPTURE = 0, 1  # EDataFlow: what plays sound, what records it
CONSOLE_ROLE = 0  # ERole eConsole: the device shown as default in Windows
NOT_FOUND = -2147023728  # HRESULT E_NOTFOUND: no such device, e.g. no microphone


class IMMDevice(IUnknown):
    _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
    _methods_ = [
        # Methods before GetId must be listed to keep the vtable order; they are never called.
        COMMETHOD([], HRESULT, "Activate"),
        COMMETHOD([], HRESULT, "OpenPropertyStore"),
        COMMETHOD([], HRESULT, "GetId", (["out"], ctypes.POINTER(ctypes.c_void_p), "id")),
    ]


class IMMDeviceEnumerator(IUnknown):
    _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _methods_ = [
        COMMETHOD([], HRESULT, "EnumAudioEndpoints"),
        COMMETHOD(
            [],
            HRESULT,
            "GetDefaultAudioEndpoint",
            (["in"], ctypes.c_uint, "flow"),
            (["in"], ctypes.c_uint, "role"),
            (["out"], ctypes.POINTER(ctypes.POINTER(IMMDevice)), "device"),
        ),
    ]


MMDEVICE_ENUMERATOR = GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")


def default_device_id(flow: int) -> str | None:
    """Windows' id for the default playback (RENDER) or recording (CAPTURE) device."""
    enumerator = comtypes.CoCreateInstance(
        MMDEVICE_ENUMERATOR, IMMDeviceEnumerator, comtypes.CLSCTX_ALL
    )
    try:
        device = enumerator.GetDefaultAudioEndpoint(flow, CONSOLE_ROLE)
    except comtypes.COMError as error:
        if error.hresult == NOT_FOUND:
            return None
        raise
    pointer = device.GetId()
    try:
        return ctypes.wstring_at(pointer)
    finally:
        ctypes.windll.ole32.CoTaskMemFree(ctypes.c_void_p(pointer))


def default_device_ids(mode: str) -> dict[str, str | None]:
    """Default device per track: the microphone, and in call mode the playback device.

    Raises OSError when Windows cannot answer, e.g. while its audio service restarts.
    """
    try:
        ids = {"mic": default_device_id(CAPTURE)}
        if mode == "samtal":
            ids["system"] = default_device_id(RENDER)
        return ids
    except comtypes.COMError as error:  # not an OSError, so callers would miss it
        raise OSError("Windows audio did not answer") from error
