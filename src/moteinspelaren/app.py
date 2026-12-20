"""The window: pywebview shows web/index.html and calls the Api below from JavaScript.

There is no web server. The page is a local file, and JavaScript reaches Python
only through the methods of Api (pywebview's JS bridge). Every method returns
plain data, and a problem the user can fix comes back as {"fel": "..."}.
Long work (recording, processing) runs on a background thread; the page asks
for its state a few times a second.
"""

import logging
import threading
import time
from datetime import datetime
from pathlib import Path

from moteinspelaren import (
    diarize,
    export,
    hardware,
    llm,
    meetings,
    paths,
    pipeline,
    retention,
    summarize,
    templates,
    transcribe,
)
from moteinspelaren.recording import TICK_S, Recorder, RecordingError
from moteinspelaren.tiers import Tier, suggest_tier

log = logging.getLogger(__name__)

WEB = Path(__file__).parent / "web"
PAGE = WEB / "index.html"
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
TRANSCRIPT_HEADING = "\n---\n## Transkript"


class Api:
    """Everything the page may ask for. Method names are the page's vocabulary."""

    def __init__(self, recorder_factory=Recorder, process=pipeline.process):
        self._lock = threading.Lock()
        self._recorder_factory = recorder_factory
        self._process = process
        self._recorder: Recorder | None = None
        self._levels: dict[str, float] = {}
        self._work = {"mote": None, "text": "", "procent": None, "fel": None, "klar": True}
        self._tier: Tier | None = None
        self._gpu = False
        self._window = None  # set by run(); private, so the page cannot reach it

    # --- Lists ---------------------------------------------------------------

    def overview(self) -> dict:
        retention.purge_expired()
        return {
            "moten": [_summary_item(folder) for folder in _meeting_folders()],
            "mallar": _template_names(),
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
            "anteckningar": notes.split(TRANSCRIPT_HEADING)[0],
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
        item["forslag"] = diarize.board_names(paths.data_dir())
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

    # --- Recording -----------------------------------------------------------

    def start_recording(self, mode: str, template: str | None, count: int | None) -> dict:
        with self._lock:
            if self._recorder is not None:
                return {"fel": "En inspelning pågår redan."}
            if not self._work["klar"]:
                return {"fel": "Vänta tills förra mötet är bearbetat."}
            try:
                templates.load(template or None)  # a broken template should stop us now
            except templates.TemplateError as error:
                return {"fel": str(error)}
            folder = meetings.new_meeting(mode)
            meta = meetings.read_meta(folder)
            meetings.write_meta(folder, meta | {"mall": template or None, "antal": count or None})
            recorder = self._recorder_factory(folder, mode)
            try:
                recorder.start()
            except (RecordingError, OSError) as error:
                meetings.remove_if_empty(folder)
                message = str(error) if isinstance(error, RecordingError) else DEVICE_ERROR
                return {"fel": message}
            self._recorder = recorder
        threading.Thread(target=self._keep_recording, args=(recorder,), daemon=True).start()
        return self.recording_state()

    def recording_state(self) -> dict:
        with self._lock:
            recorder = self._recorder
            if recorder is None:
                return {"aktiv": False, "bearbetning": dict(self._work)}
            return {
                "aktiv": True,
                "mote": recorder.folder.name,
                "lage": recorder.mode,
                "sekunder": recorder.elapsed_s,
                "pausad": recorder.paused,
                "nivaer": dict(self._levels),
                "enhetsbyten": len(recorder.device_switches),
                "bearbetning": dict(self._work),
            }

    def pause(self) -> dict:
        return self._with_recorder(lambda r: r.resume() if r.paused else r.pause())

    def sensitive(self) -> dict:
        # A sensitive point pauses the recording; the notes get a § without content.
        return self._with_recorder(lambda r: None if r.paused else r.pause(sensitive=True))

    def stop(self) -> dict:
        with self._lock:
            recorder, self._recorder = self._recorder, None
        if recorder is None:
            return self.recording_state()
        meta = recorder.stop()
        if meta["langd_s"] >= 1:
            self.process(recorder.folder.name)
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
        threading.Thread(target=self._run_process, args=(folder,), daemon=True).start()
        return {"bearbetning": dict(self._work)}

    def processing_state(self) -> dict:
        with self._lock:
            return dict(self._work)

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
                except OSError:
                    log.warning("audio device failed during recording")
            time.sleep(TICK_S)

    def _hardware(self) -> tuple[Tier, bool]:
        if self._tier is None:
            info = hardware.detect()
            self._tier = suggest_tier(info.ram_bytes, info.max_vram_bytes)
            self._gpu = bool(info.gpus)
        return self._tier, self._gpu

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
                None,
                meta.get("antal"),
                report=lambda text: step(text.rstrip(" …")),
                track_progress=track,
                piece_progress=piece,
            )
        except USER_ERRORS as error:
            self._set_work(fel=str(error), klar=True)
            return
        except Exception as error:
            # Only the type: an error message can quote transcript text.
            log.error("processing failed: %s", type(error).__name__)
            self._set_work(fel="Något gick fel. Ljudet finns kvar, försök igen.", klar=True)
            return
        self._set_work(text="Klart", procent=100, klar=True)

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

    def _print_pdf(self, path: Path) -> None:
        """WebView2 prints the page to a file; the page's print styles show only the document."""
        from System import Func, Object  # .NET, through pythonnet (pywebview's own dependency)

        view = self._window.native.browser.webview
        started = {}  # WebView2 must be called on the window's own thread

        def start() -> None:
            started["task"] = view.CoreWebView2.PrintToPdfAsync(str(path), None)

        view.Invoke(Func[Object](start))
        if not started["task"].Result:
            raise OSError("PDF failed")

    def _set_work(self, **changes) -> None:
        with self._lock:
            self._work |= changes


DEVICE_ERROR = (
    "Ljudenheten gick inte att använda. Kontrollera att mikrofon och högtalare är anslutna."
)


FILE_TYPES = {
    "md": "Markdown (*.md)",
    "docx": "Word-dokument (*.docx)",
    "pdf": "PDF (*.pdf)",
}


def _meeting_folders() -> list[Path]:
    if not meetings.meetings_dir().exists():
        return []
    return sorted(
        (f for f in meetings.meetings_dir().iterdir() if (f / "meta.json").exists()),
        reverse=True,
    )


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
        "ljud_finns": any((folder / name).exists() for name in ("mic.wav", "system.wav")),
        "raderas": due.strftime("%Y-%m-%d"),
        "dagar_kvar": max((due - datetime.now(due.tzinfo)).days, 0),
        "har_anteckningar": (folder / templates.NOTES).exists(),
    }


def _template_names() -> list[str]:
    own = paths.data_dir() / "mallar"
    names = sorted(p.stem for p in own.glob("*.toml")) if own.exists() else []
    return [templates.STANDARD] + [n for n in names if n != templates.STANDARD]


def _read(path: Path) -> str:
    return path.read_text("utf-8") if path.exists() else ""


def run() -> None:
    """Open the window. Blocks until it is closed."""
    import webview  # only the window needs it; tests and the CLI do not

    api = Api()
    api._window = webview.create_window(
        "Mötesinspelaren",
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
    webview.start(private_mode=True, storage_path=str(storage), http_server=False)
