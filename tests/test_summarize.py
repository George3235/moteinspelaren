from moteinspelaren import summarize
from moteinspelaren.filters import normalize
from moteinspelaren.summarize import (
    check_piece,
    checked_date,
    is_date_said,
    merge_points,
    nearest_time,
    piece_schema,
    pieces,
)


def line(start, text, name="Anna Ek"):
    return {"start_s": start, "tid": summarize.clock(start), "namn": name, "text": text}


def point(rubrik, beslut=(), att_gora=(), tid="00:00:00"):
    return {
        "rubrik": rubrik,
        "tid": tid,
        "diskussion": "d",
        "beslut": list(beslut),
        "att_gora": list(att_gora),
    }


def test_pieces_are_about_ten_minutes_and_never_split_a_line():
    lines = [line(s, "x") for s in (0, 300, 599, 600, 1300)]
    assert [[x["start_s"] for x in p] for p in pieces(lines)] == [[0, 300, 599], [600], [1300]]


def test_invented_names_and_dates_become_unknown():
    piece = [line(70, "Bertil fixar grillen senast 15 mars."), line(80, "Bra.", "Talare 2")]
    todos = [
        {"vem": "Bertil", "vad": "grill", "senast": "senast den 15 mars", "tid": "00:01:10"},
        {"vem": "Kalle Anka", "vad": "tält", "senast": "1 april", "tid": "00:01:20"},
        {"vem": "Åsa", "vad": "mat", "senast": "ej angivet", "tid": "00:01:20"},
    ]
    checked = check_piece({"punkter": [point("Läger", att_gora=todos)]}, piece, ["Åsa Öberg"])
    result = [(t["vem"], t["senast"]) for t in checked[0]["att_gora"]]
    assert result == [
        ("Bertil", "senast den 15 mars"),
        ("ej angivet", "ej angivet"),
        ("Åsa", "ej angivet"),
    ]


def test_every_time_lands_on_a_real_line():
    times = ["00:01:10", "00:01:20", "00:05:00"]
    assert nearest_time("20:01:10", times) == "00:05:00"  # hours misread: still a real line
    assert nearest_time("00:01:18", times) == "00:01:20"
    assert nearest_time("strax efter", times) == "00:01:10"


def test_a_point_starts_where_the_model_says_but_never_after_its_first_decision():
    piece = [line(60, "a"), line(120, "b"), line(180, "c")]
    decided = [{"text": "x", "tid": "00:02:00"}]
    answer = {
        "punkter": [
            point("Sent", tid="00:03:00"),
            point("Tidigt", tid="00:01:05"),  # snapped to a real line
            point("Beslut", beslut=decided, tid="00:03:00"),
        ]
    }
    times = [p["tid"] for p in check_piece(answer, piece, [])]
    assert times == ["00:03:00", "00:01:00", "00:02:00"]


def test_dates_count_only_when_said():
    said = normalize("Vi ses på fredag den 15 mars klockan 18. Bussen tar 16 platser.")
    assert is_date_said("fredag 15 mars", said)
    assert is_date_said("15 mars kl. 18:00", said)
    assert not is_date_said("16 mars", said)  # 16 was said, but not as a date
    assert not is_date_said("ej angivet", said)


def test_spoken_ordinals_match_digits():
    said = normalize("Jag köper den senast femtonde mars, och tjugoförsta april bokar vi.")
    assert is_date_said("15 mars", said) and is_date_said("21 april", said)
    assert is_date_said("15:e mars", said)
    assert not is_date_said("1 maj", said)
    assert is_date_said("2027-03-15", said) and is_date_said("15/3", said)
    assert not is_date_said("2027-03-16", said)


def test_a_deadline_without_a_date_needs_all_its_words_said():
    said = normalize("Ta fram offerten till nästa möte.")
    assert is_date_said("till nästa möte", said)
    assert not is_date_said("innan sommaren", said)


def test_the_same_topic_over_a_piece_border_becomes_one_point():
    points = [
        point("Läger", beslut=[1], tid="00:05:00"),
        point("Ekonomi"),
        point("läger!", beslut=[2], tid="00:01:00"),
    ]
    merged = merge_points(points)
    assert [(p["rubrik"], p["beslut"]) for p in merged] == [("Läger", [1, 2]), ("Ekonomi", [])]
    assert merged[0]["tid"] == "00:01:00"  # where the topic first came up
    assert points[0]["beslut"] == [1]  # the model's answer is not changed in place


def test_with_an_agenda_headings_must_come_from_it():
    heading = piece_schema(["Budget", "Läger"])["properties"]["punkter"]["items"]["properties"]
    assert heading["rubrik"]["enum"] == ["Budget", "Läger", "Övrigt"]


def test_dates_are_shown_as_said_without_guessed_years_or_hours():
    said = normalize("Vi ses tolfte mars klockan sex. Grillen köps senast femtonde mars.")
    assert checked_date("2024-03-15", said) == "15 mars"
    assert checked_date("12 mars klockan 18:00 i föreningslokalen", said) == (
        "12 mars klockan 18:00 i föreningslokalen"
    )
    assert checked_date("12 mars kl. 16.00", said) == "12 mars"
    assert checked_date("13 mars", said) == "ej angivet"
    assert checked_date("15 mars 2027", said) == "15 mars"


def test_the_model_may_not_guess_who_an_unnamed_speaker_is():
    piece = [{"tid": "00:01:00", "namn": "George", "text": "Vilka är du Anna?"}]
    point = {
        "rubrik": "Discord",
        "diskussion": "Talare 4 (Anna) svarade. Anna (Talare 4) har behörighet.",
        "beslut": [],
        "att_gora": [
            {"vem": "George", "vad": "Prata med Talare 4 (Anna).", "senast": "", "tid": "00:01:00"}
        ],
    }
    [checked] = check_piece({"punkter": [point]}, piece, [])
    assert checked["diskussion"] == "Talare 4 svarade. Talare 4 har behörighet."
    assert checked["att_gora"][0]["vad"] == "Prata med Talare 4."
