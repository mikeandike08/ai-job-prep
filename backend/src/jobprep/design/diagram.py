"""The shared whiteboard (Excalidraw) as something a language model can read.

The browser sends the scene's elements; we keep them (so the board can be restored and shown
in the report) and describe them as a graph: labelled boxes, connections between them,
frames and free-text notes. The description is a pure function of the elements, so replayed
history stays byte-identical for prompt caching.
"""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

MAX_ELEMENTS = 600
MAX_SCENE_BYTES = 400_000
MAX_LABEL = 120
MAX_DESCRIPTION = 6000

SHAPES = {"rectangle", "ellipse", "diamond"}
CONNECTORS = {"arrow", "line"}
# Never stored: they load outside content (iframes, images we don't keep the files for).
DROPPED = {"embeddable", "iframe", "image", "magicframe"}


def sanitize(elements: object) -> list[dict[str, Any]] | None:
    """Validate a scene from the browser. Returns live elements (deleted ones dropped,
    links removed), or None if it isn't a usable scene."""
    if not isinstance(elements, list) or len(elements) > MAX_ELEMENTS * 2:
        return None
    out: list[dict[str, Any]] = []
    for el in elements:
        if not isinstance(el, dict) or not isinstance(el.get("id"), str):
            return None
        if el.get("isDeleted") or el.get("type") in DROPPED:
            continue
        out.append({**el, "link": None})
    if len(out) > MAX_ELEMENTS or len(json.dumps(out)) > MAX_SCENE_BYTES:
        return None
    return out


def _clean(text: object) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= MAX_LABEL else s[: MAX_LABEL - 1] + "…"


def _q(s: str) -> str:
    return '"' + s.replace('"', "'") + '"'


def _pos(el: dict[str, Any]) -> tuple[float, float]:
    def num(v: object) -> float:
        return float(v) if isinstance(v, int | float) else 0.0

    return (round(num(el.get("y")) / 40), num(el.get("x")))


def _bound_id(binding: object) -> str | None:
    if isinstance(binding, dict) and isinstance(binding.get("elementId"), str):
        return binding["elementId"]
    return None


def describe(elements: list[dict[str, Any]]) -> str:
    """'[Whiteboard: ...]' block listing boxes, connections, frames and notes."""
    by_id = {e["id"]: e for e in elements}
    labels: dict[str, list[str]] = {}
    for e in elements:
        if e.get("type") == "text" and e.get("containerId") in by_id:
            labels.setdefault(e["containerId"], []).append(_clean(e.get("text")))

    shapes = sorted((e for e in elements if e.get("type") in SHAPES), key=_pos)
    connectors = sorted((e for e in elements if e.get("type") in CONNECTORS), key=_pos)
    frames = sorted((e for e in elements if e.get("type") == "frame"), key=_pos)
    free_text = sorted(
        (e for e in elements if e.get("type") == "text" and e.get("containerId") not in by_id),
        key=_pos,
    )

    # Names for everything a connector can attach to; duplicates get "#2", "#3".
    names: dict[str, str] = {}
    seen: Counter[str] = Counter()
    unlabeled = 0
    for e in shapes:
        label = " ".join(labels.get(e["id"], [])).strip()
        if not label:
            unlabeled += 1
            label = f"unlabeled {e['type']} {unlabeled}"
        seen[label] += 1
        names[e["id"]] = label if seen[label] == 1 else f"{label} #{seen[label]}"
    for e in free_text:
        names.setdefault(e["id"], _clean(e.get("text")))

    lines: list[str] = []
    if shapes:
        lines.append("Boxes:")
        for e in shapes:
            kind = "" if e["type"] == "rectangle" else f" ({e['type']})"
            lines.append(f"- {_q(names[e['id']])}{kind}")
    linked_text: set[str] = set()
    if connectors:
        lines.append("Connections:")
        for e in connectors:
            start, end = _bound_id(e.get("startBinding")), _bound_id(e.get("endBinding"))
            linked_text.update(x for x in (start, end) if x)
            a = _q(names[start]) if start in names else "(nothing)"
            b = _q(names[end]) if end in names else "(nothing)"
            head_start = e.get("startArrowhead") is not None
            head_end = e.get("endArrowhead") is not None if e["type"] == "arrow" else False
            if head_start and not head_end:
                a, b = b, a
                arrow = "->"
            elif head_start and head_end:
                arrow = "<->"
            elif head_end:
                arrow = "->"
            else:
                arrow = "--"
            label = " ".join(labels.get(e["id"], [])).strip()
            lines.append(f"- {a} {arrow} {b}" + (f": {_q(label)}" if label else ""))
    if frames:
        lines.append("Groups (frames):")
        for f in frames:
            members = sorted(
                (e for e in shapes + free_text if e.get("frameId") == f["id"]), key=_pos
            )
            title = _clean(f.get("name")) or "unnamed frame"
            inside = ", ".join(_q(names[m["id"]]) for m in members) or "(empty)"
            lines.append(f"- {_q(title)}: {inside}")
    notes = [e for e in free_text if e["id"] not in linked_text]
    if notes:
        lines.append("Notes:")
        lines.extend(f"- {_q(names[e['id']])}" for e in notes if names[e["id"]])
    strokes = sum(1 for e in elements if e.get("type") == "freedraw")
    if strokes:
        lines.append(f"Also {strokes} freehand stroke(s), which can't be read as text.")

    head = (
        f"[Whiteboard: {len(shapes)} box(es), {len(connectors)} connection(s)"
        + (f", {len(notes)} note(s)" if notes else "")
        + "]"
    )
    if not lines:
        return "[Whiteboard: empty]"
    body = "\n".join(lines)
    if len(body) > MAX_DESCRIPTION:
        body = body[:MAX_DESCRIPTION] + "\n… (diagram truncated)"
    return head + "\n" + body
