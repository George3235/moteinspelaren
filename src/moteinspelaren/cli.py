"""Command-line interface. User-facing text is Swedish."""

import argparse
import logging
import msvcrt
import os
import sys
import time

from moteinspelaren import __version__, diarize, downloads, hardware, meetings, paths, transcribe
from moteinspelaren.recording import TICK_S, Recorder, RecordingError
from moteinspelaren.tiers import GIB, Tier, suggest_tier

# Commands that later phases fill in: name -> (help text, phase).
MEETING_HELP = "Mötets id, t.ex. 2026-12-19_1830. Standard: senaste."
NOT_BUILT = {
    "summarize": ("Skriv mötesanteckningar och sammanfattning.", 5),
    "export": ("Exportera dokumenten.", 6),
}


def main(argv: list[str] | None = None) -> int:
    # Windows pipes default to the ANSI code page, which garbles å, ä and ö.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        prog="moteinspelaren",
        description="Spelar in möten och skriver svenska anteckningar, helt offline.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="kommando")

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

    for name, (help_text, _) in NOT_BUILT.items():
        commands.add_parser(name, help=help_text)

    args = parser.parse_args(argv)
    if args.command == "hardware":
        return show_hardware()
    if args.command == "models":
        return models_command(args.action, args.tier)
    if args.command == "record":
        return record_command(args.lage)
    if args.command == "transcribe":
        _start_log()
        return transcribe_command(args.mote, args.niva, args.cpu)
    if args.command == "diarize":
        _start_log()
        return diarize_command(args.mote, args.antal)
    if args.command == "rename":
        return rename_command(args.mote, args.gammalt, args.nytt)
    print(f"Inte byggt än (fas {NOT_BUILT[args.command][1]}).")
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
        tier = suggest_tier(info.ram_bytes, info.max_vram_bytes)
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


def record_command(mode: str) -> int:
    folder = meetings.new_meeting(mode)
    recorder = Recorder(folder, mode)
    try:
        recorder.start()
    except (RecordingError, OSError) as error:
        print(error if isinstance(error, RecordingError) else DEVICE_ERROR)
        meetings.remove_if_empty(folder)
        return 1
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
    except OSError:
        print(f"\n\n{DEVICE_ERROR} Det som hann spelas in är sparat.")
    finally:
        meta = recorder.stop()  # always finish the files, whatever happened
    cpu = (time.process_time() - cpu_start) / (time.monotonic() - wall_start) / os.cpu_count()
    print(f"\n\nSparat i {folder}")
    print(f"Längd: {_clock(meta['langd_s'])}, pauser: {len(meta['pauser'])}")
    print(f"Processor: {cpu * 100:.1f} % av hela processorn")
    return 0


DEVICE_ERROR = (
    "Ljudenheten gick inte att använda. Kontrollera att mikrofon och högtalare är anslutna."
)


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
    tier = Tier(tier_value) if tier_value else suggest_tier(info.ram_bytes, info.max_vram_bytes)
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
        lines = diarize.diarize_meeting(folder, count, progress=_print_track_progress)
    except diarize.DiarizeError as error:
        print(f"\n{error}")
        return 1
    print(f"\n\nKlart på {_clock(time.monotonic() - started)}.")
    labels = list(dict.fromkeys(line["talare"] for line in lines))
    for label in labels:
        print(f"  {label}: {sum(line['talare'] == label for line in lines)} repliker")
    if labels:
        print(f'Döp om en talare: moteinspelaren rename "{labels[0]}" "Namn"')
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


def _print_track_progress(track: str, percent: int) -> None:
    print(f"\r{TRACK_LABELS[track]}: {percent} %   ", end="", flush=True)


def _start_log() -> None:
    """Technical events only. Never transcript text, names or audio (see CLAUDE.md)."""
    folder = paths.data_dir() / "loggar"
    folder.mkdir(parents=True, exist_ok=True)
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
