"""Command-line interface. User-facing text is Swedish."""

import argparse
import logging
import msvcrt
import os
import sys
import time
from pathlib import Path

from moteinspelaren import (
    __version__,
    diarize,
    downloads,
    export,
    hardware,
    llm,
    meetings,
    models,
    paths,
    pipeline,
    retention,
    summarize,
    templates,
    transcribe,
)
from moteinspelaren.recording import DEVICE_ERROR, TICK_S, Recorder, RecordingError
from moteinspelaren.tiers import GIB, Tier, suggest_tier

# Commands that later phases fill in: name -> (help text, phase).
TEMPLATE_HELP = "Mallens namn. Standard: styrelsemote."
USER_ERRORS = (
    transcribe.TranscribeError,
    diarize.DiarizeError,
    summarize.SummarizeError,
    llm.LlmError,
    templates.TemplateError,
)
MEETING_HELP = "Mötets id, t.ex. 2026-12-19_1830. Standard: senaste."


def main(argv: list[str] | None = None) -> int:
    # Windows pipes default to the ANSI code page, which garbles å, ä and ö.
    # Started from a shortcut (pythonw) there is no console, and both are None.
    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        prog="moteinspelaren",
        description="Spelar in möten och skriver svenska anteckningar, helt offline.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="kommando")

    commands.add_parser("app", help="Öppna fönstret.")
    commands.add_parser("hardware", help="Visa datorns minne och föreslagen nivå.")

    models = commands.add_parser("models", help="Visa eller ladda ner modeller och program.")
    models.add_argument("action", choices=["list", "download"])
    models.add_argument(
        "--tier", choices=[t.value for t in Tier], help="Standard: föreslagen nivå."
    )

    record = commands.add_parser("record", help="Spela in ett möte.")
    record.add_argument(
        "--lage",
        choices=meetings.MODES,
        default="samtal",
        help="samtal = mikrofon + datorljud (standard), fysiskt = bara mikrofon.",
    )
    record.add_argument("--mall", help=TEMPLATE_HELP)
    record.add_argument(
        "--antal",
        type=int,
        choices=range(1, 21),
        metavar="1-20",
        help="Hur många som är med i mötet, du själv inräknad.",
    )

    trans = commands.add_parser("transcribe", help="Gör om en inspelning till text.")
    trans.add_argument("mote", nargs="?", help=MEETING_HELP)
    trans.add_argument("--niva", choices=[t.value for t in Tier], help="Standard: föreslagen nivå.")
    trans.add_argument("--cpu", action="store_true", help="Använd inte grafikkortet.")

    speakers = commands.add_parser("diarize", help="Dela upp texten per talare.")
    speakers.add_argument("mote", nargs="?", help=MEETING_HELP)
    speakers.add_argument(
        "--antal",
        type=int,
        choices=range(1, 21),
        metavar="1-20",
        help="Hur många som talade, om du vet det.",
    )

    rename = commands.add_parser("rename", help="Ge en talare ett namn.")
    rename.add_argument("gammalt", nargs="?", help='T.ex. "Talare 2". Utelämna för att se talarna.')
    rename.add_argument("nytt", nargs="?", help='T.ex. "Anna Ek". Utelämna för att se förslag.')
    rename.add_argument("--mote", help=MEETING_HELP)

    out = commands.add_parser("export", help="Spara ett dokument som Markdown eller Word.")
    out.add_argument("mote", nargs="?", help=MEETING_HELP)
    out.add_argument("--dokument", choices=list(export.KINDS), default="anteckningar")
    out.add_argument(
        "--format", choices=["md", "docx"], default="docx", help="PDF: använd fönstret."
    )
    out.add_argument("--till", type=Path, help="Mapp att spara i. Standard: Dokument.")

    docs = commands.add_parser("summarize", help="Skriv mötesanteckningar och sammanfattning.")
    chain = commands.add_parser(
        "process", help="Kör alla steg som inte är klara och radera ljudet."
    )
    for sub in (docs, chain):
        sub.add_argument("mote", nargs="?", help=MEETING_HELP)
        sub.add_argument("--mall", help=TEMPLATE_HELP)
        sub.add_argument(
            "--niva", choices=[t.value for t in Tier], help="Standard: föreslagen nivå."
        )
        sub.add_argument("--cpu", action="store_true", help="Använd inte grafikkortet.")
        sub.add_argument("--narvarande", help='Vilka som var med, t.ex. "Anna Ek, Bertil".')
    chain.add_argument("--antal", type=int, choices=range(1, 21), metavar="1-20")

    args = parser.parse_args(argv)
    retention.purge_expired()  # the 15-day rule is checked whenever the app is used
    if args.command == "app":
        _start_log()
        from moteinspelaren import app  # the window library is only loaded when needed

        app.run()
        return 0
    if args.command == "hardware":
        return show_hardware()
    if args.command == "models":
        return models_command(args.action, args.tier)
    if args.command == "record":
        _start_log()
        return record_command(args.lage, args.mall, args.antal)
    if args.command == "transcribe":
        _start_log()
        return transcribe_command(args.mote, args.niva, args.cpu)
    if args.command == "diarize":
        _start_log()
        return diarize_command(args.mote, args.antal)
    if args.command in ("summarize", "process"):
        _start_log()
        present = [n.strip() for n in args.narvarande.split(",")] if args.narvarande else None
        options = (args.mote, args.mall, args.niva, args.cpu, present)
        if args.command == "summarize":
            return summarize_command(*options)
        return process_command(*options, args.antal)
    if args.command == "export":
        return export_command(args.mote, args.dokument, args.format, args.till)
    if args.command == "rename":
        return rename_command(args.mote, args.gammalt, args.nytt)
    parser.print_help()
    return 1


def show_hardware() -> int:
    info = hardware.detect()
    print(f"RAM: {info.ram_bytes / GIB:.1f} GB")
    if not info.gpus:
        print("Grafikkort: inget hittat")
    for gpu in info.gpus:
        print(f"Grafikkort: {gpu.name}, {gpu.vram_bytes / GIB:.1f} GB minne")
    tier = suggest_tier(info.ram_bytes, info.max_vram_bytes)
    print(f"Föreslagen nivå: {tier.label}")
    return 0


def models_command(action: str, tier_value: str | None) -> int:
    if tier_value:
        tier = Tier(tier_value)
    else:
        info = hardware.detect()
        tier = models.active_tier(info)
    items = downloads.files_for_tier(tier)
    root = paths.data_dir()

    print(f"Nivå: {tier.label}. Mapp: {root}")
    for item in items:
        if not item.published:
            status = "inte publicerad än"
        elif downloads.is_installed(item, root):
            status = "finns"
        else:
            status = f"{item.size / GIB:.2f} GB"
        print(f"  {item.id}: {status}")
    if action == "list":
        return 0

    for item in items:
        if not item.published:
            continue
        try:
            downloads.download(item, root, progress=_print_progress(item.id))
        except downloads.DownloadError as error:
            print(f"\n{error}", file=sys.stderr)
            return 1
        print(f"\r  {item.id}: klar          ")
    return 0


def _print_progress(name: str):
    def report(done: int, total: int) -> None:
        if total:
            print(f"\r  {name}: {done * 100 // total} %", end="", flush=True)

    return report


TRACK_LABELS = {"mic": "Mikrofon", "system": "Datorljud"}


def record_command(mode: str, template_name: str | None = None, count: int | None = None) -> int:
    folder = meetings.new_meeting(mode)
    if count:
        meetings.write_meta(folder, meetings.read_meta(folder) | {"antal": count})
    recorder = Recorder(folder, mode)
    try:
        recorder.start()
    except (RecordingError, OSError) as error:
        print(error if isinstance(error, RecordingError) else DEVICE_ERROR)
        meetings.remove_if_empty(folder)
        return 1
    print('Tips: låt alla säga sitt namn, till exempel "Hej, det här är Anna".')
    if mode == "samtal":
        print("Tips: använd hörlurar, annars hamnar de andras röster två gånger.")
        print("Ställ ljudutgången i Discord, WhatsApp eller Messenger på Standard och byt")
        print("ljudenhet via högtalarikonen i Windows. Appen hör bara Windows standardenhet.")
    print("P = paus/fortsätt   K = känslig punkt (pausar)   S = stoppa\n")
    cpu_start, wall_start = time.process_time(), time.monotonic()
    try:
        _record_until_stopped(recorder)
    except KeyboardInterrupt:
        pass
    except RecordingError as error:
        print(f"\n\n{error}")
    except OSError:
        print(f"\n\n{DEVICE_ERROR} Det som hann spelas in är sparat.")
    finally:
        meta = recorder.stop()  # always finish the files, whatever happened
    cpu = (time.process_time() - cpu_start) / (time.monotonic() - wall_start) / os.cpu_count()
    print(f"\n\nSparat i {folder}")
    print(f"Längd: {_clock(meta['langd_s'])}, pauser: {len(meta['pauser'])}")
    print(f"Processor: {cpu * 100:.1f} % av hela processorn")
    if meta["langd_s"] < 1:
        return 0
    # The chain starts at Stop (PLAN.md); Ctrl+C stops it and the audio stays.
    print("\nBearbetningen startar. Ctrl+C avbryter; ljudet finns kvar och kan bearbetas senare.")
    return process_command(folder.name, template_name, None, False, None)


def _record_until_stopped(recorder: Recorder) -> None:
    shown_switches = 0
    while True:
        levels = recorder.tick()
        for elapsed_s in recorder.device_switches[shown_switches:]:
            print(f"\n{_clock(elapsed_s)}  Bytte ljudenhet.")
        shown_switches = len(recorder.device_switches)
        key = msvcrt.getwch().lower() if msvcrt.kbhit() else ""
        if key == "s":
            return
        if key == "p" and recorder.paused:
            recorder.resume()
        elif key == "p":
            recorder.pause()
        if key == "k":
            recorder.pause(sensitive=True)
        print(f"\r{_status_line(recorder.elapsed_s, levels, recorder.paused)}", end="")
        time.sleep(TICK_S)


def transcribe_command(meeting_id: str | None, tier_value: str | None, cpu: bool) -> int:
    folder = meetings.find(meeting_id) if meeting_id else meetings.latest()
    if folder is None or not (folder / "mic.wav").exists():
        print("Hittade ingen inspelning att transkribera.")
        return 1
    info = hardware.detect()
    tier = Tier(tier_value) if tier_value else models.active_tier(info)
    print(f"Transkriberar {folder.name} med nivån {tier.label}.")
    started = time.monotonic()
    try:
        segments = transcribe.transcribe_meeting(
            folder, tier, gpu=bool(info.gpus) and not cpu, progress=_print_track_progress
        )
    except transcribe.TranscribeError as error:
        print(f"\n{error}")
        return 1
    meta = meetings.read_meta(folder)
    seconds = time.monotonic() - started
    print(f"\n\nKlart: {len(segments)} repliker sparade i {folder / transcribe.TRANSCRIPT}")
    print(f"Tid: {_clock(seconds)} för {_clock(meta['langd_s'])} ljud.")
    return 0


def diarize_command(meeting_id: str | None, count: int | None) -> int:
    folder = meetings.find(meeting_id) if meeting_id else meetings.latest(transcribe.TRANSCRIPT)
    if folder is None:
        print("Hittade ingen inspelning.")
        return 1
    print(f"Delar upp {folder.name} per talare.")
    started = time.monotonic()
    try:
        diarize.diarize_meeting(folder, count, progress=_print_track_progress)
    except diarize.DiarizeError as error:
        print(f"\n{error}")
        return 1
    print(f"\n\nKlart på {_clock(time.monotonic() - started)}.")
    _print_speakers(folder)
    return 0


def export_command(meeting_id: str | None, kind: str, fmt: str, folder_to: Path | None) -> int:
    folder = meetings.find(meeting_id) if meeting_id else meetings.latest(export.KINDS[kind])
    if folder is None:
        print("Hittade inget möte med det dokumentet.")
        return 1
    target_dir = folder_to or Path.home() / "Documents"
    path = target_dir / export.file_name(folder, kind, fmt)
    try:
        text = export.document(folder, kind)
        (export.write_markdown if fmt == "md" else export.write_docx)(text, path)
    except export.ExportError as error:
        print(error)
        return 1
    except OSError:
        print("Filen gick inte att spara. Finns mappen, och är filen stängd i Word?")
        return 1
    print(f"Sparade {path}")
    print("Appen raderar inte filen. Radera den själv när protokollet är justerat.")
    return 0


def rename_command(meeting_id: str | None, old: str | None, new: str | None) -> int:
    folder = meetings.find(meeting_id) if meeting_id else meetings.latest(transcribe.TRANSCRIPT)
    if folder is None:
        print("Hittade ingen inspelning.")
        return 1
    try:
        if old and new:
            diarize.rename(folder, old, new)
            print(f"{old} heter nu {new.strip()} i hela transkriptet.")
            return 0
        shown = diarize.speakers(transcribe.read_transcript(folder))
    except (diarize.DiarizeError, transcribe.TranscribeError) as error:
        print(error)
        return 1
    if not shown:
        print("Mötet har inga talare än. Kör: moteinspelaren diarize")
        return 1
    print(f"Talare i {folder.name}:")
    for label, name in shown.items():
        print(f"  {label}" + (f" = {name}" if name != label else ""))
    if old:
        suggestions = diarize.board_names(paths.data_dir())
        print("Förslag från styrelse.txt: " + (", ".join(suggestions) or "inga (filen saknas)"))
    return 0


def _setup(meeting_id, template_name, tier_value, cpu, having):
    """The meeting folder, template, tier and GPU choice shared by summarize and process."""
    folder = meetings.find(meeting_id) if meeting_id else meetings.latest(having)
    if folder is None:
        raise transcribe.TranscribeError("Hittade ingen inspelning.")
    info = hardware.detect()
    tier = Tier(tier_value) if tier_value else models.active_tier(info)
    return folder, templates.load(template_name), tier, bool(info.gpus) and not cpu


def summarize_command(meeting_id, template_name, tier_value, cpu, present) -> int:
    try:
        folder, template, tier, gpu = _setup(
            meeting_id, template_name, tier_value, cpu, transcribe.TRANSCRIPT
        )
        print(f"Skriver dokumenten för {folder.name} med nivån {tier.label}.")
        started = time.monotonic()
        pipeline.documents(folder, tier, gpu, template, present, _print_piece_progress)
    except USER_ERRORS as error:
        print(f"\n{error}")
        return 1
    print(f"\n\nKlart på {_clock(time.monotonic() - started)}.")
    _print_result(folder)
    return 0


def process_command(meeting_id, template_name, tier_value, cpu, present, count=None) -> int:
    try:
        folder, template, tier, gpu = _setup(
            meeting_id, template_name, tier_value, cpu, "meta.json"
        )
        print(f"Bearbetar {folder.name} med nivån {tier.label}.")
        started = time.monotonic()
        pipeline.process(
            folder,
            tier,
            gpu,
            template,
            present,
            count,
            report=lambda text: print(f"\n{text}"),
            track_progress=_print_track_progress,
            piece_progress=_print_piece_progress,
        )
    except USER_ERRORS as error:
        print(f"\n{error}")
        return 1
    print(f"\n\nKlart på {_clock(time.monotonic() - started)}.")
    _print_result(folder)
    return 0


def _print_result(folder) -> None:
    print(f"Mötesanteckningar: {folder / templates.NOTES}")
    print(f"Sammanfattning:    {folder / templates.SUMMARY}")
    if not (folder / "mic.wav").exists():
        print("Ljudet är raderat, eftersom alla steg lyckades.")
    meta = meetings.read_meta(folder)
    print(f"Anteckningar och transkript raderas {retention.deletion_date(meta):%Y-%m-%d}.")
    _print_speakers(folder)


def _print_speakers(folder) -> None:
    """Who was found, named from the introductions or not, and how to fix a name."""
    data = transcribe.read_transcript(folder)
    lines = data["segment"]
    shown = diarize.speakers(data)
    if not shown:
        return
    print("\nTalare:")
    for label, name in shown.items():
        count = sum(line.get("talare") == label for line in lines)
        named = f"{name} ({label})" if name != label else label
        print(f"  {named}: {count} repliker")
    unnamed = [label for label, name in shown.items() if name == label and label != diarize.YOU]
    first = unnamed[0] if unnamed else next(iter(shown))
    print(f'Rätta eller ge namn: moteinspelaren rename "{first}" "Namn"')
    print("Kör sedan summarize igen, så kommer namnen med i dokumenten.")


def _print_piece_progress(done: int, total: int) -> None:
    print(f"\rDel {min(done + 1, total)} av {total}   ", end="", flush=True)


def _print_track_progress(track: str, percent: int) -> None:
    print(f"\r{TRACK_LABELS[track]}: {percent} %   ", end="", flush=True)


def _start_log() -> None:
    """Technical events only. Never transcript text, names or audio (see CLAUDE.md)."""
    folder = paths.data_dir() / "loggar"
    folder.mkdir(parents=True, exist_ok=True)
    # pywebview logs whole tracebacks, which can hold file paths with the user's name.
    logging.getLogger("pywebview").propagate = False
    logging.basicConfig(
        filename=folder / "moteinspelaren.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )


def _clock(seconds: float) -> str:
    seconds = int(seconds)
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def _status_line(elapsed_s: float, levels: dict[str, float], paused: bool) -> str:
    if paused:
        return f"{_clock(elapsed_s)}  PAUSAD – tryck P för att fortsätta          "
    meters = "  ".join(
        f"{TRACK_LABELS[name]} {'█' * round(value * 10):<10}" for name, value in levels.items()
    )
    return f"{_clock(elapsed_s)}  {meters}"


if __name__ == "__main__":
    sys.exit(main())
