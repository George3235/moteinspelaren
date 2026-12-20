"""Word error rate: how many words of the transcript are wrong, compared with a hand-corrected text.

Usage: uv run python scripts/wer.py <rättad.txt> <transkript.json> <från_s> <till_s>
Lines of transkript.json that start between från_s and till_s are compared with
rättad.txt (plain text). Case and punctuation are ignored.
"""

import json
import sys
from pathlib import Path

from moteinspelaren.filters import normalize


def word_error_rate(reference: str, hypothesis: str) -> float:
    """(substituted + deleted + inserted words) / words in the reference."""
    ref, hyp = normalize(reference).split(), normalize(hypothesis).split()
    previous = list(range(len(hyp) + 1))  # edit distance, one row at a time
    for i, ref_word in enumerate(ref, 1):
        current = [i]
        for j, hyp_word in enumerate(hyp, 1):
            current.append(
                min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ref_word != hyp_word))
            )
        previous = current
    return previous[-1] / max(len(ref), 1)


def transcript_text(path: Path, start_s: float, end_s: float) -> str:
    segments = json.loads(path.read_text("utf-8"))["segment"]
    return " ".join(s["text"] for s in segments if start_s <= s["start_s"] < end_s)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    reference = Path(sys.argv[1]).read_text("utf-8-sig")
    hypothesis = transcript_text(Path(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]))
    print(f"WER: {word_error_rate(reference, hypothesis) * 100:.1f} %")
