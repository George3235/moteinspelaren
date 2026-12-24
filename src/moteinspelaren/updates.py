"""Sök efter uppdatering: asks GitHub whether a newer version of the app exists.

Only runs when the user presses the button. The app never downloads or starts
an installer itself; the page on GitHub is opened in the user's browser.
"""

import json
import re
import urllib.error
import urllib.request

REPO = "George3235/moteinspelaren"
API_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=100"
# The repo also has releases with whisper.cpp builds, so only "v1.2.3" is the app.
APP_TAG = re.compile(r"v(\d{1,4})\.(\d{1,4})\.(\d{1,4})", re.ASCII)
MAX_BYTES = 5_000_000
UNEXPECTED = "GitHub svarar inte som väntat just nu. Försök igen senare."


class UpdateError(Exception):
    """The message is Swedish and meant for the user."""


def newer_version(current: str) -> str | None:
    """The newest published version if it is newer than current, for example "0.2.0"."""
    versions = [_parse(release.get("tag_name")) for release in _releases()]
    newest = max((v for v in versions if v), default=None)
    if newest is None or newest <= (_parse(f"v{current}") or (0, 0, 0)):
        return None
    return ".".join(map(str, newest))


def page_url(version: str) -> str:
    """Built here from checked numbers; a link from the answer is never opened."""
    return f"https://github.com/{REPO}/releases/tag/v{version}"


def _parse(tag: object) -> tuple[int, ...] | None:
    match = APP_TAG.fullmatch(tag) if isinstance(tag, str) else None
    return tuple(map(int, match.groups())) if match else None


def _releases() -> list[dict]:
    request = urllib.request.Request(API_URL, headers={"User-Agent": "Moteinspelaren"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            answer = json.loads(response.read(MAX_BYTES))
    except (urllib.error.HTTPError, ValueError) as error:
        raise UpdateError(UNEXPECTED) from error
    except OSError as error:
        raise UpdateError("Det gick inte att nå GitHub. Kontrollera internet.") from error
    if not isinstance(answer, list):
        raise UpdateError(UNEXPECTED)
    return [r for r in answer if isinstance(r, dict) and not r.get("prerelease")]
