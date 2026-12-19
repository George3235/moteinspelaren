"""Command-line interface. User-facing text is Swedish."""

import argparse
import sys

from moteinspelaren import __version__, downloads, hardware, paths
from moteinspelaren.tiers import GIB, Tier, suggest_tier

# Commands that later phases fill in: name -> (help text, phase).
NOT_BUILT = {
    "record": ("Spela in ett möte.", 2),
    "transcribe": ("Gör om en inspelning till text.", 3),
    "diarize": ("Dela upp texten per talare.", 4),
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

    for name, (help_text, _) in NOT_BUILT.items():
        commands.add_parser(name, help=help_text)

    args = parser.parse_args(argv)
    if args.command == "hardware":
        return show_hardware()
    if args.command == "models":
        return models_command(args.action, args.tier)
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


if __name__ == "__main__":
    sys.exit(main())
