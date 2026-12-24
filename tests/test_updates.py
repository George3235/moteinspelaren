import io
import json
import urllib.error

import pytest

from moteinspelaren import updates


def answer(monkeypatch, body):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(raw))


def test_newest_app_version_is_found_among_other_releases(monkeypatch):
    tags = ["whisper-v1.9.6-b2", "v0.9.0", "v0.10.0", "v0.2.0/../../x"]
    answer(
        monkeypatch, [{"tag_name": t} for t in tags] + [{"tag_name": "v3.0.0", "prerelease": True}]
    )
    assert updates.newer_version("0.1.0") == "0.10.0"
    assert updates.newer_version("0.10.0") is None
    assert updates.newer_version("1.0.0") is None


def test_no_app_release_yet_means_no_update(monkeypatch):
    answer(monkeypatch, [{"tag_name": "whisper-v1.9.6-b2"}])
    assert updates.newer_version("0.1.0") is None


@pytest.mark.parametrize("body", [b"<html>", {"message": "rate limit"}])
def test_strange_answer_gives_a_swedish_error(monkeypatch, body):
    answer(monkeypatch, body)
    with pytest.raises(updates.UpdateError, match="GitHub svarar inte"):
        updates.newer_version("0.1.0")


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (urllib.error.URLError("no net"), "Kontrollera internet"),
        (urllib.error.HTTPError("u", 403, "rate", {}, None), "Försök igen senare"),
    ],
)
def test_network_problems(monkeypatch, error, message):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(updates.urllib.request, "urlopen", fail)
    with pytest.raises(updates.UpdateError, match=message):
        updates.newer_version("0.1.0")
