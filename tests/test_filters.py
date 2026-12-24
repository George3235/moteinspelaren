from moteinspelaren.filters import drop_echo, drop_hallucinations, normalize
from moteinspelaren.transcribe import Segment


def seg(start, text, track="mic"):
    return Segment(start, start + 2, track, text)


def test_normalize_ignores_case_and_punctuation():
    assert normalize("  Tack för att NI tittade! ") == "tack för att ni tittade"


def test_known_inventions_and_credits_are_dropped():
    segments = [
        seg(0, "Tack för att ni tittade."),
        seg(3, "Undertexter från Amara.org-gemenskapen"),
        seg(6, "[MUSIK]"),
        seg(9, "Vi beslutar att köpa en ny grill."),
    ]
    assert [s.text for s in drop_hallucinations(segments)] == ["Vi beslutar att köpa en ny grill."]


def test_real_talk_mentioning_subtitles_in_a_long_line_is_kept():
    text = "Vi borde lägga till undertexter på alla filmer vi lägger upp på kanalen i höst och vår"
    assert drop_hallucinations([seg(0, text)]) == [seg(0, text)]


def test_echo_on_the_mic_is_dropped_but_not_the_computer_sound():
    segments = [
        seg(10.0, "Vi ses på fredag klockan sex.", "system"),
        seg(10.4, "vi ses på fredag klockan sex", "mic"),  # the mic heard the speakers
        seg(30.0, "Vi ses på fredag klockan sex.", "mic"),  # said again later: real
        seg(11.0, "Okej, det låter bra.", "mic"),
    ]
    kept = drop_echo(segments)
    assert [(s.start_s, s.track) for s in kept] == [(10.0, "system"), (30.0, "mic"), (11.0, "mic")]


def test_lines_with_names_or_sounds_inside_are_kept():
    lines = [
        "Tamara har ordet",
        "Vi behöver textning på mötet",
        "(skratt) ja, det tar vi (skratt)",
        "Musik.",
    ]
    assert [s.text for s in drop_hallucinations([seg(i, t) for i, t in enumerate(lines)])] == lines
