"""The association's own lists: its name, the board and the word list.

Kept as plain text files in the data folder (beslut 2026-12-21), so they are easy
to read and back up:
  installningar.toml  organisation, kontakt and the GDPR checklist (gdpr.py)
  styrelse.txt        one member per line: "Anna Ek, ordförande"
  ordlista.txt        one word per line, best with an explanation: "käka = äta"
"""

import json
import re
import threading
import tomllib
from pathlib import Path

from moteinspelaren import paths

SETTINGS = "installningar.toml"
BOARD = "styrelse.txt"
GLOSSARY = "ordlista.txt"
MAX_NAME = 80
# The window calls Python on a new thread per call; two quick ticks must not
# read and write installningar.toml at the same time.
_settings_lock = threading.Lock()


class AssociationError(Exception):
    """A problem the user can fix, with a message in Swedish."""


def read() -> dict:
    root = paths.data_dir()
    settings = read_settings()
    return {
        "organisation": settings.get("organisation", ""),
        "kontakt": settings.get("kontakt", ""),
        "styrelse": board(),
        "ordlista": _text(root / GLOSSARY),
    }


def board() -> list[dict]:
    """[{"namn": "Anna Ek", "roll": "ordförande"}, ...] in the order of the file."""
    members = []
    for line in _text(paths.data_dir() / BOARD).splitlines():
        # Same split as diarize.board_names(); "=" was allowed before the window existed.
        name = re.split(r"[,=]", line, maxsplit=1)[0]
        role = line[len(name) + 1 :]
        if name.strip():
            members.append({"namn": name.strip(), "roll": role.strip()})
    return members


def save(data: dict) -> None:
    """Write all three files after checking them, so a bad value changes nothing."""
    organisation = _clean(data.get("organisation", ""))
    contact = _clean(data.get("kontakt", ""))
    if len(organisation) > MAX_NAME or len(contact) > MAX_NAME:
        raise AssociationError("Föreningens namn eller kontakten är för lång.")
    members = []
    for member in data.get("styrelse", []):
        name = _clean(member.get("namn", ""))
        role = _clean(member.get("roll", ""))
        if not name:
            continue
        if re.search(r"[,=]", name):
            raise AssociationError("Ett namn får inte innehålla komma eller likhetstecken.")
        if len(name) > MAX_NAME or len(role) > MAX_NAME:
            raise AssociationError("Ett namn eller en roll är för lång.")
        if name.casefold() in (m["namn"].casefold() for m in members):
            # No name in the message: error messages never carry names (CLAUDE.md).
            raise AssociationError("Samma namn står två gånger i styrelsen.")
        members.append({"namn": name, "roll": role})
    glossary = "\n".join(line.rstrip() for line in str(data.get("ordlista", "")).splitlines())

    root = paths.data_dir()
    root.mkdir(parents=True, exist_ok=True)
    update_settings({"organisation": organisation, "kontakt": contact})
    board_text = "".join(
        f"{m['namn']}, {m['roll']}\n" if m["roll"] else f"{m['namn']}\n" for m in members
    )
    _write(root / BOARD, board_text)
    _write(root / GLOSSARY, glossary.strip() + "\n" if glossary.strip() else "")


def _clean(value) -> str:
    # Control characters (pasted text) are not allowed in TOML and would make the
    # whole settings file unreadable.
    return " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", str(value)).split())


def read_settings() -> dict:
    """installningar.toml as a dict; a broken file counts as empty."""
    try:
        return tomllib.loads(_text(paths.data_dir() / SETTINGS))
    except tomllib.TOMLDecodeError:
        return {}


def update_settings(changes: dict) -> None:
    """Change some keys and keep the rest. Values are text or true/false."""
    with _settings_lock:
        _write_settings(read_settings() | changes)


def _write_settings(settings: dict) -> None:
    lines = []
    for key, value in settings.items():
        if isinstance(value, bool):
            lines.append(f"{key} = {str(value).lower()}")
        elif isinstance(value, str):
            lines.append(f"{key} = {json.dumps(value, ensure_ascii=False)}")
    root = paths.data_dir()
    root.mkdir(parents=True, exist_ok=True)
    _write(root / SETTINGS, "".join(line + "\n" for line in lines))


def _text(path: Path) -> str:
    return path.read_text("utf-8-sig") if path.exists() else ""


def _write(path: Path, text: str) -> None:
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, "utf-8")
    temp.replace(path)
