import tomllib
from pathlib import Path

import pytest

from moteinspelaren import __version__, cli, meetings, transcribe


def test_help_works(capsys):
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--help"])
    assert exit_info.value.code == 0
    assert "hardware" in capsys.readouterr().out


def test_hardware_prints_tier(capsys):
    assert cli.main(["hardware"]) == 0
    assert "Föreslagen nivå" in capsys.readouterr().out


def test_export_writes_word_and_warns_it_is_never_deleted(tmp_path, capsys):
    assert cli.main(["export"]) == 1  # nothing to export yet
    folder = meetings.new_meeting("samtal")
    (folder / "anteckningar.md").write_text("# Möte\nBeslut: Ja. [00:00:01]\n", "utf-8")
    assert cli.main(["export", "--till", str(tmp_path)]) == 0
    assert len(list(tmp_path.glob("Mötesanteckningar *.docx"))) == 1
    assert "raderar inte" in capsys.readouterr().out


def test_models_list_does_not_download(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MOTEINSPELAREN_HOME", str(tmp_path))
    assert cli.main(["models", "list", "--tier", "latt"]) == 0
    assert "kb-whisper-small-encoder" in capsys.readouterr().out
    assert not any(tmp_path.iterdir())


def test_transcribe_without_recordings_says_so(capsys):
    assert cli.main(["transcribe"]) == 1
    assert "Hittade ingen inspelning" in capsys.readouterr().out


def test_diarize_without_recordings_says_so(capsys):
    assert cli.main(["diarize"]) == 1
    assert "Hittade ingen inspelning" in capsys.readouterr().out


def test_rename_lists_speakers_then_renames(capsys):
    folder = meetings.new_meeting("fysiskt")
    line = {"start_s": 0, "slut_s": 1, "spar": "mic", "text": "hej", "talare": "Talare 1"}
    transcribe.write_transcript(folder, {"modell": "test", "segment": [line]})
    assert cli.main(["rename"]) == 0
    assert "Talare 1" in capsys.readouterr().out
    assert cli.main(["rename", "Talare 1", "Anna Ek"]) == 0
    assert cli.main(["rename"]) == 0
    assert "Talare 1 = Anna Ek" in capsys.readouterr().out


def test_diarize_refuses_an_impossible_speaker_count():
    with pytest.raises(SystemExit):
        cli.main(["diarize", "--antal", "0"])


def test_app_starts_without_a_console(monkeypatch):
    # A desktop shortcut runs pythonw, where stdout and stderr are None.
    from moteinspelaren import app

    started = []
    monkeypatch.setattr(app, "run", lambda: started.append(True))
    monkeypatch.setattr("sys.stdout", None)
    monkeypatch.setattr("sys.stderr", None)
    assert cli.main(["app"]) == 0
    assert started == [True]


def test_the_version_is_the_same_in_both_places():
    root = Path(__file__).parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]
    assert project["version"] == __version__
