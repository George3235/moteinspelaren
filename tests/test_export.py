import pytest
from docx import Document

from moteinspelaren import export, meetings, templates

NOTES = """# Styrelsemöte – 2026-12-20
Deltagare: Anna · Längd: 7 min
> AI-genererat utkast – granska innan justering.

## §1 Öppnande
Beslut: Anna valdes. [00:00:09]
Beslut: Bertil valdes. [00:00:18]

| Vem | Vad | Senast |
| --- | --- | --- |
| Anna | Boka buss. | 1 maj |

- Om bidrag.
- Om tält.

Mötesordförande ____________  Sekreterare ____________

---
## Transkript
[00:00:00] Talare 1: Hej.
"""


@pytest.fixture
def meeting():
    folder = meetings.new_meeting("samtal")
    (folder / templates.NOTES).write_text(NOTES, "utf-8")
    return folder


def test_markdown_keeps_each_line_its_own_paragraph_but_lists_and_tables_together():
    text = export.markdown(NOTES)
    assert "Beslut: Anna valdes. [00:00:09]\n\nBeslut: Bertil valdes." in text
    assert "| Vem | Vad | Senast |\n| --- | --- | --- |\n| Anna |" in text
    assert "- Om bidrag.\n- Om tält." in text
    assert "\n\n\n" not in text


def test_docx_has_headings_list_table_and_signatures(meeting, tmp_path):
    path = tmp_path / "a.docx"
    export.write_docx(NOTES, path)
    doc = Document(str(path))
    texts = [p.text for p in doc.paragraphs]
    styles = {p.text: p.style.name for p in doc.paragraphs}
    assert styles["§1 Öppnande"] == "Heading 2"
    assert styles["Om bidrag."] == "List Bullet"
    assert any("Mötesordförande ____" in t for t in texts)
    assert "[00:00:00] Talare 1: Hej." in texts  # the notes carry their transcript
    table = doc.tables[0]
    assert [c.text for c in table.rows[1].cells] == ["Anna", "Boka buss.", "1 maj"]
    assert len(table.rows) == 2  # the --- row is not a row


def test_document_and_file_name(meeting):
    assert export.document(meeting, "anteckningar") == NOTES
    assert export.file_name(meeting, "sammanfattning", "pdf").startswith("Sammanfattning 20")
    with pytest.raises(export.ExportError):
        export.document(meeting, "sammanfattning")  # not written
    with pytest.raises(export.ExportError):
        export.document(meeting, "ljud")
