import pytest

from moteinspelaren import cli


def test_help_works(capsys):
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--help"])
    assert exit_info.value.code == 0
    assert "hardware" in capsys.readouterr().out


def test_hardware_prints_tier(capsys):
    assert cli.main(["hardware"]) == 0
    assert "Föreslagen nivå" in capsys.readouterr().out


def test_unbuilt_command_says_which_phase(capsys):
    assert cli.main(["diarize"]) == 1
    assert "fas 4" in capsys.readouterr().out


def test_models_list_does_not_download(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MOTEINSPELAREN_HOME", str(tmp_path))
    assert cli.main(["models", "list", "--tier", "latt"]) == 0
    assert "kb-whisper-small-q5_0" in capsys.readouterr().out
    assert not any(tmp_path.iterdir())


def test_transcribe_without_recordings_says_so(capsys):
    assert cli.main(["transcribe"]) == 1
    assert "Hittade ingen inspelning" in capsys.readouterr().out
