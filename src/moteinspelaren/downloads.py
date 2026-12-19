"""Download the files listed in manifest.toml and verify each one with SHA-256.

Only runs when the user asks for it (the `models download` command). Interrupted
downloads continue where they stopped thanks to a `.part` file and HTTP Range.
"""

import hashlib
import tomllib
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from moteinspelaren.tiers import Tier

CHUNK = 1024 * 1024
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
    return target.exists() and sha256_of(target) == item.sha256


def download(item: ManifestFile, root: Path, progress: Progress | None = None) -> Path:
    """Download one file into root, verify it and unpack it if it is a zip."""
    if not item.published:
        raise DownloadError(f"{item.id} är inte publicerad än.")
    target = root / item.path
    if is_installed(item, root):
        return target

    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    _fetch(item.url, part, item.size, progress)

    if sha256_of(part) != item.sha256:
        part.unlink()
        raise DownloadError(f"Kontrollsumman för {item.id} stämmer inte. Filen har raderats.")
    part.replace(target)

    if target.suffix == ".zip":
        # shortcut: the zip is kept as proof of a verified install; delete it if disk space matters.
        with zipfile.ZipFile(target) as archive:
            archive.extractall(target.with_suffix(""))  # extractall strips ".." and absolute paths
    return target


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
        raise DownloadError(
            f"Nedladdningen avbröts ({error}). Kör kommandot igen för att fortsätta."
        ) from error
