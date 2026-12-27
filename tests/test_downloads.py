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
        assert sum(i.startswith("kb-whisper") and i.endswith("-encoder") for i in ids) == 1
        assert sum(i.startswith("kb-whisper") for i in ids) == 6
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


def test_zst_is_unpacked_by_the_downloaded_tool(tmp_path, monkeypatch):
    root = tmp_path / "data"
    source = tmp_path / "prog.zst"
    source.write_bytes(b"packed")
    item = make_item(source, hashlib.sha256(b"packed").hexdigest(), "bin/prog/llama.exe.zst")
    tool = downloads.ManifestFile(
        "unzstd", "", hashlib.sha256(b"tool").hexdigest(), 4, "bin/unzstd.exe", [], "MIT"
    )
    monkeypatch.setattr(downloads, "load_manifest", lambda: [tool])
    monkeypatch.setattr(
        downloads.subprocess, "run", lambda args, stdin, stdout, **kw: stdout.write(b"program")
    )
    with pytest.raises(downloads.DownloadError, match="Uppackningsprogrammet"):
        downloads.download(item, root)  # never run a tool that is missing or changed
    (root / "bin" / "unzstd.exe").write_bytes(b"tool")
    assert not downloads.is_installed(item, root)
    downloads.download(item, root)
    assert (root / "bin" / "prog" / "llama.exe").read_bytes() == b"program"
    assert downloads.is_installed(item, root)


def test_unzstd_comes_before_the_files_it_unpacks():
    for tier in Tier:
        files = downloads.files_for_tier(tier)
        ids = [f.id for f in files]
        packed = [i for i, f in enumerate(files) if f.path.endswith(".zst")]
        assert packed and ids.index("unzstd") < min(packed)


def test_unpublished_file_is_refused(tmp_path):
    source = tmp_path / "x.bin"
    source.write_bytes(b"x")
    with pytest.raises(downloads.DownloadError, match="inte publicerad"):
        downloads.download(make_item(source, ""), tmp_path)


def test_interrupted_unpack_is_repaired(tmp_path):
    source = tmp_path / "prog.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("whisper-cli.exe", "x")
    item = make_item(source, hashlib.sha256(source.read_bytes()).hexdigest(), "bin/prog.zip")
    root = tmp_path / "data"
    downloads.download(item, root)

    folder = root / "bin" / "prog"
    (folder / "whisper-cli.exe").unlink()
    folder.rmdir()  # as if the computer died mid-unpack: verified zip, no folder
    (root / "bin" / "prog.tmp").mkdir()  # half-unpacked leftovers
    assert not downloads.is_installed(item, root)

    downloads.download(item, root)
    assert (folder / "whisper-cli.exe").exists()
    assert downloads.is_installed(item, root)


def test_complete_part_file_is_used_without_downloading(tmp_path):
    content = b"klar" * 100
    item = downloads.ManifestFile(
        id="test",
        url="https://invalid.invalid/never-called",
        sha256=hashlib.sha256(content).hexdigest(),
        size=len(content),
        path="modeller/test.bin",
        tiers=["latt"],
        license="MIT",
    )
    part = tmp_path / "modeller" / "test.bin.part"
    part.parent.mkdir()
    part.write_bytes(content)
    assert downloads.download(item, tmp_path).read_bytes() == content


def test_full_size_corrupt_part_is_deleted(tmp_path):
    item = downloads.ManifestFile(
        id="test",
        url="https://invalid.invalid/never-called",
        sha256="0" * 64,
        size=4,
        path="modeller/test.bin",
        tiers=["latt"],
        license="MIT",
    )
    part = tmp_path / "modeller" / "test.bin.part"
    part.parent.mkdir()
    part.write_bytes(b"trasig")
    with pytest.raises(downloads.DownloadError, match="Försök igen"):
        downloads.download(item, tmp_path)
    assert not part.exists()


def test_connection_closed_early_keeps_the_part(tmp_path):
    source = tmp_path / "source.bin"
    source.write_bytes(b"halva")
    item = make_item(source, "0" * 64)
    item = downloads.ManifestFile(**{**item.__dict__, "size": 100})
    with pytest.raises(downloads.DownloadError, match="avbröts"):
        downloads.download(item, tmp_path / "data")
    assert downloads.fetched_bytes(item, tmp_path / "data") == 5
    assert not downloads.is_present(item, tmp_path / "data")
