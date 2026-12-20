import pytest

from moteinspelaren import paths, templates


def underlag():
    point = {
        "rubrik": "Läger",
        "tid": "00:05:00",
        "diskussion": "Anna föreslog en grill.",
        "beslut": [{"text": "En grill köps.", "tid": "00:05:10"}],
        "att_gora": [
            {"vem": "Bertil", "vad": "Köpa grill", "senast": "15 mars", "tid": "00:05:20"}
        ],
    }
    summary = {"i_korthet": "Grill köps.", "oppna_fragor": [], "nasta_mote": "ej angivet"}
    return {"punkter": [point], "sammanfattning": summary}


def test_standard_template_gives_both_documents_with_the_ai_label():
    fields = {
        "organisation": "Scouterna",
        "datum": "2026-12-20",
        "deltagare": "Anna",
        "franvarande": "ej angivet",
        "langd": "20 min",
    }
    lines = [{"tid": "00:05:10", "namn": "Anna", "text": "Vi köper en grill."}]
    notes, summary = templates.render(templates.load(), underlag(), fields, lines, [])
    for text in (notes, summary):
        assert "AI-genererat utkast – granska innan justering" in text
        assert "{" not in text
    assert "## §1 Läger" in notes and "Beslut: En grill köps. [00:05:10]" in notes
    assert "[00:05:10] Anna: Vi köper en grill." in notes
    assert "| Bertil | Köpa grill | 15 mars |" in summary
    assert "- Inga." in summary


def test_a_sensitive_pause_gets_its_own_section_in_time_order():
    pauses = [{"start_s": 100, "kanslig": True}, {"start_s": 200, "kanslig": False}]
    notes, _ = templates.render(templates.load(), underlag(), {}, [], pauses)
    assert notes.index("## §1 [Punkten fördes utan inspelning]") < notes.index("## §2 Läger")
    assert notes.count("utan inspelning") == 1


def test_own_templates_load_and_bad_names_are_refused():
    folder = paths.data_dir() / "mallar"
    folder.mkdir(parents=True)
    (folder / "kort.toml").write_text(
        '[anteckningar]\ntext = "A {datum}"\n[sammanfattning]\ntext = "S {i_korthet} {okänt}"\n',
        "utf-8",
    )
    notes, summary = templates.render(templates.load("kort"), underlag(), {"datum": "d"}, [], [])
    label = f"> {templates.DRAFT_LABEL}\n\n"  # added when an own template leaves it out
    assert (notes, summary) == (label + "A d", label + "S Grill köps. {okänt}")
    for bad in ("..", "../kort", "saknas"):
        with pytest.raises(templates.TemplateError):
            templates.load(bad)


def test_a_kept_summary_may_not_hold_what_was_said():
    folder = paths.data_dir() / "mallar"
    folder.mkdir(parents=True)
    (folder / "lacka.toml").write_text(
        '[anteckningar]\ntext = "A"\n[sammanfattning]\ntext = "S {transkript}"\n', "utf-8"
    )
    with pytest.raises(templates.TemplateError, match="sparas"):
        templates.load("lacka")


def test_model_text_is_not_filled_in_a_second_time():
    data = underlag()
    data["sammanfattning"]["i_korthet"] = "Se {transkript}"
    lines = [{"tid": "00:05:10", "namn": "Anna", "text": "Hemligt."}]
    _, summary = templates.render(templates.load(), data, {}, lines, [])
    assert "Se {transkript}" in summary and "Hemligt" not in summary
