"""Split a token stream into sentences as they complete (so TTS can start early)."""

from __future__ import annotations

import re

# Words ending in "." that don't end a sentence.
_ABBREVIATIONS = {
    "e.g.", "i.e.", "etc.", "vs.", "mr.", "mrs.", "ms.", "dr.", "prof.", "sr.", "jr.",
    "inc.", "ltd.", "co.", "corp.", "u.s.", "approx.", "dept.", "no.",
}  # fmt: skip

_END = re.compile(r"[.!?…]+[\"')\]]*(?=\s)|\n+")


class SentenceSplitter:
    """Feed text chunks; get back the sentences completed so far."""

    def __init__(self, min_chars: int = 2) -> None:
        self._buf = ""
        self._min = min_chars

    def feed(self, chunk: str) -> list[str]:
        self._buf += chunk
        out: list[str] = []
        start = 0
        for m in _END.finditer(self._buf):
            end = m.end()
            candidate = self._buf[start:end]
            if self._is_false_break(candidate):
                continue
            text = candidate.strip()
            if len(text) >= self._min:
                out.append(text)
                start = end
        self._buf = self._buf[start:]
        return out

    def flush(self) -> list[str]:
        text = self._buf.strip()
        self._buf = ""
        return [text] if text else []

    @staticmethod
    def _is_false_break(candidate: str) -> bool:
        stripped = candidate.rstrip()
        if not stripped.endswith("."):
            return False
        last_word = stripped.split()[-1].lower() if stripped.split() else ""
        if last_word in _ABBREVIATIONS:
            return True
        # Single initials like "J." in "J. Smith".
        return len(last_word) == 2 and last_word[0].isalpha()
