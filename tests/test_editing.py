from datetime import datetime

import pytest

from moteinspelaren import editing, meetings, paths, templates, transcribe

NOTES = (
    "> AI-genererat utkast – granska innan justering.\n\n# Styrelsemöte\n\n## §1 Läger\n"
    "Diskussion: Anna sa något känsligt.\n"
    "\n---\n## Transkript\n\n"
    "[00:00:01] Anna: Hej allihopa\n"
    "[00:00:05] Anna: Det här är känsligt\n"
    "[00:00:09] Bertil: Vi går vidare\n"
)


@pytest.fixture
def meeting():
    folder = meetings.new_meeting("fysiskt")
    segments = [
        {"start_s": 1, "slut_s": 2, "spar": "mic", "text": "Hej allihopa", "talare": "Talare 1"},
        {
            "start_s": 5,
            "slut_s": 6,
            "spar": "mic",
            "text": "Det här är känsligt",
            "talare": "Talare 1",
        },
        {"start_s": 9, "slut_s": 10, "spar": "mic", "text": "Vi går vidare", "talare": "Talare 2"},
    ]
    names = {"Talare 1": "Anna", "Talare 2": "Bertil"}
    transcribe.write_transcript(folder, {"modell": "t", "segment": segments, "namn": names})
    (folder / templates.NOTES).write_text(NOTES, "utf-8")
    (folder / templates.SUMMARY).write_text(
        "> AI-genererat utkast – granska innan justering.\n\nKort.\n", "utf-8"
    )
    return folder


def test_notes_are_edited_without_their_transcript(meeting):
    text = editing.editable(meeting, "anteckningar")
    assert "## Transkript" not in text and "## §1 Läger" in text
    editing.save_document(
        meeting, "anteckningar", text.replace("Anna sa något känsligt.", "Rättat.\r\n")
    )
    saved = (meeting / templates.NOTES).read_text("utf-8")
    assert "Rättat." in saved and "känsligt." not in saved.split("## Transkript")[0]
    assert saved.endswith("[00:00:09] Bertil: Vi går vidare\n")  # transcript kept
    assert meetings.read_meta(meeting)["redigerad"] == ["anteckningar"]


def test_the_draft_label_cannot_be_removed(meeting):
    editing.save_document(meeting, "sammanfattning", "Bara min text")
    assert (meeting / templates.SUMMARY).read_text("utf-8").startswith(f"> {templates.DRAFT_LABEL}")


def test_deleted_lines_go_from_transcript_and_notes_and_are_logged(meeting):
    count = editing.delete_lines(
        meeting, [{"index": 1, "text": "Det här är känsligt"}], datetime(2027, 1, 2, 10, 0)
    )
    assert count == 1
    texts = [s["text"] for s in transcribe.read_transcript(meeting)["segment"]]
    assert texts == ["Hej allihopa", "Vi går vidare"]
    notes = (meeting / templates.NOTES).read_text("utf-8")
    assert "Det här är känsligt" not in notes and "Vi går vidare" in notes
    log = (paths.data_dir() / "loggar" / "radering.log").read_text("utf-8")
    assert log == f"2027-01-02 10:00 {meeting.name}: transkriptrader\n"  # never the text


def test_a_stale_window_deletes_nothing(meeting):
    with pytest.raises(editing.EditError):
        editing.delete_lines(meeting, [{"index": 1, "text": "Hej allihopa"}])
    with pytest.raises(editing.EditError):
        editing.delete_lines(meeting, [{"index": 7, "text": "x"}])
    assert len(transcribe.read_transcript(meeting)["segment"]) == 3
