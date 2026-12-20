import wave

import numpy as np
import pytest

from moteinspelaren import diarize, meetings, paths, transcribe
from moteinspelaren.diarize import Turn, label_lines


def line(start, end, track="mic", text="hej"):
    return {"start_s": start, "slut_s": end, "spar": track, "text": text}


def make_meeting(mode, lines):
    folder = meetings.new_meeting(mode)
    for name in ("mic.wav", "system.wav"):
        (folder / name).write_bytes(b"")
    meetings.write_meta(folder, meetings.read_meta(folder) | {"status": "inspelad"})
    transcribe.write_transcript(folder, {"modell": "test", "segment": lines})
    return folder


def test_each_line_gets_the_voice_heard_most():
    turns = {"mic": [Turn(0, 4, 0), Turn(4, 10, 1)]}
    lines = [line(0, 3), line(3, 9), line(10.5, 12)]  # the last overlaps nothing: nearest
    labelled = label_lines(lines, turns, "fysiskt")
    assert [x["talare"] for x in labelled] == ["Talare 1", "Talare 2", "Talare 2"]


def test_a_single_voice_on_the_mic_in_a_call_is_you():
    turns = {"mic": [Turn(0, 5, 0)], "system": [Turn(0, 5, 0), Turn(5, 9, 1)]}
    lines = [line(0, 2, "system"), line(1, 3, "mic"), line(6, 8, "system")]
    labelled = label_lines(lines, turns, "samtal")
    assert [x["talare"] for x in labelled] == ["Talare 1", "Du", "Talare 2"]


def test_several_voices_on_the_mic_are_numbered_also_in_a_call():
    turns = {"mic": [Turn(0, 2, 0), Turn(2, 4, 1)]}
    labelled = label_lines([line(0, 2), line(2, 4)], turns, "samtal")
    assert [x["talare"] for x in labelled] == ["Talare 1", "Talare 2"]


def test_a_physical_meeting_never_says_you():
    labelled = label_lines([line(0, 2)], {"mic": [Turn(0, 2, 0)]}, "fysiskt")
    assert labelled[0]["talare"] == "Talare 1"


def test_diarize_meeting_saves_speakers_and_the_step():
    folder = make_meeting("samtal", [line(0, 2, "mic"), line(3, 5, "system")])
    calls = []

    def fake_find(wav, count, progress):
        calls.append((wav.name, count))
        progress(100)
        return [Turn(0, 6, 0)]

    diarize.diarize_meeting(folder, num_speakers=3, find=fake_find)
    data = transcribe.read_transcript(folder)
    assert [x["talare"] for x in data["segment"]] == ["Du", "Talare 1"]
    assert data["namn"] == {}
    assert calls == [("mic.wav", None), ("system.wav", 2)]  # the mic counts its own voices
    assert meetings.read_meta(folder)["steg"]["talare"] == "klar"


def test_failure_keeps_audio_and_marks_the_step():
    folder = make_meeting("fysiskt", [line(0, 2)])

    def broken(wav, count, progress):
        raise RuntimeError("onnx")

    with pytest.raises(RuntimeError):
        diarize.diarize_meeting(folder, find=broken)
    assert (folder / "mic.wav").exists()
    assert meetings.read_meta(folder)["steg"]["talare"] == "misslyckades"


def test_without_a_transcript_the_user_is_told_to_transcribe():
    folder = meetings.new_meeting("fysiskt")
    meetings.write_meta(folder, meetings.read_meta(folder) | {"status": "inspelad"})
    with pytest.raises(diarize.DiarizeError, match="transcribe"):
        diarize.diarize_meeting(folder, find=lambda *a: [])


def test_rename_by_label_or_current_name_keeps_the_label():
    folder = make_meeting("fysiskt", [line(0, 2) | {"talare": "Talare 1"}])
    diarize.rename(folder, "Talare 1", "Anna Ek")
    diarize.rename(folder, "Anna Ek", " Anna Ekström ")
    data = transcribe.read_transcript(folder)
    assert data["namn"] == {"Talare 1": "Anna Ekström"}
    assert data["segment"][0]["talare"] == "Talare 1"
    assert diarize.speakers(data) == {"Talare 1": "Anna Ekström"}


def test_rename_of_an_unknown_speaker_names_nobody_in_the_error():
    folder = make_meeting("fysiskt", [line(0, 2) | {"talare": "Talare 1"}])
    with pytest.raises(diarize.DiarizeError) as error:
        diarize.rename(folder, "Bertil", "Anna")
    assert "Bertil" not in str(error.value) and "Anna" not in str(error.value)


def test_board_names_are_suggestions():
    (paths.data_dir()).mkdir(parents=True, exist_ok=True)
    (paths.data_dir() / "styrelse.txt").write_text(
        "\ufeffAnna Ek, kassör\n\nBertil = ordf\n", "utf-8"
    )
    assert diarize.board_names(paths.data_dir()) == ["Anna Ek", "Bertil"]


def test_read_wav_gives_floats(tmp_path):
    path = tmp_path / "a.wav"
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1), out.setsampwidth(2), out.setframerate(16000)
        out.writeframes(np.array([0, 16384, -32768], np.int16).tobytes())
    assert diarize.read_wav(path).tolist() == [0.0, 0.5, -1.0]


def test_a_new_diarization_forgets_old_names():
    folder = make_meeting("fysiskt", [line(0, 2) | {"talare": "Talare 1"}])
    diarize.rename(folder, "Talare 1", "Anna Ek")
    diarize.diarize_meeting(folder, find=lambda wav, count, progress: [Turn(0, 2, 0)])
    assert transcribe.read_transcript(folder)["namn"] == {}


def test_one_person_split_in_two_can_share_a_name():
    lines = [line(0, 2) | {"talare": "Talare 1"}, line(3, 4) | {"talare": "Talare 2"}]
    folder = make_meeting("fysiskt", lines)
    diarize.rename(folder, "Talare 1", "Anna Ek")
    diarize.rename(folder, "Talare 2", "Anna Ek")
    diarize.rename(folder, "Anna Ek", "Anna Ekström")  # renames both
    assert set(transcribe.read_transcript(folder)["namn"].values()) == {"Anna Ekström"}


def test_a_name_cannot_be_another_speakers_label():
    lines = [line(0, 2) | {"talare": "Talare 1"}, line(3, 4) | {"talare": "Talare 2"}]
    folder = make_meeting("fysiskt", lines)
    for taken in ("Talare 2", "Du"):
        with pytest.raises(diarize.DiarizeError, match="etikett"):
            diarize.rename(folder, "Talare 1", taken)


def test_the_count_given_at_recording_is_used():
    folder = make_meeting("samtal", [line(0, 2, "mic"), line(3, 5, "system")])
    meetings.write_meta(folder, meetings.read_meta(folder) | {"antal": 3})
    calls = []
    diarize.diarize_meeting(
        folder, find=lambda wav, count, progress: calls.append(count) or [Turn(0, 6, 0)]
    )
    assert calls == [None, 2]  # you on the mic, the two others on the computer sound


def test_people_who_say_their_name_get_it_wherever_in_the_meeting():
    lines = [
        line(0, 2, text="Hej, det här är George.") | {"talare": "Du"},
        line(3, 5, text="Jag heter Mikael S.") | {"talare": "Talare 1"},
        line(6, 8, text="Det är Jakob här.") | {"talare": "Talare 2"},
        line(9, 11, text="Det här är Anna och Bertil.") | {"talare": "Talare 3"},
        line(12, 14, text="Detta är Anna.") | {"talare": "Talare 4"},
        line(15, 17, text="Det här är Bertil, hon heter ...") | {"talare": "Talare 4"},
        line(2000, 2002, text="Okej. Hej, det här är Cecilia.") | {"talare": "Talare 5"},
        line(2003, 2005, text="Tjena, David här!") | {"talare": "Talare 6"},
        line(2006, 2008, text="Ja, jag är Emir.") | {"talare": "Talare 7"},
        line(2009, 2011, text="Hon sa att det här är Fanny.") | {"talare": "Talare 8"},  # not first
        line(2012, 2014, text="Det är Det jag menar.") | {"talare": "Talare 9"},
    ]
    assert diarize.names_from_intros(lines) == {
        "Du": "George",
        "Talare 1": "Mikael S",
        "Talare 2": "Jakob",
        "Talare 3": "Anna",  # "och" is no name
        "Talare 5": "Cecilia",
        "Talare 6": "David",
        "Talare 7": "Emir",
    }
