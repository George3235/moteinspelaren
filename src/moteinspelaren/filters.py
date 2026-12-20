"""Remove transcript lines that were never said.

Whisper sometimes invents text it saw in its training data (subtitle credits,
"thanks for watching"). And with speakers instead of
headphones the microphone hears the others too, so their words appear twice.
"""

import re
from difflib import SequenceMatcher

# Whole lines that KB-Whisper is known to invent, written in normalized form.
KNOWN_INVENTIONS = {
    "tack för att ni tittade",
    "tack för att du tittade",
    "tack för att ni lyssnade",
    "tack för att du lyssnade",
    "tack för att ni har tittat",
    "prenumerera",
    "glöm inte att prenumerera",
}
# Subtitle credits from the training data, e.g. "Undertexter från Amara.org-gemenskapen".
CREDIT_PATTERNS = (r"\bamara\b", r"\bundertexter från\b", r"\bsvensktextning\b", r"\bmedietext\b")
CREDIT_MAX_WORDS = 12
ECHO_WINDOW_S = 2.0
ECHO_SIMILARITY = 0.8
ECHO_MIN_WORDS = 3  # "Ja." or "Okej." on both tracks is usually two people agreeing


def normalize(text: str) -> str:
    """Lowercase words only, so punctuation and spacing don't matter."""
    return " ".join(re.findall(r"\w+", text.lower()))


def drop_hallucinations(segments: list) -> list:
    return [s for s in segments if not _is_invented(s.text)]


def _is_invented(raw: str) -> bool:
    text = normalize(raw)
    words = text.split()
    is_credit = len(words) <= CREDIT_MAX_WORDS and any(re.search(p, text) for p in CREDIT_PATTERNS)
    is_sound = re.fullmatch(r"\s*[\[(][^\[\]()]*[\])]\s*", raw) is not None  # "[MUSIK]"
    return not text or text in KNOWN_INVENTIONS or is_credit or is_sound


def drop_echo(segments: list) -> list:
    """Drop mic lines that repeat a computer-sound line ending within ±2 s."""
    system = [s for s in segments if s.track == "system"]
    return [
        s for s in segments if s.track != "mic" or not any(_is_echo(s, other) for other in system)
    ]


def _is_echo(mic, system) -> bool:
    # End times, because whisper's start times can be off after a long silence.
    if abs(mic.end_s - system.end_s) > ECHO_WINDOW_S:
        return False
    if len(normalize(mic.text).split()) < ECHO_MIN_WORDS:
        return False
    return (
        SequenceMatcher(None, normalize(mic.text), normalize(system.text)).ratio()
        >= ECHO_SIMILARITY
    )
