"""Templates and the two documents: meeting notes (anteckningar.md) and summary.

A template is a TOML file with Markdown text for each document and extra rules
for the language model. The standard template Styrelsemöte ships with the app;
the user's own templates live in the data folder under mallar\\.
"""

import json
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


# --- Own templates: the editor's operations -----------------------------------------
# A template's id is its file name without .toml; "namn" inside the file is what the
# user sees. The standard template's id is reserved, so it can never be overwritten.

FIELDS = (
    "organisation",
    "datum",
    "deltagare",
    "franvarande",
    "langd",
    "punkter",
    "transkript",
    "i_korthet",
    "beslut",
    "att_gora",
    "oppna_fragor",
    "nasta_mote",
)
BAD_FILE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def own_dir() -> Path:
    return paths.data_dir() / "mallar"


def source(template_id: str | None = None) -> dict:
    """The template's parts for the editor: namn, and text + instruktioner per document."""
    load(template_id)  # checks the name and that the file can be read
    template_id = template_id or STANDARD
    data = tomllib.loads(_source_text(template_id))
    return {
        "id": template_id,
        "namn": data.get("namn", template_id),
        "egen": template_id != STANDARD,
        "anteckningar": {k: data["anteckningar"].get(k, "") for k in ("text", "instruktioner")},
        "sammanfattning": {k: data["sammanfattning"].get(k, "") for k in ("text", "instruktioner")},
    }


def listed() -> list[dict]:
    """The standard template first, then the user's own by name."""
    own = sorted(own_dir().glob("*.toml")) if own_dir().exists() else []
    items = []
    for path in own:
        if path.stem == STANDARD:
            continue
        try:
            items.append({"id": path.stem, "namn": source(path.stem)["namn"], "egen": True})
        except TemplateError:
            items.append({"id": path.stem, "namn": path.stem, "egen": True, "trasig": True})
    items.sort(key=lambda item: item["namn"].casefold())
    return [{"id": STANDARD, "namn": source()["namn"], "egen": False}, *items]


def save(template_id: str | None, data: dict) -> str:
    """Write an own template; a new one gets an id from its name. Returns the id."""
    name = data.get("namn", "").strip()
    if not name:
        raise TemplateError("Mallen behöver ett namn.")
    if template_id in (None, ""):
        template_id = _free_id(name)
    elif template_id == STANDARD:
        raise TemplateError("Standardmallen kan inte ändras. Gör en kopia och ändra den.")
    else:
        load(template_id)  # must already exist and the id must be a plain file name
    text = _toml(name, data)
    _check(text, name)
    own_dir().mkdir(parents=True, exist_ok=True)
    temp = own_dir() / f"{template_id}.toml.tmp"
    temp.write_text(text, "utf-8")
    temp.replace(own_dir() / f"{template_id}.toml")
    return template_id


def copy(template_id: str) -> str:
    data = source(template_id)
    return save(None, data | {"namn": f"Kopia av {data['namn']}"})


def delete(template_id: str) -> None:
    if template_id == STANDARD:
        raise TemplateError("Standardmallen kan inte raderas.")
    path = own_dir() / f"{template_id}.toml"
    # Not load(): a file that cannot be read must still be possible to delete.
    if Path(template_id).name != template_id or not path.exists():
        raise TemplateError("Hittade ingen sådan mall.")
    path.unlink()


def export_to(template_id: str, path: Path) -> None:
    path.write_text(_source_text(template_id or STANDARD), "utf-8")


def import_from(path: Path) -> str:
    """Read a template file someone shared and save it as a new own template."""
    try:
        text = path.read_text("utf-8-sig")
        data = tomllib.loads(text)
        name = str(data.get("namn") or path.stem)
        parts = {k: dict(data[k]) for k in ("anteckningar", "sammanfattning")}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError, KeyError, TypeError, ValueError):
        raise TemplateError("Filen är ingen mall som går att läsa.") from None
    return save(None, parts | {"namn": name})


def _source_text(template_id: str) -> str:
    own = own_dir() / f"{template_id}.toml"
    if own.exists():
        return own.read_text("utf-8-sig")
    return files("moteinspelaren").joinpath("mallar", f"{STANDARD}.toml").read_text("utf-8")


def _free_id(name: str) -> str:
    base = BAD_FILE_CHARS.sub("", name).strip(" .") or "mall"
    base = base[:60]
    candidate, n = base, 2
    while candidate.casefold() == STANDARD or (own_dir() / f"{candidate}.toml").exists():
        candidate, n = f"{base} {n}", n + 1
    return candidate


def _toml(name: str, data: dict) -> str:
    lines = [f"namn = {json.dumps(' '.join(name.split()), ensure_ascii=False)}"]
    for part in ("anteckningar", "sammanfattning"):
        values = data.get(part) or {}
        lines += ["", f"[{part}]"]
        lines.append(f"instruktioner = {_string(values.get('instruktioner', ''))}")
        lines.append(f"text = {_string(values.get('text', ''))}")
    return "\n".join(lines) + "\n"


def _string(value) -> str:
    # A multi-line TOML string, so the file stays readable when shared.
    text = str(value).replace("\r\n", "\n").replace("\\", "\\\\").replace('"', '\\"')
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)
    return f'"""\n{text}"""'


def _check(text: str, name: str) -> None:
    """The same checks as load(), before anything is written."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise TemplateError(f"Mallen {name} går inte att spara.") from None
    for part in ("anteckningar", "sammanfattning"):
        if not data[part]["text"].strip():
            raise TemplateError("Båda dokumenten behöver en text.")
    if any(f"{{{field}}}" in data["sammanfattning"]["text"] for field in NOTES_ONLY):
        raise TemplateError(
            "Sammanfattningen sparas, så den får inte innehålla {transkript} eller {punkter}."
        )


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
        labelled(_fill(text, values)) for text in (template.notes_text, template.summary_text)
    )


def labelled(text: str) -> str:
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
