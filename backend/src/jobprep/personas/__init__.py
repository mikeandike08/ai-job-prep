"""Interviewer personas: the hand-written base plus generated job extensions.

See vault: Systems/Interviewer Personas.md.
"""

from __future__ import annotations

import re
from functools import lru_cache
from importlib.resources import files

BASE_FILE = "base_interviewer.md"
_FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
_URL = re.compile(r"https?://[^\s)>\]]+")


@lru_cache
def load_base() -> tuple[str, str]:
    """Return (body, version) of base_interviewer.md (frontmatter stripped)."""
    raw = files(__package__).joinpath(BASE_FILE).read_text(encoding="utf-8")
    version = "1"
    m = _FRONTMATTER.match(raw)
    if m:
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "version":
                version = value.strip()
        raw = raw[m.end() :]
    return raw.strip(), version


def extract_sources(markdown: str) -> list[str]:
    """URLs listed under a '## Sources' heading, de-duplicated in order."""
    m = re.search(r"^##\s*Sources\s*$(.*?)(?=^##\s|\Z)", markdown, re.M | re.S)
    if not m:
        return []
    seen: dict[str, None] = {}
    for url in _URL.findall(m.group(1)):
        seen.setdefault(url.rstrip(".,;"), None)
    return list(seen)


def clean_generated(markdown: str) -> str:
    """Drop any chatter before the document's frontmatter."""
    idx = markdown.find("---")
    return (markdown[idx:] if idx > 0 else markdown).strip() + "\n"
