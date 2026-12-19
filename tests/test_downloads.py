import hashlib
import zipfile

import pytest

from moteinspelaren import downloads
from moteinspelaren.tiers import Tier


def make_item(source, sha256, path="modeller/test.bin"):
    return downloads.ManifestFile(
        id="test",
        url=source.as_uri(),
        sha256=sha256,
        size=source.stat().st_size,
        path=path,
        tiers=["latt"],
        license="MIT",
    )


def test_manifest_is_valid():
    items = downloads.load_manifest()
    assert len({i.id for i in items}) == len(items)
    for item in items:
        assert item.url.startswith("https://")
        assert item.sha256 == "" or len(item.sha256) == 64
        assert set(item.tiers) <= {t.value for t in Tier}
        assert item.license in {"MIT", "Apache-2.0", "BSD-3-Clause"}


def test_every_tier_gets_one_whisper_model_and_vad():
    for tier in Tier:
        ids = [f.id for f in downloads.files_for_tier(tier)]
        assert sum(i.startswith("kb-whisper") for i in ids) == 1
        assert "silero-vad" in ids


def test_download_verifies_and_skips_when_installed(tmp_path):
    source = tmp_path / "source.bin"
    source.write_bytes(b"hej" * 1000)
    item = make_item(source, hashlib.sha256(source.read_bytes()).hexdigest())
    root = tmp_path / "data"

    target = downloads.download(item, root)
    assert target.read_bytes() == source.read_bytes()
    assert downloads.is_installed(item, root)
    assert downloads.download(item, root) == target  # second call does nothing


def test_wrong_checksum_deletes_file(tmp_path):
    source = tmp_path / "source.bin"
    source.write_bytes(b"fel")
    item = make_item(source, "0" * 64)
    with pytest.raises(downloads.DownloadError, match="Kontrollsumman"):
        downloads.download(item, tmp_path / "data")
    assert not list((tmp_path / "data").rglob("*.*"))


def test_zip_is_unpacked(tmp_path):
    source = tmp_path / "prog.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("whisper-cli.exe", "x")
    item = make_item(source, hashlib.sha256(source.read_bytes()).hexdigest(), "bin/prog.zip")
    downloads.download(item, tmp_path / "data")
    assert (tmp_path / "data" / "bin" / "prog" / "whisper-cli.exe").exists()


def test_unpublished_file_is_refused(tmp_path):
    source = tmp_path / "x.bin"
    source.write_bytes(b"x")
    with pytest.raises(downloads.DownloadError, match="inte publicerad"):
        downloads.download(make_item(source, ""), tmp_path)
