"""The window: pywebview shows web/index.html and calls the Api below from JavaScript.

There is no web server. The page is a local file, and JavaScript reaches Python
only through the methods of Api (pywebview's JS bridge). Every method returns
plain data, and a problem the user can fix comes back as {"fel": "..."}.
Long work (recording, processing) runs on a background thread; the page asks
for its state a few times a second.
"""

import ctypes
import logging
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from moteinspelaren import (
    __version__,
    association,
    diarize,
    editing,
    export,
    gdpr,
    hardware,
    instance,
    llm,
    meetings,
    models,
    paths,
    pipeline,
    retention,
    summarize,
    templates,
    transcribe,
    updates,
)
from moteinspelaren.recording import (
    DEVICE_ERROR,
    TICK_S,
    TRACK_FILES,
    DiskFullError,
    Recorder,
    RecordingError,
    recover_interrupted,
)
from moteinspelaren.tiers import GIB, Tier, suggest_tier

log = logging.getLogger(__name__)

WEB = Path(__file__).parent / "web"
PAGE = WEB / "index.html"
TITLE = "Mötesinspelaren"
STOP_ERROR = (
    "Inspelningen gick inte att avsluta. Ljudet finns kvar. "
    "Kontrollera att disken har plats och starta om appen."
)
USER_ERRORS = (
    transcribe.TranscribeError,
    diarize.DiarizeError,
    summarize.SummarizeError,
    llm.LlmError,
    templates.TemplateError,
    RecordingError,
    export.ExportError,
)
STEP_TEXT = {
    transcribe.STEP: "Skriver ut vad som sades",
    diarize.STEP: "Delar upp per talare",
    summarize.STEP: "Skriver dokumenten",
}
AGENDA = "dagordning.txt"
MUTED_LEVEL = 0.0002  # a muted or blocked microphone; a quiet room is several times louder
MUTED_AFTER_S = 15
PDF_TIMEOUT_S = 60  # a long transcript takes a few seconds


class Api:
    """Everything the page may ask for. Method names are the page's vocabulary."""

    def __init__(self, recorder_factory=Recorder, process=pipeline.process):
        self._lock = threading.Lock()
        self._recorder_factory = recorder_factory
        self._process = process
        self._recorder: Recorder | None = None
        self._levels: dict[str, float] = {}
        self._mic_heard_at = 0.0
        self._stopping = False  # between Stoppa and the start of the processing
        # How the last recording ended: why the app itself stopped it, the meeting it
        # became (None if too short), and what went wrong when saving it.
        self._stopped: str | None = None
        self._saved: str | None = None
        self._stop_error: str | None = None
        self._work = {"mote": None, "text": "", "procent": None, "fel": None, "klar": True}
        self._info: hardware.Hardware | None = None
        self._downloader = models.Downloader()
        self._new_version: str | None = None
        self._window = None  # set by run(); private, so the page cannot reach it
        self._on_processed = lambda meeting_id, ok: None  # set by the tray icon
        self._on_stopped = lambda text: None  # set by the tray icon

    # --- Lists ---------------------------------------------------------------

    def overview(self) -> dict:
        retention.purge_expired()
        folders = _meeting_folders()
        items = [item for item in map(_item_or_none, folders) if item]
        return {
            "moten": items,
            "olasbara": len(folders) - len(items),
            "mallar": templates.listed(),
            "niva": self._hardware()[0].label,
        }

    def meeting(self, meeting_id: str) -> dict:
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        item = _summary_item(folder)
        notes = _read(folder / templates.NOTES)
        item |= {
            "sammanfattning": _read(folder / templates.SUMMARY),
            "finns": {kind: (folder / name).exists() for kind, name in export.KINDS.items()},
            "mall": meetings.read_meta(folder).get("mall") or templates.STANDARD,
            "har_transkript": (folder / transcribe.TRANSCRIPT).exists(),
            "narvaro": meetings.read_meta(folder).get("narvaro", []),
            "dagordning": _read(folder / AGENDA),
            "forslag": diarize.board_names(paths.data_dir()),
            "anteckningar": notes.split(editing.TRANSCRIPT_HEADING)[0],
            "redigerad": meetings.read_meta(folder).get("redigerad", []),
            "transkript": [],
            "talare": [],
        }
        try:
            data = transcribe.read_transcript(folder)
        except transcribe.TranscribeError:
            return item
        names = diarize.speakers(data)
        item["transkript"] = [
            {
                "tid": summarize.clock(line["start_s"]),
                "talare": line.get("talare", ""),
                "namn": names.get(line.get("talare", ""), ""),
                "text": line["text"],
            }
            for line in data["segment"]
        ]
        item["talare"] = [
            {
                "etikett": label,
                "namn": name,
                "repliker": sum(x.get("talare") == label for x in data["segment"]),
            }
            for label, name in names.items()
        ]
        return item

    def rename(self, meeting_id: str, old: str, new: str) -> dict:
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        try:
            diarize.rename(folder, old, new.strip())
        except (diarize.DiarizeError, transcribe.TranscribeError) as error:
            return {"fel": str(error)}
        return self.meeting(meeting_id)

    # --- Corrections -----------------------------------------------------------

    def editable(self, meeting_id: str, kind: str) -> dict:
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        return _user_errors(lambda: {"text": editing.editable(folder, kind)})

    def save_document(self, meeting_id: str, kind: str, text: str) -> dict:
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        result = _user_errors(lambda: editing.save_document(folder, kind, text) or {})
        return result if "fel" in result else self.meeting(meeting_id)

    def delete_lines(self, meeting_id: str, lines: list[dict]) -> dict:
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        result = _user_errors(lambda: {"antal": editing.delete_lines(folder, lines)})
        return result if "fel" in result else self.meeting(meeting_id) | result

    # --- Export --------------------------------------------------------------

    def document(self, meeting_id: str, kind: str) -> dict:
        """A document as Markdown: for Kopiera till Notion and the PDF print view."""
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        try:
            return {"text": export.markdown(export.document(folder, kind))}
        except export.ExportError as error:
            return {"fel": str(error)}

    def export(self, meeting_id: str, kind: str, fmt: str) -> dict:
        """Ask where to save, then write the file. For PDF the page has the print view ready."""
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        if fmt not in export.FORMATS:
            return {"fel": f"Okänt format: {fmt}"}
        try:
            text = export.document(folder, kind)
        except export.ExportError as error:
            return {"fel": str(error)}
        path = self._ask_path(export.file_name(folder, kind, fmt), fmt)
        if path is None:
            return {"avbrutet": True}
        try:
            if fmt == "md":
                export.write_markdown(text, path)
            elif fmt == "docx":
                export.write_docx(text, path)
            else:
                self._print_pdf(path)
        except OSError:
            return {"fel": "Filen gick inte att spara. Är den öppen i ett annat program?"}
        log.info("exported a document as %s", fmt)  # no path: it can hold names
        return {"fil": path.name}

    # --- The association: name, board, word list ---------------------------------

    def association(self) -> dict:
        return association.read()

    def save_association(self, data: dict) -> dict:
        try:
            association.save(data)
        except association.AssociationError as error:
            return {"fel": str(error)}
        except OSError:
            return {"fel": "Listorna gick inte att spara."}
        return association.read()

    def set_attendance(self, meeting_id: str, names: list[str]) -> dict:
        """Who was there. Used when the documents are written (again)."""
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        meetings.write_meta(folder, _with_attendance(meetings.read_meta(folder), names))
        return {}

    # --- First start and Inställningar -----------------------------------------

    def setup(self) -> dict:
        """The computer, the tiers and what is left to download."""
        active, _ = self._hardware()
        info = self._info
        gpu = max(info.gpus, key=lambda g: g.vram_bytes, default=None)
        suggested = suggest_tier(info.ram_bytes, info.max_vram_bytes)
        return {
            "guide_klar": association.read_settings().get("guide_klar") is True,
            "version": __version__,
            "mapp": str(paths.data_dir()),
            "dator": {
                "ram_gb": round(info.ram_bytes / GIB),
                "grafikkort": gpu.name if gpu else "",
                "grafikminne_gb": round(gpu.vram_bytes / GIB) if gpu else 0,
            },
            "nivaer": [
                {
                    "id": tier.value,
                    "namn": tier.label,
                    "vald": tier == active,
                    "foreslagen": tier == suggested,
                    "kvar_gb": round(sum(f.size for f in models.missing(tier)) / GIB, 1),
                    "finns": not models.missing(tier),
                }
                for tier in Tier
            ],
            "oanvant_gb": _disk_gb(models.unused_files(active)),
            "nedladdning": self._downloader.state(),
        }

    def choose_tier(self, tier: str) -> dict:
        if tier not in {t.value for t in Tier}:
            return {"fel": "Okänd nivå."}
        if self._downloader.state()["pagar"]:
            return {"fel": "Avbryt nedladdningen innan du byter nivå."}
        models.choose_tier(Tier(tier))
        return self.setup()

    def download_models(self) -> dict:
        """Ladda ner: the only place in the window that fetches models."""
        return self._downloader.start(self._hardware()[0])

    def download_state(self) -> dict:
        return self._downloader.state()

    def cancel_download(self) -> dict:
        return self._downloader.cancel()

    def delete_unused_models(self) -> dict:
        """The models of tiers that are not chosen. They can be downloaded again."""
        if self.is_busy():
            return {"fel": "Vänta tills inspelningen, bearbetningen eller nedladdningen är klar."}
        try:
            models.delete_unused(self._hardware()[0])
        except OSError:
            return {"fel": "Allt gick inte att radera. Starta om appen och försök igen."}
        return self.setup()

    def check_update(self) -> dict:
        """Sök efter uppdatering: the only call to GitHub besides downloading models."""
        try:
            self._new_version = updates.newer_version(__version__)
        except updates.UpdateError as error:
            return {"fel": str(error)}
        return {"ny": self._new_version}

    def open_update_page(self) -> dict:
        if self._new_version:
            webbrowser.open(updates.page_url(self._new_version))
        return {}

    def finish_guide(self) -> dict:
        association.update_settings({"guide_klar": True})
        return {}

    # --- GDPR ------------------------------------------------------------------

    def gdpr(self) -> dict:
        return {"texter": gdpr.texts(), "checklista": gdpr.checklist()}

    def tick_gdpr(self, key: str, done: bool) -> dict:
        try:
            return gdpr.tick(key, done)
        except ValueError:
            return {"fel": "Okänd punkt i checklistan."}

    def delete_meeting(self, meeting_id: str) -> dict:
        """Radera möte: everything about the meeting, at once."""
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        with self._lock:
            recording = self._recorder is not None and self._recorder.folder.name == folder.name
            if recording or (not self._work["klar"] and self._work["mote"] == folder.name):
                return {"fel": "Mötet spelas in eller bearbetas just nu. Vänta tills det är klart."}
            try:
                retention.delete_meeting(folder)
            except OSError:
                return {
                    "fel": "Allt gick inte att radera. Stäng program som har en fil från "
                    "mötet öppen och försök igen."
                }
        return {}

    # --- Templates -------------------------------------------------------------

    def template(self, template_id: str) -> dict:
        return _user_errors(lambda: templates.source(template_id) | {"falt": templates.FIELDS})

    def save_template(self, template_id: str | None, data: dict) -> dict:
        return _user_errors(lambda: {"id": templates.save(template_id, data)})

    def copy_template(self, template_id: str) -> dict:
        return _user_errors(lambda: {"id": templates.copy(template_id)})

    def delete_template(self, template_id: str) -> dict:
        return _user_errors(lambda: templates.delete(template_id) or {})

    def export_template(self, template_id: str) -> dict:
        name = templates.source(template_id)["namn"]
        path = self._ask_path(f"Mall {name}.toml", "toml")
        if path is None:
            return {"avbrutet": True}
        try:
            templates.export_to(template_id, path)
        except OSError:
            return {"fel": "Filen gick inte att spara."}
        return {"fil": path.name}

    def import_template(self) -> dict:
        path = self._ask_open("toml")
        if path is None:
            return {"avbrutet": True}
        return _user_errors(lambda: {"id": templates.import_from(path)})

    def rewrite(self, meeting_id: str, template_id: str) -> dict:
        """Write the documents again with another template, from the same transcript."""
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        if not (folder / transcribe.TRANSCRIPT).exists():
            return {"fel": "Transkriptet är raderat, så dokumenten kan inte skrivas om."}
        try:
            templates.load(template_id)
        except templates.TemplateError as error:
            return {"fel": str(error)}
        meetings.write_meta(folder, meetings.read_meta(folder) | {"mall": template_id})
        return self.process(meeting_id)

    # --- Recording -----------------------------------------------------------

    def start_recording(
        self,
        mode: str,
        template: str | None,
        count: int | None,
        present: list[str] | None = None,
        agenda: str = "",
    ) -> dict:
        with self._lock:
            if self._recorder is not None or self._stopping:
                return {"fel": "En inspelning pågår redan."}
            if not self._work["klar"]:
                return {"fel": "Vänta tills förra mötet är bearbetat."}
            try:
                templates.load(template or None)  # a broken template should stop us now
            except templates.TemplateError as error:
                return {"fel": str(error)}
            try:
                folder = meetings.new_meeting(mode)
                meta = meetings.read_meta(folder)
                meta |= {"mall": template or None, "antal": count or None}
                meetings.write_meta(folder, _with_attendance(meta, present or []))
            except OSError as error:
                full = paths.is_disk_full(error)
                return {"fel": paths.DISK_FULL if full else "Mötet gick inte att skapa på disken."}
            recorder = self._recorder_factory(folder, mode)
            try:
                recorder.start()
            except (RecordingError, OSError) as error:
                meetings.remove_if_empty(folder)
                message = str(error) if isinstance(error, RecordingError) else DEVICE_ERROR
                return {"fel": message}
            # Only now: a failed start removes the folder, which must then be empty.
            if agenda.strip():
                (folder / AGENDA).write_text(agenda.strip() + "\n", "utf-8")
            self._recorder = recorder
            self._stopped = self._saved = self._stop_error = None
            self._mic_heard_at = time.monotonic()
        threading.Thread(target=self._keep_recording, args=(recorder,), daemon=True).start()
        return self.recording_state()

    def recording_state(self) -> dict:
        with self._lock:
            recorder = self._recorder
            if recorder is None:
                return self._idle_state()
            return {
                "aktiv": True,
                "mote": recorder.folder.name,
                "lage": recorder.mode,
                "sekunder": recorder.elapsed_s,
                "pausad": recorder.paused,
                "nivaer": dict(self._levels),
                "mikrofon_tyst": time.monotonic() - self._mic_heard_at > MUTED_AFTER_S,
                "enhetsbyten": len(recorder.device_switches),
                "bearbetning": dict(self._work),
            }

    def _idle_state(self) -> dict:
        """Not recording: how the last recording ended. Call with the lock held."""
        state = {"aktiv": False, "avslutar": self._stopping, "bearbetning": dict(self._work)}
        state |= {"stoppad": self._stopped, "sparat": self._saved}
        return state | ({"fel": self._stop_error} if self._stop_error else {})

    def pause(self) -> dict:
        return self._with_recorder(lambda r: r.resume() if r.paused else r.pause())

    def sensitive(self) -> dict:
        # A sensitive point pauses the recording; the notes get a § without content.
        return self._with_recorder(lambda r: None if r.paused else r.pause(sensitive=True))

    def stop(self) -> dict:
        with self._lock:
            recorder, self._recorder = self._recorder, None
            if recorder is None:
                return self._idle_state()
            self._stopping = True  # until the files are closed and the processing has begun
        try:
            if recorder.stop()["langd_s"] >= 1:
                self._saved = recorder.folder.name
                self.process(recorder.folder.name)
        except OSError:  # recover_interrupted() finishes it at the next start
            self._stop_error = STOP_ERROR
        finally:
            self._stopping = False
        return self.recording_state()

    # --- Processing ----------------------------------------------------------

    def process(self, meeting_id: str) -> dict:
        """Run every step that is not done yet: text, speakers, documents."""
        folder = meetings.find(meeting_id)
        if folder is None:
            return {"fel": "Mötet finns inte längre."}
        with self._lock:
            if not self._work["klar"]:
                return {"fel": "Ett annat möte bearbetas just nu."}
            self._work = {"mote": folder.name, "text": "Startar", "procent": None}
            self._work |= {"fel": None, "klar": False}
            hardware.gpu_failed.clear()
        threading.Thread(target=self._run_process, args=(folder,), daemon=True).start()
        return {"bearbetning": dict(self._work)}

    def processing_state(self) -> dict:
        with self._lock:
            return self._work | {"utan_grafikkort": hardware.gpu_failed.is_set()}

    def is_busy(self) -> bool:
        """Recording, processing or downloading: closing the window should then only hide it."""
        with self._lock:
            working = self._recorder is not None or self._stopping or not self._work["klar"]
        return working or self._downloader.state()["pagar"]

    # --- Internals -----------------------------------------------------------

    def _with_recorder(self, action) -> dict:
        with self._lock:
            if self._recorder is not None:
                action(self._recorder)
        return self.recording_state()

    def _keep_recording(self, recorder: Recorder) -> None:
        while True:
            with self._lock:
                if self._recorder is not recorder:
                    return
                try:
                    self._levels = recorder.tick()
                    if recorder.paused or self._levels.get("mic", 0) > MUTED_LEVEL:
                        self._mic_heard_at = time.monotonic()
                except DiskFullError as error:
                    self._stopped = str(error)
                    break
                except Exception as error:
                    # Never let this thread die: nothing more would be saved.
                    log.warning("recording tick failed: %s", type(error).__name__)
            time.sleep(TICK_S)
        self.stop()
        self._on_stopped(self._stopped)

    def _hardware(self) -> tuple[Tier, bool]:
        if self._info is None:
            self._info = hardware.detect()
        return models.active_tier(self._info), bool(self._info.gpus)

    def _run_process(self, folder: Path) -> None:
        tier, gpu = self._hardware()
        meta = meetings.read_meta(folder)

        def step(text: str) -> None:
            self._set_work(text=text, procent=None)

        def track(track_name: str, percent: int) -> None:
            self._set_work(procent=percent)

        def piece(done: int, total: int) -> None:
            self._set_work(text=f"Skriver dokumenten, del {min(done + 1, total)} av {total}")
            self._set_work(procent=round(100 * done / max(total, 1)))

        try:
            template = templates.load(meta.get("mall"))
            self._process(
                folder,
                tier,
                gpu,
                template,
                meta.get("narvaro") or None,  # none ticked: names said in the meeting (Q78)
                meta.get("antal"),
                report=lambda text: step(text.rstrip(" …")),
                track_progress=track,
                piece_progress=piece,
            )
        except USER_ERRORS as error:
            self._set_work(fel=str(error) + _audio_kept(folder), klar=True)
            self._on_processed(folder.name, False)
            return
        except Exception as error:
            # Only the type: an error message can quote transcript text.
            log.error("processing failed: %s", type(error).__name__)
            text = paths.DISK_FULL if paths.is_disk_full(error) else "Något gick fel. Försök igen."
            self._set_work(fel=text + _audio_kept(folder), klar=True)
            self._on_processed(folder.name, False)
            return
        self._set_work(text="Klart", procent=100, klar=True)
        self._on_processed(folder.name, True)

    def _ask_path(self, name: str, fmt: str) -> Path | None:
        import webview

        start = Path.home() / "Documents"
        answer = self._window.create_file_dialog(
            webview.FileDialog.SAVE,
            directory=str(start if start.exists() else Path.home()),
            save_filename=name,
            file_types=(FILE_TYPES[fmt],),
        )
        if not answer:
            return None
        path = Path(answer if isinstance(answer, str) else answer[0])
        return path if path.suffix.lower() == f".{fmt}" else path.with_name(f"{path.name}.{fmt}")

    def _ask_open(self, fmt: str) -> Path | None:
        import webview

        answer = self._window.create_file_dialog(
            webview.FileDialog.OPEN, directory=str(Path.home()), file_types=(FILE_TYPES[fmt],)
        )
        return Path(answer[0]) if answer else None

    def _print_pdf(self, path: Path) -> None:
        """WebView2 prints the page to a file; the page's print styles show only the document."""
        from System import Func, Object  # .NET, through pythonnet (pywebview's own dependency)

        view = self._window.native.browser.webview
        started = {}  # WebView2 must be called on the window's own thread

        def start() -> None:
            started["task"] = view.CoreWebView2.PrintToPdfAsync(str(path), None)

        view.Invoke(Func[Object](start))
        if not _finished(started["task"]):
            raise OSError("PDF failed")

    def _set_work(self, **changes) -> None:
        with self._lock:
            self._work |= changes


FILE_TYPES = {
    "md": "Markdown (*.md)",
    "docx": "Word-dokument (*.docx)",
    "pdf": "PDF (*.pdf)",
    "toml": "Mall (*.toml)",
}


def _finished(task, timeout_s: float = PDF_TIMEOUT_S) -> bool:
    """Wait for a .NET task and tell if it succeeded.

    Never read task.Result before the task is done: pythonnet then stops every
    Python thread, also the window's own, which the PDF needs to get finished.
    The window froze for good that way.
    """
    deadline = time.monotonic() + timeout_s
    while not task.IsCompleted:
        if time.monotonic() > deadline:
            return False
        time.sleep(0.05)
    return not task.IsFaulted and not task.IsCanceled and bool(task.Result)


def _with_attendance(meta: dict, names: list[str]) -> dict:
    # Only stored when someone is ticked; nobody ticked means "not known" (Q78).
    names = list(dict.fromkeys(" ".join(str(n).split()) for n in names if str(n).strip()))
    meta = {k: v for k, v in meta.items() if k != "narvaro"}
    return meta | {"narvaro": names} if names else meta


def _user_errors(action) -> dict:
    try:
        return action()
    except (
        templates.TemplateError,
        editing.EditError,
        export.ExportError,
        transcribe.TranscribeError,
    ) as error:
        return {"fel": str(error)}
    except OSError as error:
        if paths.is_disk_full(error):
            return {"fel": paths.DISK_FULL}
        return {"fel": "Filen gick inte att läsa eller spara. Är den öppen i ett annat program?"}


def _meeting_folders() -> list[Path]:
    if not meetings.meetings_dir().exists():
        return []
    return sorted(
        (f for f in meetings.meetings_dir().iterdir() if (f / "meta.json").exists()),
        reverse=True,
    )


def _disk_gb(files: list[Path]) -> float:
    """At least 0.1 when there is anything, so a small leftover does not read as 0,0 GB."""
    size = sum(f.stat().st_size for f in files)
    return max(round(size / GIB, 1), 0.1) if size else 0


def _item_or_none(folder: Path) -> dict | None:
    """One damaged meta.json must not make every other meeting unreachable."""
    try:
        return _summary_item(folder)
    except (OSError, ValueError, KeyError, TypeError):
        log.warning("could not read the meeting %s", folder.name)
        return None


def _summary_item(folder: Path) -> dict:
    meta = meetings.read_meta(folder)
    started = datetime.fromisoformat(meta["startad"])
    due = retention.deletion_date(meta)
    steps = meta.get("steg", {})
    return {
        "id": folder.name,
        "datum": started.strftime("%Y-%m-%d"),
        "klockslag": started.strftime("%H:%M"),
        "lage": meta.get("lage", ""),
        "langd_s": meta.get("langd_s", 0),
        "steg": {step: steps.get(step, "väntar") for step in pipeline.STEPS},
        "steg_text": STEP_TEXT,
        "klar": all(steps.get(step) == "klar" for step in pipeline.STEPS),
        "ljud_finns": _has_audio(folder),
        "raderas": due.strftime("%Y-%m-%d"),
        "dagar_kvar": max((due - datetime.now(due.tzinfo)).days, 0),
        "har_anteckningar": (folder / templates.NOTES).exists(),
    }


def _has_audio(folder: Path) -> bool:
    return any((folder / name).exists() for name in TRACK_FILES.values())


def _audio_kept(folder: Path) -> str:
    # When only the documents are written again, the audio is already deleted.
    return " Ljudet finns kvar." if _has_audio(folder) else ""


def _read(path: Path) -> str:
    return path.read_text("utf-8") if path.exists() else ""


def run() -> None:
    """Open the window. Blocks until it is closed."""
    if not instance.is_first():
        instance.show_running(TITLE)
        return
    try:
        _open_window()
    except Exception as error:
        # Started from a shortcut there is no console, so the user would see nothing at all.
        log.error("the window failed: %s", type(error).__name__)
        _message_box("Mötesinspelaren kunde inte starta. Starta om datorn och försök igen.")


def _message_box(text: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10)  # MB_ICONERROR


def _open_window() -> None:
    import webview  # only the window needs it; tests and the CLI do not
    from webview.platforms import winforms

    if not winforms.is_chromium:  # pywebview would else show the page in Internet Explorer
        _message_box(
            "Microsoft Edge WebView2 saknas. Appen behöver det för att visa sitt fönster. "
            "Installera om Mötesinspelaren, eller hämta WebView2 Runtime från Microsoft."
        )
        return
    recover_interrupted()
    api = Api()
    api._window = webview.create_window(
        TITLE,
        # A file:// address: pywebview starts its own web server for a plain path,
        # even with http_server=False.
        url=PAGE.as_uri(),
        js_api=api,
        width=1240,
        height=820,
        min_size=(900, 600),
        background_color="#FFFFFF",
        text_select=True,
    )
    # WebView2 keeps its cache under our own data folder and forgets it on close.
    storage = paths.data_dir() / "webview"
    from moteinspelaren import tray  # Windows only, like the window itself

    webview.start(
        tray.attach,
        (api,),
        private_mode=True,
        storage_path=str(storage),
        http_server=False,
        icon=str(WEB / "logo.ico"),
    )
