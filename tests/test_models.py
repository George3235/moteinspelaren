import time
from types import SimpleNamespace

import pytest

from moteinspelaren import association, downloads, models, paths
from moteinspelaren.hardware import Hardware
from moteinspelaren.tiers import GIB, Tier

SMALL = Hardware(8 * GIB, [])


def wait(downloader):
    for _ in range(300):
        if not downloader.state()["pagar"]:
            return downloader.state()
        time.sleep(0.01)
    raise AssertionError("download never finished")


@pytest.fixture
def two_files(monkeypatch):
    files = [
        downloads.ManifestFile(
            name, "https://x", "0" * 64, size, f"modeller/{name}", ["latt"], "MIT"
        )
        for name, size in (("a.bin", 100), ("b.bin", 300))
    ]
    monkeypatch.setattr(downloads, "files_for_tier", lambda tier: files)
    return files


def write(item, root, progress):
    target = root / item.path
    target.parent.mkdir(parents=True, exist_ok=True)
    progress(item.size, item.size)
    target.write_bytes(b"x" * item.size)


def test_chosen_tier_wins_over_the_suggested_one():
    assert models.active_tier(SMALL) == Tier.LATT
    models.choose_tier(Tier.STARK)
    assert models.active_tier(SMALL) == Tier.STARK
    association.save({"organisation": "UF", "styrelse": []})  # other settings leave it alone
    assert models.active_tier(SMALL) == Tier.STARK


def test_unknown_tier_in_the_file_is_ignored():
    association.update_settings({"niva": "enorm"})
    assert models.active_tier(SMALL) == Tier.LATT


def test_downloads_only_what_is_missing(two_files):
    fetched = []

    def fetch(item, root, progress):
        fetched.append(item.id)
        write(item, root, progress)

    downloader = models.Downloader(fetch)
    downloader.start(Tier.LATT)
    state = wait(downloader)
    assert (state["procent"], state["fel"]) == (100, None)
    assert models.missing(Tier.LATT) == []
    downloader.start(Tier.LATT)
    wait(downloader)
    assert fetched == ["a.bin", "b.bin"]


def test_cancel_stops_without_an_error(two_files):
    def slow(item, root, progress):
        while True:
            progress(1, item.size)
            time.sleep(0.005)

    downloader = models.Downloader(slow)
    downloader.start(Tier.LATT)
    downloader.cancel()
    assert wait(downloader)["fel"] is None


def test_full_disk_is_said_before_anything_is_fetched(two_files, monkeypatch):
    monkeypatch.setattr(models.shutil, "disk_usage", lambda path: SimpleNamespace(free=10))
    downloader = models.Downloader(lambda *args: pytest.fail("fetched anyway"))
    downloader.start(Tier.LATT)
    assert "för lite plats" in wait(downloader)["fel"]


def test_delete_unused_keeps_the_chosen_tier_and_everything_else():
    root = paths.data_dir()
    manifest = downloads.load_manifest()
    for item in manifest:
        (root / item.path).parent.mkdir(parents=True, exist_ok=True)
        (root / item.path).write_bytes(b"x")
    half = root / "modeller" / "kb-whisper-small" / "encoder_model_q4.onnx.part"
    own = root / "modeller" / "min-egen-fil.bin"
    half.write_bytes(b"x")
    own.write_bytes(b"x")

    models.delete_unused(Tier.STARK)

    for item in manifest:
        assert (root / item.path).exists() == ("stark" in item.tiers), item.id
    assert own.exists() and not half.exists()
    assert models.unused_files(Tier.STARK) == []
