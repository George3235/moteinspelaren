import pytest

from moteinspelaren import templates

PARTS = {
    "anteckningar": {"text": "# {datum}\n{punkter}\n", "instruktioner": "Skriv kort."},
    "sammanfattning": {"text": "# Kort\n{beslut}\n", "instruktioner": ""},
}


def test_the_standard_template_is_listed_first_and_cannot_be_changed_or_deleted():
    assert templates.listed() == [{"id": templates.STANDARD, "namn": "Styrelsemöte", "egen": False}]
    with pytest.raises(templates.TemplateError):
        templates.save(templates.STANDARD, PARTS | {"namn": "X"})
    with pytest.raises(templates.TemplateError):
        templates.delete(templates.STANDARD)


def test_a_copy_can_be_edited_and_used():
    copy_id = templates.copy(templates.STANDARD)
    assert templates.source(copy_id)["namn"] == "Kopia av Styrelsemöte"
    tricky = 'Citat "så här" och \\ och """ tre'
    templates.save(copy_id, PARTS | {"namn": "Årsmöte"})
    templates.save(copy_id, {**PARTS, "namn": "Årsmöte", "anteckningar": {"text": tricky}})
    loaded = templates.load(copy_id)
    assert loaded.notes_text == tricky
    assert [t["namn"] for t in templates.listed()] == ["Styrelsemöte", "Årsmöte"]


def test_new_templates_get_a_safe_unique_file_name():
    first = templates.save(None, PARTS | {"namn": 'Möte: "extra"?'})
    second = templates.save(None, PARTS | {"namn": 'Möte: "extra"?'})
    assert first == "Möte extra" and second == "Möte extra 2"
    assert templates.save(None, PARTS | {"namn": "styrelsemote"}) != templates.STANDARD


def test_the_summary_may_not_keep_what_was_said():
    bad = {**PARTS, "sammanfattning": {"text": "{transkript}"}}
    with pytest.raises(templates.TemplateError, match="transkript"):
        templates.save(None, bad | {"namn": "Fel"})
    with pytest.raises(templates.TemplateError):
        templates.save(None, PARTS | {"namn": "  "})
    assert len(templates.listed()) == 1  # nothing was written


def test_export_import_and_delete(tmp_path):
    shared = tmp_path / "mall.toml"
    templates.export_to(templates.STANDARD, shared)
    imported = templates.import_from(shared)
    assert templates.source(imported)["namn"] == "Styrelsemöte"
    assert imported != templates.STANDARD
    templates.delete(imported)
    assert len(templates.listed()) == 1

    (tmp_path / "trasig.toml").write_text("inte toml [", "utf-8")
    with pytest.raises(templates.TemplateError):
        templates.import_from(tmp_path / "trasig.toml")

    templates.own_dir().mkdir(parents=True, exist_ok=True)
    (templates.own_dir() / "trasig.toml").write_text("inte toml [", "utf-8")
    assert templates.listed()[1] == {"id": "trasig", "namn": "trasig", "egen": True, "trasig": True}
    templates.delete("trasig")  # a broken file can still be removed
    assert len(templates.listed()) == 1


def test_a_path_is_never_a_template_id():
    with pytest.raises(templates.TemplateError):
        templates.save("..\\..\\x", PARTS | {"namn": "X"})
    with pytest.raises(templates.TemplateError):
        templates.delete("../x")
