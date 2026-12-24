"""Record the microphone and, in call mode, the computer's sound as two synced WAV tracks.

The computer's sound comes from WASAPI loopback. Both tracks follow one
recording clock (see audio.fit_to_clock), so they stay in sync even when one
device delivers nothing or the user switches headphones mid-meeting.
"""

import contextlib
import os
import queue
import shutil
import struct
import time
from pathlib import Path

import numpy as np
import pyaudiowpatch as pyaudio

from moteinspelaren import audio, devices, meetings, paths
from moteinspelaren.tiers import GIB

TICK_S = 0.1
TOLERANCE = audio.RATE // 20  # 50 ms per track, so two tracks stay within 0.1 s
DEVICE_CHECK_S = 1.0  # a headphone switch may lose at most about this much sound
HEADER_EVERY = 10 * audio.RATE
HEADER_BYTES = 44
TRACK_FILES = {"mic": "mic.wav", "system": "system.wav"}
START_FREE = GIB  # a two-hour call takes about 0.5 GB
STOP_FREE = GIB // 5  # enough left to finish the files and write the documents
DEVICE_ERROR = (
    "Ljudenheten gick inte att använda. Kontrollera att mikrofon och högtalare är anslutna, "
    "och att appar får använda mikrofonen i Windows inställningar för sekretess."
)


class RecordingError(Exception):
    """A problem the user can fix, with a message in Swedish."""


class DiskFullError(RecordingError):
    """The recording must stop now, while there is room to save it properly."""

    def __init__(self):
        super().__init__("Inspelningen stoppades för att disken är full. Det inspelade är sparat.")


class Track:
    """A 16 kHz mono WAV file that counts how many samples it holds.

    The WAV header holds the length, so it is rewritten every 10 s: if the app
    or the computer crashes, at most the last 10 s are missing from the file.
    """

    def __init__(self, path: Path):
        self.file = open(path, "wb")
        self.written = 0
        self._header_written_at = 0
        self._write_header()

    def append(self, samples: np.ndarray) -> None:
        self.file.write(samples.tobytes())
        self.written += len(samples)
        if self.written - self._header_written_at >= HEADER_EVERY:
            self._write_header()

    def close(self) -> None:
        self._write_header()
        self.file.close()

    def _write_header(self) -> None:
        self.file.seek(0)
        self.file.write(_wav_header(self.written))
        self.file.seek(0, os.SEEK_END)
        self.file.flush()
        os.fsync(self.file.fileno())
        self._header_written_at = self.written


def _wav_header(samples: int) -> bytes:
    size, rate = samples * 2, audio.RATE
    return struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        *(b"RIFF", 36 + size, b"WAVE", b"fmt ", 16, 1, 1, rate, rate * 2, 2, 16),
        *(b"data", size),
    )


class Source:
    """One input stream; the audio callback runs on its own thread and only queues data."""

    def __init__(self, pa: pyaudio.PyAudio, device: dict):
        self.name = device["name"]
        self.rate = int(device["defaultSampleRate"])
        self.channels = int(device["maxInputChannels"])
        self.chunks: queue.SimpleQueue[bytes] = queue.SimpleQueue()
        self.stream = pa.open(
            format=pyaudio.paInt16,
            channels=self.channels,
            rate=self.rate,
            input=True,
            input_device_index=device["index"],
            frames_per_buffer=self.rate // 100,  # 10 ms, gives whole 16 kHz samples
            stream_callback=self._on_audio,
        )

    def _on_audio(self, data, frame_count, time_info, status):
        self.chunks.put(data)
        return (None, pyaudio.paContinue)

    @property
    def alive(self) -> bool:
        try:
            return self.stream.is_active()
        except OSError:  # the device is gone
            return False

    def read(self) -> np.ndarray:
        """Everything queued since the last read, as 16 kHz mono."""
        data = []
        while not self.chunks.empty():
            data.append(self.chunks.get())
        return audio.to_mono_16k(b"".join(data), self.rate, self.channels)

    def close(self) -> None:
        # A device that was just unplugged can fail to close; it is gone either way.
        with contextlib.suppress(OSError):
            self.stream.stop_stream()
            self.stream.close()


def _default_devices(pa: pyaudio.PyAudio, mode: str) -> dict[str, dict]:
    wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
    if wasapi["defaultInputDevice"] < 0:
        raise RecordingError("Ingen mikrofon hittades. Anslut en mikrofon och försök igen.")
    found = {"mic": pa.get_device_info_by_index(wasapi["defaultInputDevice"])}
    if mode == "samtal":
        try:
            found["system"] = pa.get_default_wasapi_loopback()
        except LookupError:
            raise RecordingError(
                "Inga högtalare eller hörlurar hittades. Anslut dem och försök igen."
            ) from None
    return found


class PyAudioBackend:
    """Opens the current default devices. Tests swap it for a fake."""

    def __init__(self):
        self.pa: pyaudio.PyAudio | None = None
        self.silence: pyaudio.Stream | None = None

    def default_ids(self, mode: str) -> dict[str, str | None]:
        return devices.default_device_ids(mode)

    def open(self, mode: str) -> dict[str, Source]:
        self.pa = pyaudio.PyAudio()
        sources: dict[str, Source] = {}
        try:
            found = _default_devices(self.pa, mode)
            if "system" in found:
                self.silence = self._play_silence()
            for name, device in found.items():
                sources[name] = Source(self.pa, device)
            return sources
        except BaseException:
            self.close(sources)  # don't leave half-opened streams running
            raise

    def _play_silence(self) -> pyaudio.Stream:
        # Loopback delivers nothing while nothing plays; playing silence keeps it flowing.
        wasapi = self.pa.get_host_api_info_by_type(pyaudio.paWASAPI)
        out = self.pa.get_device_info_by_index(wasapi["defaultOutputDevice"])
        channels = int(out["maxOutputChannels"])
        frames = int(out["defaultSampleRate"]) // 100
        zeros = bytes(frames * channels * 2)
        return self.pa.open(
            format=pyaudio.paInt16,
            channels=channels,
            rate=int(out["defaultSampleRate"]),
            output=True,
            output_device_index=out["index"],
            frames_per_buffer=frames,
            stream_callback=lambda *_: (zeros, pyaudio.paContinue),
        )

    def close(self, sources: dict[str, Source]) -> None:
        for source in sources.values():
            source.close()
        if self.silence:
            with contextlib.suppress(OSError):
                self.silence.stop_stream()
                self.silence.close()
            self.silence = None
        if self.pa:
            self.pa.terminate()
            self.pa = None


class Recorder:
    """Start, pause and stop one meeting recording. Call tick() about every TICK_S."""

    def __init__(self, folder: Path, mode: str, backend=None, clock=time.monotonic):
        self.folder = folder
        self.mode = mode
        self.backend = backend or PyAudioBackend()
        self.clock = clock
        self.sources: dict[str, Source] = {}
        self.tracks: dict[str, Track] = {}
        self.paused = False
        self._recorded_s = 0.0  # recorded time before the latest start/resume
        self._running_since = 0.0
        self._last_device_check = 0.0
        self._last_disk_check = 0.0
        self._device_ids: dict[str, str | None] = {}
        # Recorded seconds at every device switch, shown to the user (names left out:
        # a device can be called "Annas AirPods").
        self.device_switches: list[float] = []

    @property
    def elapsed_s(self) -> float:
        running = 0.0 if self.paused else self.clock() - self._running_since
        return self._recorded_s + running

    def start(self) -> None:
        if self._free_bytes() < START_FREE:
            raise RecordingError(
                "Det finns för lite plats på disken. Frigör minst 1 GB och försök igen."
            )
        self._open_sources()
        try:
            for name in self.sources:
                self.tracks[name] = Track(self.folder / TRACK_FILES[name])
        except BaseException:
            self.backend.close(self.sources)
            for name, track in self.tracks.items():  # nothing is recorded in them yet
                track.file.close()
                (self.folder / TRACK_FILES[name]).unlink()
            raise
        self._running_since = self._last_device_check = self.clock()

    def tick(self) -> dict[str, float]:
        """Move queued audio into the tracks. Returns a 0–1 level per track.

        Raises DiskFullError when the disk is almost full; the caller must then stop.
        """
        if self.clock() - self._last_disk_check >= DEVICE_CHECK_S:
            self._last_disk_check = self.clock()
            if self._free_bytes() < STOP_FREE:
                raise DiskFullError
        if not self.paused and self.clock() - self._last_device_check >= DEVICE_CHECK_S:
            self._reopen_if_devices_changed()
        target = round(self.elapsed_s * audio.RATE)
        levels = {}
        for name, source in self.sources.items():
            samples = source.read()
            if self.paused:
                continue  # audio during a pause is thrown away
            track = self.tracks[name]
            try:
                track.append(audio.fit_to_clock(track.written, samples, target, TOLERANCE))
            except OSError as error:
                if paths.is_disk_full(error):
                    raise DiskFullError from None
                raise
            levels[name] = audio.level(samples)
        return levels

    def pause(self, sensitive: bool = False) -> None:
        """Stop recording for a while. K during a pause marks that pause as sensitive."""
        meta = meetings.read_meta(self.folder)
        if self.paused:
            if sensitive:
                meta["pauser"][-1]["kanslig"] = True
                meetings.write_meta(self.folder, meta)
            return
        self.tick()
        self._recorded_s = self.elapsed_s
        self.paused = True
        meta["pauser"].append({"start_s": round(self._recorded_s, 1), "kanslig": sensitive})
        meetings.write_meta(self.folder, meta)

    def resume(self) -> None:
        if not self.paused:
            return
        for source in self.sources.values():
            source.read()  # drop what arrived during the pause
        self.paused = False
        self._running_since = self.clock()

    def stop(self) -> dict:
        """Always finishes the files, even after a device error, so no audio is lost."""
        with contextlib.suppress(OSError, RecordingError):
            self.tick()
        target = round(self.elapsed_s * audio.RATE)
        for track in self.tracks.values():
            # On a full disk the header from the last 10 s still describes a whole file.
            with contextlib.suppress(OSError):
                track.append(np.zeros(max(0, target - track.written), np.int16))
                track.close()
        self.backend.close(self.sources)
        meta = meetings.read_meta(self.folder)
        meta["langd_s"] = round(target / audio.RATE, 1)
        meta["status"] = "inspelad"
        meetings.write_meta(self.folder, meta)
        return meta

    def _free_bytes(self) -> int:
        return shutil.disk_usage(self.folder).free

    def _open_sources(self) -> None:
        self._device_ids = self.backend.default_ids(self.mode)
        # PortAudio reads the device list when it starts, so open() uses a fresh instance.
        self.sources = self.backend.open(self.mode)

    def _reopen_if_devices_changed(self) -> None:
        self._last_device_check = self.clock()
        changed = self.backend.default_ids(self.mode) != self._device_ids
        if not changed and all(source.alive for source in self.sources.values()):
            return
        self.tick()  # keep what already arrived
        self.backend.close(self.sources)
        self.sources = {}
        try:
            self._open_sources()  # the gap is filled with silence by the next tick
        except (OSError, RecordingError):
            # E.g. the new device isn't ready yet. Keep the clock running and retry at
            # the next check; the tracks get silence for the missing time.
            self._device_ids = {}
            return
        self.device_switches.append(self.elapsed_s)


def recover_interrupted() -> None:
    """Finish recordings that a crash or power cut left as "spelar in".

    Without this they could never be processed. Called when the app starts.
    """
    if not meetings.meetings_dir().exists():
        return
    for folder in meetings.meetings_dir().iterdir():
        with contextlib.suppress(OSError, ValueError):
            meta = meetings.read_meta(folder)
            if meta.get("status") != "spelar in":
                continue
            wavs = [folder / n for n in TRACK_FILES.values() if (folder / n).exists()]
            samples = [_repair(wav) for wav in wavs]
            meta["langd_s"] = round(max(samples, default=0) / audio.RATE, 1)
            meetings.write_meta(folder, meta | {"status": "inspelad"})


def _repair(wav: Path) -> int:
    """Make the header match the file. Returns the number of samples."""
    # Windows refuses to rename a file another process is writing, so a recording
    # that is running (the CLI) raises OSError here and is left alone.
    wav.rename(wav.with_suffix(".tmp")).rename(wav)
    samples = max(0, wav.stat().st_size - HEADER_BYTES) // 2
    with open(wav, "r+b") as file:
        file.write(_wav_header(samples))
    return samples
