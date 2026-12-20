"""Templates and the two documents: meeting notes (anteckningar.md) and summary.

A template is a TOML file with Markdown text for each document and extra rules
for the language model. The standard template Styrelsemöte ships with the app;
the user's own templates live in the data folder under mallar\\.
"""

import re
import tomllib
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from moteinspelaren import paths

STANDARD = "styrelsemote"
DRAFT_LABEL = "AI-genererat utkast – granska innan justering."
NOTES_ONLY = ("transkript", "punkter")
NOTES = "anteckningar.md"
SUMMARY = "sammanfattning.md"
UNRECORDED = "[Punkten fördes utan inspelning]"


class TemplateError(Exception):
    """A problem the user can fix, with a message in Swedish."""


@dataclass(frozen=True)
class Template:
    name: str
    notes_text: str
    notes_instructions: str
    summary_text: str
    summary_instructions: str


def load(name: str | None = None) -> Template:
    """The standard template, or the user's own file mallar\\<name>.toml."""
    name = name or STANDARD
    if Path(name).name != name or name in (".", ".."):
        raise TemplateError("Ogiltigt mallnamn.")
    own = paths.data_dir() / "mallar" / f"{name}.toml"
    if own.exists():
        text = own.read_text("utf-8-sig")
    elif name == STANDARD:
        text = files("moteinspelaren").joinpath("mallar", f"{STANDARD}.toml").read_text("utf-8")
    else:
        raise TemplateError(f"Hittade ingen mall som heter {name}.")
    try:
        data = tomllib.loads(text)
        template = Template(
            name=name,
            notes_text=data["anteckningar"]["text"],
            notes_instructions=data["anteckningar"].get("instruktioner", ""),
            summary_text=data["sammanfattning"]["text"],
            summary_instructions=data["sammanfattning"].get("instruktioner", ""),
        )
    except (tomllib.TOMLDecodeError, KeyError, TypeError):
        raise TemplateError(f"Mallen {name} går inte att läsa. Kontrollera filen.") from None
    if any(f"{{{field}}}" in template.summary_text for field in NOTES_ONLY):
        # The summary is kept; what was said must go after 15 days (PLAN.md, Radering).
        raise TemplateError(
            f"Mallen {name}: sammanfattningen sparas, så den får inte innehålla "
            "{transkript} eller {punkter}."
        )
    return template


def render(template: Template, underlag: dict, fields: dict, lines: list[dict], pauses: list):
    """Both documents as Markdown text: (notes, summary)."""
    points = underlag["punkter"]
    summary = underlag["sammanfattning"]
    decisions = [d for p in points for d in p["beslut"]]
    todos = [t for p in points for t in p["att_gora"]]
    values = fields | {
        "punkter": _points(points, [p["start_s"] for p in pauses if p.get("kanslig")]),
        "transkript": "\n".join(f"[{x['tid']}] {x['namn']}: {x['text']}" for x in lines),
        "i_korthet": summary["i_korthet"],
        "beslut": "\n".join(f"- {d['text']} [{d['tid']}]" for d in decisions) or "- Inga beslut.",
        "att_gora": "\n".join(f"| {t['vem']} | {t['vad']} | {t['senast']} |" for t in todos)
        or "| – | Inga uppgifter | – |",
        "oppna_fragor": "\n".join(f"- {q}" for q in summary["oppna_fragor"]) or "- Inga.",
        "nasta_mote": summary["nasta_mote"],
    }
    return tuple(
        _labelled(_fill(text, values)) for text in (template.notes_text, template.summary_text)
    )


def _labelled(text: str) -> str:
    # Own templates may leave the label out; every document carries it (CLAUDE.md).
    return text if DRAFT_LABEL in text else f"> {DRAFT_LABEL}\n\n{text}"


def _points(points: list[dict], sensitive_s: list[float]) -> str:
    """Numbered § sections; a sensitive pause gets its own § where it happened."""
    blocks, waiting = [], sorted(sensitive_s)
    for point in sorted(points, key=lambda p: _seconds(p["tid"])):
        while waiting and waiting[0] <= _seconds(point["tid"]):
            blocks.append(f"## §{len(blocks) + 1} {UNRECORDED}")
            waiting.pop(0)
        lines = [f"## §{len(blocks) + 1} {point['rubrik']}", f"Diskussion: {point['diskussion']}"]
        lines += [f"Beslut: {d['text']} [{d['tid']}]" for d in point["beslut"]]
        lines += [
            f"Att göra: {t['vem']} – {t['vad']} – senast {t['senast']} [{t['tid']}]"
            for t in point["att_gora"]
        ]
        blocks.append("\n".join(lines))
    blocks += [f"## §{len(blocks) + 1 + i} {UNRECORDED}" for i in range(len(waiting))]
    return "\n\n".join(blocks)


def _seconds(time: str) -> int:
    hours, minutes, seconds = (int(x) for x in time.split(":"))
    return hours * 3600 + minutes * 60 + seconds


def _fill(text: str, values: dict) -> str:
    # One pass, so "{transkript}" written by the model is not filled in afterwards;
    # and not str.format, because a user's template may contain other braces.
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m[1], m[0])), text)


def write(folder: Path, notes: str, summary: str) -> None:
    for name, text in ((NOTES, notes), (SUMMARY, summary)):
        temp = folder / (name + ".tmp")
        temp.write_text(text, "utf-8")
        temp.replace(folder / name)
