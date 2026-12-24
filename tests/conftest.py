import pytest


@pytest.fixture(autouse=True)
def temporary_data_folder(tmp_path, monkeypatch):
    """No test may ever write to the real %LOCALAPPDATA%\\Moteinspelaren."""
    monkeypatch.setenv("MOTEINSPELAREN_HOME", str(tmp_path / "data"))
