import pytest

from moteinspelaren import association, diarize, paths, summarize


def test_empty_at_first():
    assert association.read() == {"organisation": "", "kontakt": "", "styrelse": [], "ordlista": ""}


def test_save_and_read_back_in_the_formats_the_language_model_uses():
    association.save(
        {
            "organisation": '  Unga "Örnar"  ',
            "styrelse": [
                {"namn": " Anna  Ek ", "roll": "ordförande"},
                {"namn": "Bertil", "roll": ""},
                {"namn": "", "roll": "tom rad"},
            ],
            "ordlista": "käka = äta  \r\n\r\nBUS = Barn- och ungdomssektionen",
        }
    )
    data = association.read()
    assert data["organisation"] == 'Unga "Örnar"'
    assert data["styrelse"] == [
        {"namn": "Anna Ek", "roll": "ordförande"},
        {"namn": "Bertil", "roll": ""},
    ]
    assert summarize.organisation() == 'Unga "Örnar"'
    assert diarize.board_names(paths.data_dir()) == ["Anna Ek", "Bertil"]
    board, glossary, _ = summarize.word_lists(paths.data_dir())
    assert glossary == "käka = äta; BUS = Barn- och ungdomssektionen"


def test_old_board_files_with_equals_still_read():
    paths.data_dir().mkdir(parents=True, exist_ok=True)
    (paths.data_dir() / association.BOARD).write_text("Anna Ek = kassör\n", "utf-8")
    assert association.board() == [{"namn": "Anna Ek", "roll": "kassör"}]


@pytest.mark.parametrize(
    "members",
    [
        [{"namn": "Ek, Anna", "roll": ""}],
        [{"namn": "Anna", "roll": ""}, {"namn": "anna", "roll": "kassör"}],
        [{"namn": "A" * 81, "roll": ""}],
    ],
)
def test_bad_board_changes_nothing(members):
    association.save({"organisation": "Före", "styrelse": [], "ordlista": ""})
    with pytest.raises(association.AssociationError):
        association.save({"organisation": "Efter", "styrelse": members, "ordlista": ""})
    assert association.read()["organisation"] == "Före"


def test_control_characters_never_break_the_settings_file():
    association.save({"organisation": "Unga\x7f Örnar\x00", "kontakt": "a\tb", "styrelse": []})
    assert association.read()["organisation"] == "Unga Örnar"
    assert association.read()["kontakt"] == "a b"


def test_duplicate_message_has_no_name():
    with pytest.raises(association.AssociationError) as error:
        association.save({"styrelse": [{"namn": "Anna Ek"}, {"namn": "anna ek"}]})
    assert "Anna" not in str(error.value)
