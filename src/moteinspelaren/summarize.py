"""Turn the transcript into the material for the two documents (underlag.json).

The transcript is cut into pieces of about 10 minutes. The language model turns
each piece into points, decisions and to-dos (JSON, forced by a schema), then
writes a short summary from all pieces. Code then checks the answers: a name
that nobody said and that is not on the board list, or a date nobody said,
becomes "ej angivet", and every time stamp is moved to a real transcript line.
"""

import hashlib
import json
import logging
import re
import tomllib
from collections.abc import Callable
from pathlib import Path

from moteinspelaren import diarize, downloads, meetings, paths, transcribe
from moteinspelaren.filters import normalize
from moteinspelaren.llm import LlmServer
from moteinspelaren.templates import Template
from moteinspelaren.tiers import Tier

log = logging.getLogger(__name__)

STEP = "dokument"
UNDERLAG = "underlag.json"
PIECE_S = 600
UNKNOWN = "ej angivet"
# "Talare 4 (Anna)" or "Anna (Talare 4)": the model guessed who an unnamed speaker was.
GUESSED_NAME = re.compile(
    r"\b(Talare \d+)\s*\([^)]*\)|[A-ZÅÄÖ][\w-]*(?:\s[A-ZÅÄÖ][\w-]*)?\s*\((Talare \d+)\)"
)
NO_SPEECH = {
    "i_korthet": "Inget tal hittades i inspelningen.",
    "oppna_fragor": [],
    "nasta_mote": UNKNOWN,
}
OTHER = "Övrigt"
# Filled in after the comparison in phase 5 (see docs/beslut.md).
MODEL_FOR_TIER = {
    Tier.LATT: "qwen3.5-4b",
    Tier.MELLAN: "ministral-3-8b",
    Tier.STARK: "ministral-3-8b",
}
# Words in a date that need not be said for the date to count as said.
DATE_FILLER = {"senast", "den", "på", "till", "i", "om", "innan", "före", "kl", "klockan", "e", "a"}
MONTH_ORDER = [
    "januari", "februari", "mars", "april", "maj", "juni",
    "juli", "augusti", "september", "oktober", "november", "december",
]  # fmt: skip
MONTHS = set(MONTH_ORDER)
WEEKDAYS = {"måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag", "söndag"}
_ONES = [
    "",
    "första",
    "andra",
    "tredje",
    "fjärde",
    "femte",
    "sjätte",
    "sjunde",
    "åttonde",
    "nionde",
]
_TEENS = ["tionde", "elfte", "tolfte", "trettonde", "fjortonde", "femtonde", "sextonde",
          "sjuttonde", "artonde", "nittonde"]  # fmt: skip
# "femtonde mars" and "15 mars" are the same date; whisper writes either.
DAY_WORDS = (
    {w: str(i) for i, w in enumerate(_ONES) if w}
    | {w: str(10 + i) for i, w in enumerate(_TEENS)}
    | {"tjugonde": "20", "trettionde": "30", "trettioförsta": "31"}
    | {f"tjugo{w}": str(20 + i) for i, w in enumerate(_ONES) if w}
)
HOUR_WORDS = {
    "ett": 1, "två": 2, "tre": 3, "fyra": 4, "fem": 5, "sex": 6,
    "sju": 7, "åtta": 8, "nio": 9, "tio": 10, "elva": 11, "tolv": 12,
}  # fmt: skip
CLOCK = re.compile(r"(?:\bkl(?:ockan)?\.?\s*)?\b(?P<h>\d{1,2})[:.]\d{2}\b")
SPOKEN_CLOCK = re.compile(rf"\bkl(?:ockan)?\.?\s+(?P<h>\d{{1,2}}|{'|'.join(HOUR_WORDS)})\b")
TIME = {"type": "string", "pattern": "^[0-9]{2}:[0-9]{2}:[0-9]{2}$"}
Progress = Callable[[int, int], None]  # (pieces done, pieces in all)


class SummarizeError(Exception):
    """A problem the user can fix, with a message in Swedish."""


def model_path(tier: Tier) -> Path:
    path = downloads.installed_path(MODEL_FOR_TIER[tier])
    if not path.exists():
        raise SummarizeError(
            f"Språkmodellen saknas. Kör: moteinspelaren models download --tier {tier}"
        )
    return path


# --- The transcript as the model sees it -------------------------------------


def clock(seconds: float) -> str:
    seconds = int(seconds)
    return f"{seconds // 3600:02}:{seconds % 3600 // 60:02}:{seconds % 60:02}"


def transcript_lines(data: dict) -> list[dict]:
    """Lines with their time as text and the speaker's shown name."""
    names = diarize.speakers(data)
    return [
        {
            "start_s": line["start_s"],
            "tid": clock(line["start_s"]),
            "namn": names.get(line.get("talare", ""), line.get("talare", "Okänd")),
            "text": line["text"],
        }
        for line in data["segment"]
    ]


def pieces(lines: list[dict], seconds: int = PIECE_S) -> list[list[dict]]:
    """Cut the meeting into pieces of about `seconds`, never inside a line."""
    result: list[list[dict]] = []
    for line in lines:
        if not result or line["start_s"] - result[-1][0]["start_s"] >= seconds:
            result.append([])
        result[-1].append(line)
    return result


# --- Asking the model ---------------------------------------------------------


def piece_schema(agenda: list[str]) -> dict:
    # With an agenda, every point must be one of its items, so pieces line up.
    heading = {"type": "string", "enum": [*agenda, OTHER]} if agenda else {"type": "string"}

    def obj(**props) -> dict:
        return {
            "type": "object",
            "properties": props,
            "required": list(props),
            "additionalProperties": False,
        }

    decision = obj(text={"type": "string"}, tid=TIME)
    todo = obj(vem={"type": "string"}, vad={"type": "string"}, senast={"type": "string"}, tid=TIME)
    point = obj(
        rubrik=heading,
        tid=TIME,
        diskussion={"type": "string"},
        beslut={"type": "array", "items": decision},
        att_gora={"type": "array", "items": todo},
    )
    return obj(punkter={"type": "array", "items": point})


SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "i_korthet": {"type": "string"},
        "oppna_fragor": {"type": "array", "items": {"type": "string"}},
        "nasta_mote": {"type": "string"},
    },
    "required": ["i_korthet", "oppna_fragor", "nasta_mote"],
    "additionalProperties": False,
}

RULES = """Regler:
- Skriv på enkel, vanlig svenska med korta meningar, så att en 15-åring förstår allt.
- Använd vardagliga ord, inte svåra ord eller lånord: skriv "berättelser" i stället för "anekdoter",
  "tänkt" i stället för "hypotetisk" och "bytte ämne" i stället för "avledde samtalet".
- Slang och talspråk skrivs om till vanlig svenska.
- Hitta aldrig på namn, beslut eller datum.
- Använd bara namn som står i transkriptet eller i styrelselistan.
- Ett beslut är bara något som mötet tydligt bestämde.
- Ett förslag som inte beslutades är inget beslut.
- Om ett namn eller datum inte sades, skriv "ej angivet".
- Ta bara med det som faktiskt sades. Skriv aldrig om sådant som inte togs upp.
- "Talare 1", "Talare 2" och så vidare är personer vars namn inte är kända. Gissa aldrig vem de är,
  även om ett namn nämns i samtalet."""


def piece_prompt(
    piece: list[dict], agenda: list[str], board: list[str], glossary: str, template: Template
) -> tuple[str, str]:
    agenda_rule = (
        f'Dela upp i punkter enligt dagordningen. Det som inte hör till någon punkt blir "{OTHER}".'
        if agenda
        else "Dela upp i punkter efter ämne och ge varje punkt en kort rubrik."
    )
    system = f"""Du skriver underlag till protokollet från ett svenskt styrelsemöte.
Du får en del av mötets transkript. Varje rad börjar med tid och talare.
{agenda_rule}
Ta bara med punkter som togs upp i just den här delen; resten av mötet kommer i andra delar.
För varje punkt: en kort beskrivning av diskussionen och vem som sa vad, beslut och att göra.
Att göra: "vem" är personens namn, "vad" är uppgiften och "senast" är datumet som sades.
"tid" på en punkt är tiden på raden där punkten börjar diskuteras.
"tid" på ett beslut eller en uppgift är tiden på raden där det sägs.
{RULES}
{template.notes_instructions}
Styrelselista: {", ".join(board) or "saknas"}
Ordlista (ord = betydelse): {glossary or "saknas"}"""
    user = "\n".join(f"[{line['tid']}] {line['namn']}: {line['text']}" for line in piece)
    return system, user


def summary_prompt(points: list[dict], template: Template) -> tuple[str, str]:
    system = f"""Du skriver en kort sammanfattning av ett svenskt styrelsemöte.
Du får mötets punkter med diskussion, beslut och att göra.
"i_korthet" är 3–5 meningar. "oppna_fragor" är frågor som inte avgjordes.
"nasta_mote" är tid och plats för nästa möte om det sades, annars "ej angivet".
{RULES}
{template.summary_instructions}"""
    return system, json.dumps(points, ensure_ascii=False)


# --- Checking the answers -----------------------------------------------------


def check_piece(answer: dict, piece: list[dict], known_names: list[str]) -> list[dict]:
    """Keep only names, dates and times that the meeting really had."""
    said = normalize(" ".join(line["text"] for line in piece))
    names = normalize(" ".join(known_names + [line["namn"] for line in piece]))
    times = [line["tid"] for line in piece]
    points = []
    for point in answer.get("punkter", []):
        for decision in point["beslut"]:
            decision["tid"] = nearest_time(decision["tid"], times)
        for todo in point["att_gora"]:
            todo["tid"] = nearest_time(todo["tid"], times)
            if not is_said(todo["vem"], f"{names} {said}"):
                todo["vem"] = UNKNOWN
            todo["senast"] = checked_date(todo["senast"], said)
        point["diskussion"] = _no_guessed_names(point["diskussion"])
        for item in point["beslut"] + point["att_gora"]:
            key = "text" if "text" in item else "vad"
            item[key] = _no_guessed_names(item[key])
        # When the point was discussed, so a sensitive pause can be put in the right place.
        # A point cannot start after its first decision or task.
        stamps = [x["tid"] for x in point["beslut"] + point["att_gora"]]
        start = nearest_time(point.get("tid", times[0]), times)
        point["tid"] = min([start, *stamps], key=_seconds)
        points.append(point)
    return points


def _no_guessed_names(text: str) -> str:
    return GUESSED_NAME.sub(lambda m: m[1] or m[2], text)


def is_said(phrase: str, text: str) -> bool:
    words = normalize(phrase)
    return bool(words) and words != normalize(UNKNOWN) and f" {words} " in f" {text} "


def checked_date(date: str, said: str) -> str:
    """The date as it may stand in the documents, or "ej angivet".

    "2024-05-01" becomes "1 maj": the model guesses years nobody said. A year or
    clock time that was not said ("16.00" when "klockan sex" was said) is dropped.
    Other words, such as a place, are only held back by the prompt.
    """
    text = re.sub(r"\b\d{4}-(\d{1,2})-(\d{1,2})\b", lambda m: _day_month(m[2], m[1]), date)
    text = re.sub(r"\b(\d{1,2})/(\d{1,2})\b", lambda m: _day_month(m[1], m[2]), text)
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", said))
    text = re.sub(r"\b(?:19|20)\d{2}\b", lambda m: m[0] if m[0] in years else "", text)
    hours = _said_hours(said)
    for pattern in (CLOCK, SPOKEN_CLOCK):
        text = pattern.sub(lambda m: m[0] if _hour(m["h"]) in hours else "", text)
    text = re.sub(r"\s+([,.])", r"\1", re.sub(r"\s{2,}", " ", text)).strip(" ,.")
    return text if text and is_date_said(text, said) else UNKNOWN


def _said_hours(said: str) -> set[int]:
    words = normalize(said).split()
    hours = {_hour(b) for a, b in zip(words, words[1:], strict=False) if a in ("klockan", "kl")}
    return {h + d for h in hours if h is not None for d in (0, 12, -12)}


def _hour(word: str) -> int | None:
    return int(word) if word.isdigit() else HOUR_WORDS.get(word.lower())


def is_date_said(date: str, said: str) -> bool:
    """A date counts as said when its day and month (or weekday) were said together.

    Without a day, month or weekday (e.g. "till nästa möte") every word must have been said.
    """
    if normalize(date) == normalize(UNKNOWN):
        return False
    words, spoken = _date_words(date), _date_words(said)
    joined = f" {' '.join(spoken)} "
    keys = [
        f"{w} {words[i + 1]}"
        if w.isdigit() and i + 1 < len(words) and words[i + 1] in MONTHS
        else w
        for i, w in enumerate(words)
        if w in MONTHS | WEEKDAYS or (w.isdigit() and i + 1 < len(words) and words[i + 1] in MONTHS)
    ]
    keys = [k for k in keys if not (k in MONTHS and any(x.endswith(f" {k}") for x in keys))]
    if keys:
        return all(f" {k} " in joined for k in keys)
    return bool(words) and set(words) <= set(spoken)


def _date_words(text: str) -> list[str]:
    # "2027-05-01" and "1/5" mean "1 maj"; models like to write dates that way.
    text = re.sub(r"\b\d{4}-(\d{1,2})-(\d{1,2})\b", lambda m: _day_month(m[2], m[1]), text)
    text = re.sub(r"\b(\d{1,2})/(\d{1,2})\b", lambda m: _day_month(m[1], m[2]), text)
    words = [DAY_WORDS.get(w, w) for w in normalize(text).split()]
    return [w for w in words if w not in DATE_FILLER]


def _day_month(day: str, month: str) -> str:
    number = int(month)
    return f"{int(day)} {MONTH_ORDER[number - 1]}" if 1 <= number <= 12 else f"{day}/{month}"


def nearest_time(time: str, times: list[str]) -> str:
    """The line time closest to what the model wrote; models misread times a little."""
    if time in times:
        return time
    wanted = _seconds(time)
    if wanted is None:
        return times[0]
    return min(times, key=lambda t: abs(_seconds(t) - wanted))


def _seconds(time: str) -> int | None:
    match = re.fullmatch(r"(\d{2}):(\d{2}):(\d{2})", time)
    if not match:
        return None
    hours, minutes, seconds = (int(x) for x in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def merge_points(points: list[dict]) -> list[dict]:
    """Points with the same heading become one, in the place of the first.

    A topic can run over the border between two pieces, or come back later.
    """
    merged: dict[str, dict] = {}
    for point in points:
        key = normalize(point["rubrik"])
        if key not in merged:
            merged[key] = dict(
                point, beslut=list(point["beslut"]), att_gora=list(point["att_gora"])
            )
            continue
        first = merged[key]
        first["tid"] = min(first["tid"], point["tid"], key=_seconds)
        first["diskussion"] = f"{first['diskussion']} {point['diskussion']}".strip()
        first["beslut"] += point["beslut"]
        first["att_gora"] += point["att_gora"]
    return list(merged.values())


# --- The whole step -----------------------------------------------------------


def summarize_meeting(
    folder: Path,
    tier: Tier,
    gpu: bool,
    template: Template,
    progress: Progress = lambda done, total: None,
    server=LlmServer,
) -> dict:
    """Write underlag.json. Pieces already done for this template and model are kept,
    so an interrupted run goes on where it stopped."""
    meta = meetings.read_meta(folder)
    if meta.get("status") == "spelar in":
        raise SummarizeError("Mötet spelas in just nu. Stoppa inspelningen först.")
    try:
        data = transcribe.read_transcript(folder)
    except transcribe.TranscribeError as error:
        raise SummarizeError(str(error)) from None
    lines = transcript_lines(data)
    if not lines:
        # Nothing was said: the meeting is done, so the audio can go (George, 2026-12-20).
        underlag = {"nyckel": "", "bitar": [], "punkter": [], "sammanfattning": NO_SPEECH}
        _save(folder, underlag)
        return underlag
    model = model_path(tier)
    board, glossary, agenda = word_lists(folder)
    # Pieces are only reused when nothing that goes into the model has changed: the
    # transcript, the instructions (rules, lists, template), the schema and the model.
    instructions, _ = piece_prompt([], agenda, board, glossary, template)
    key = hashlib.sha256(
        json.dumps([lines, instructions, piece_schema(agenda), MODEL_FOR_TIER[tier]]).encode()
    ).hexdigest()
    underlag = _resume(folder, key)
    meetings.set_step(folder, STEP, "pågår")
    try:
        parts = pieces(lines)
        with server(model, gpu) as llm:
            for number, piece in enumerate(parts):
                progress(number, len(parts))
                if number < len(underlag["bitar"]):
                    continue
                system, user = piece_prompt(piece, agenda, board, glossary, template)
                answer = llm.ask(system, user, piece_schema(agenda))
                underlag["bitar"].append(check_piece(answer, piece, board))
                _save(folder, underlag)
            points = merge_points([p for bit in underlag["bitar"] for p in bit])
            system, user = summary_prompt(points, template)
            summary = llm.ask(system, user, SUMMARY_SCHEMA)
        said = normalize(" ".join(line["text"] for line in lines))
        summary["nasta_mote"] = checked_date(summary["nasta_mote"], said)
        summary["i_korthet"] = _no_guessed_names(summary["i_korthet"])
        summary["oppna_fragor"] = [_no_guessed_names(q) for q in summary["oppna_fragor"]]
        underlag |= {"punkter": points, "sammanfattning": summary}
        _save(folder, underlag)
        progress(len(parts), len(parts))
    except BaseException:
        meetings.set_step(folder, STEP, "misslyckades")
        raise
    return underlag


def word_lists(folder: Path) -> tuple[list[str], str, list[str]]:
    """Board names, glossary text and the agenda written before the meeting."""
    root = paths.data_dir()
    board = diarize.board_names(root)
    glossary_file = root / "ordlista.txt"
    glossary = (
        "; ".join(
            line.strip()
            for line in glossary_file.read_text("utf-8-sig").splitlines()
            if line.strip()
        )
        if glossary_file.exists()
        else ""
    )
    agenda_file = folder / "dagordning.txt"
    agenda = (
        [
            line.strip(" -•\t")
            for line in agenda_file.read_text("utf-8-sig").splitlines()
            if line.strip()
        ]
        if agenda_file.exists()
        else []
    )
    return board, glossary, agenda


def organisation() -> str:
    path = paths.data_dir() / "installningar.toml"
    if path.exists():
        try:
            return tomllib.loads(path.read_text("utf-8-sig")).get("organisation") or "Föreningen"
        except tomllib.TOMLDecodeError:
            log.warning("installningar.toml could not be read")
    return "Föreningen"


def read_underlag(folder: Path) -> dict | None:
    path = folder / UNDERLAG
    return json.loads(path.read_text("utf-8")) if path.exists() else None


def _resume(folder: Path, key: str) -> dict:
    old = read_underlag(folder)
    if old and old.get("nyckel") == key:
        old.pop("punkter", None), old.pop("sammanfattning", None)
        return old
    return {"nyckel": key, "bitar": []}


def _save(folder: Path, underlag: dict) -> None:
    temp = folder / (UNDERLAG + ".tmp")
    temp.write_text(json.dumps(underlag, ensure_ascii=False, indent=1), "utf-8")
    temp.replace(folder / UNDERLAG)
