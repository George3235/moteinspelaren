"""Download the files listed in manifest.toml and verify each one with SHA-256.

Only runs when the user asks for it (Ladda ner in the window, or `models download`). Interrupted
downloads continue where they stopped thanks to a `.part` file and HTTP Range.
"""

import hashlib
import shutil
import subprocess
import tomllib
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from moteinspelaren import children, paths
from moteinspelaren.tiers import Tier

CHUNK = 1024 * 1024
# For steps that fail when the computer is too small or something blocks the programs.
TRY_THIS = "Stäng andra program och försök igen, eller välj en lägre nivå i Inställningar."
INTERRUPTED = (
    "Nedladdningen avbröts. Kontrollera internet och försök igen, "
    "så fortsätter den där den slutade."
)
Progress = Callable[[int, int], None]  # (bytes done, bytes total)


class DownloadError(Exception):
    """Raised with a Swedish message that can be shown to the user as is."""


@dataclass(frozen=True)
class ManifestFile:
    id: str
    url: str
    sha256: str
    size: int
    path: str
    tiers: list[str]
    license: str

    @property
    def published(self) -> bool:
        return bool(self.sha256)


def load_manifest() -> list[ManifestFile]:
    text = files("moteinspelaren").joinpath("manifest.toml").read_text("utf-8")
    return [ManifestFile(**entry) for entry in tomllib.loads(text)["file"]]


def installed_path(file_id: str) -> Path:
    """Where a manifest file lives once downloaded (it may not be there yet)."""
    item = next(f for f in load_manifest() if f.id == file_id)
    return paths.data_dir() / item.path


def files_for_tier(tier: Tier) -> list[ManifestFile]:
    return [f for f in load_manifest() if tier.value in f.tiers]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def is_installed(item: ManifestFile, root: Path) -> bool:
    target = root / item.path
    return _is_unpacked(target) and _verified(item, target)


def is_present(item: ManifestFile, root: Path) -> bool:
    """Like is_installed without reading gigabytes: download() already checked the SHA-256."""
    target = root / item.path
    return _is_unpacked(target) and target.exists() and target.stat().st_size == item.size


def _is_unpacked(target: Path) -> bool:
    """A zip unpacks to a folder and a .zst to a file, both named without the suffix."""
    if target.suffix == ".zip":
        return target.with_suffix("").is_dir()
    return target.suffix != ".zst" or target.with_suffix("").is_file()


def fetched_bytes(item: ManifestFile, root: Path) -> int:
    """How much of an interrupted download is already on disk."""
    part = part_path(root / item.path)
    return min(part.stat().st_size, item.size) if part.exists() else 0


def part_path(target: Path) -> Path:
    return target.with_name(target.name + ".part")


def download(item: ManifestFile, root: Path, progress: Progress | None = None) -> Path:
    """Download one file into root, verify it and unpack it if it is packed."""
    if not item.published:
        raise DownloadError(f"{item.id} är inte publicerad än.")
    target = root / item.path
    if not _verified(item, target):
        target.parent.mkdir(parents=True, exist_ok=True)
        part = part_path(target)
        # A run that stopped after the last byte leaves a full .part; resuming it gets HTTP 416.
        if not (part.exists() and part.stat().st_size >= item.size):
            _fetch(item.url, part, item.size, progress)
        if sha256_of(part) != item.sha256:
            part.unlink()
            raise DownloadError(
                f"Kontrollsumman för {item.id} stämmer inte. Filen har raderats. Försök igen."
            )
        part.replace(target)

    if not _is_unpacked(target):
        if target.suffix == ".zip":
            _unpack(target)
        else:
            _unpack_zst(target, root)
    return target


def _verified(item: ManifestFile, path: Path) -> bool:
    return path.exists() and sha256_of(path) == item.sha256


def _unpack(zip_path: Path) -> None:
    # Unpack beside the real folder and rename at the end, so an interrupted
    # unpack never looks finished.
    # shortcut: the zip is kept as proof of a verified install; delete it if disk space matters.
    folder = zip_path.with_suffix("")
    temp = folder.with_name(folder.name + ".tmp")
    shutil.rmtree(temp, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(temp)  # extractall strips ".." and absolute paths
    temp.replace(folder)


def _unpack_zst(packed: Path, root: Path) -> None:
    tool = next(f for f in load_manifest() if f.id == "unzstd")
    exe = root / tool.path
    if not _verified(tool, exe):  # checked again: it is about to be run
        raise DownloadError("Uppackningsprogrammet saknas. Tryck på Ladda ner igen.")
    result = packed.with_suffix("")
    half = result.with_name(result.name + ".tmp")
    try:
        with packed.open("rb") as source, half.open("wb") as out:
            subprocess.run(
                [str(exe)],
                stdin=source,
                stdout=out,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=600,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
    except (OSError, subprocess.SubprocessError) as error:
        half.unlink(missing_ok=True)
        if isinstance(error, OSError):
            if children.blocked(error):
                raise DownloadError(children.BLOCKED) from error
            if paths.is_disk_full(error):
                raise DownloadError(paths.DISK_FULL) from error
        if children.blocked(getattr(error, "returncode", 0)):
            raise DownloadError(children.BLOCKED) from error
        # The unpacker writes the file itself, so a full disk shows only like this.
        if shutil.disk_usage(packed.parent).free < 200 * 1024 * 1024:
            raise DownloadError(paths.DISK_FULL) from error
        raise DownloadError(f"Kunde inte packa upp {result.name}. {TRY_THIS}") from error
    half.replace(result)


def _fetch(url: str, part: Path, total: int, progress: Progress | None) -> None:
    done = part.stat().st_size if part.exists() else 0
    request = urllib.request.Request(url, headers={"User-Agent": "Moteinspelaren"})
    if done:
        request.add_header("Range", f"bytes={done}-")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if done and response.status != 206:  # server ignored Range: start over
                done = 0
            with part.open("ab" if done else "wb") as out:
                while chunk := response.read(CHUNK):
                    out.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
    except OSError as error:
        full = paths.is_disk_full(error)
        raise DownloadError(paths.DISK_FULL if full else INTERRUPTED) from error
    if done < total:  # the connection closed early; keep the part and continue later
        raise DownloadError(INTERRUPTED)
