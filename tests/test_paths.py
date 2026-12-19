from moteinspelaren import paths


def test_override_with_env(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTEINSPELAREN_HOME", str(tmp_path))
    assert paths.models_dir() == tmp_path / "modeller"
    assert paths.bin_dir() == tmp_path / "bin"


def test_default_is_localappdata(monkeypatch, tmp_path):
    monkeypatch.delenv("MOTEINSPELAREN_HOME", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert paths.data_dir() == tmp_path / "Moteinspelaren"
