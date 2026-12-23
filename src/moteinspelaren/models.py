"""Which tier the user chose, and downloading its models in the background.

The first-start guide and Inställningar use this. Nothing is downloaded until
Downloader.start() is called, which only happens when the user presses Ladda ner.
"""

import logging
import shutil
import threading
from pathlib import Path

from moteinspelaren import association, downloads, paths
from moteinspelaren.hardware import Hardware
from moteinspelaren.tiers import GIB, Tier, suggest_tier

log = logging.getLogger(__name__)

SPARE_BYTES = GIB  # kept free beside the models: unpacked programs and recordings


def active_tier(info: Hardware) -> Tier:
    """The tier chosen in the window, otherwise the one that suits the computer."""
    chosen = association.read_settings().get("niva")
    if chosen in {tier.value for tier in Tier}:
        return Tier(chosen)
    return suggest_tier(info.ram_bytes, info.max_vram_bytes)


def choose_tier(tier: Tier) -> None:
    association.update_settings({"niva": tier.value})


def missing(tier: Tier) -> list[downloads.ManifestFile]:
    root = paths.data_dir()
    return [f for f in downloads.files_for_tier(tier) if not downloads.is_present(f, root)]


def unused_files(tier: Tier) -> list[Path]:
    """Model files on disk that this tier does not need, half-finished downloads included.

    Only paths from the manifest, so nothing else in the folder can ever be deleted.
    """
    root = paths.data_dir()
    needed = {f.path for f in downloads.files_for_tier(tier)}
    others = [root / f.path for f in downloads.load_manifest() if f.path not in needed]
    return [p for target in others for p in (target, downloads.part_path(target)) if p.is_file()]


def delete_unused(tier: Tier) -> None:
    for path in unused_files(tier):
        path.unlink()


class _Cancelled(Exception):
    pass


class Downloader:
    """One download at a time, on its own thread. The page asks for state()."""

    def __init__(self, fetch=downloads.download):
        self._fetch = fetch
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._state = {"pagar": False, "procent": 0, "klart_gb": 0.0, "totalt_gb": 0.0, "fel": None}

    def state(self) -> dict:
        with self._lock:
            return dict(self._state)

    def start(self, tier: Tier) -> dict:
        with self._lock:
            if self._state["pagar"]:
                return dict(self._state)
            files = missing(tier)
            total = sum(f.size for f in files)
            self._stop.clear()
            self._state = {"pagar": True, "procent": 0, "klart_gb": 0.0, "fel": None}
            self._state["totalt_gb"] = round(total / GIB, 1)
        threading.Thread(target=self._run, args=(files, total), daemon=True).start()
        return self.state()

    def cancel(self) -> dict:
        """Stop soon. What was fetched stays, so the next start continues there."""
        self._stop.set()
        return self.state()

    def _run(self, files: list[downloads.ManifestFile], total: int) -> None:
        root = paths.data_dir()
        finished = 0
        error = None

        def progress(done: int, _: int) -> None:
            if self._stop.is_set():
                raise _Cancelled
            now = finished + done
            with self._lock:
                self._state["klart_gb"] = round(now / GIB, 1)
                self._state["procent"] = min(100 * now // max(total, 1), 100)

        try:
            _check_space(root, files)
            for item in files:
                progress(0, item.size)
                self._fetch(item, root, progress)
                finished += item.size
        except _Cancelled:
            pass
        except downloads.DownloadError as problem:
            error = str(problem)
        except Exception as problem:
            log.error("download failed: %s", type(problem).__name__)
            error = "Nedladdningen stannade. Kontrollera att disken inte är full och försök igen."
        with self._lock:
            self._state |= {"pagar": False, "fel": error}


def _check_space(root: Path, files: list[downloads.ManifestFile]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    needed = sum(f.size - downloads.fetched_bytes(f, root) for f in files) + SPARE_BYTES
    free = shutil.disk_usage(root).free
    if files and free < needed:
        raise downloads.DownloadError(
            f"Det finns för lite plats på disken. Det behövs {needed / GIB:.1f} GB, "
            f"men bara {free / GIB:.1f} GB är ledigt."
        )
