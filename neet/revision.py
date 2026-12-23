"""Short notes per topic (our own wording), read from the notes_*.txt files."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path

from .syllabus import load, topics


@lru_cache
def notes() -> dict[str, list[dict]]:
    out, chap = {}, None
    for f in ("physics", "chemistry", "biology"):
        for line in (Path(__file__).parent / f"notes_{f}.txt").read_text(encoding="utf8").splitlines():
            if not line.strip() or line.startswith("#"): continue
            if line[0].isdigit():
                k, text = line.split(":", 1)
                # "|" inside \( \) is maths, so split only on " | " outside it
                parts, buf = [], ""
                for piece in text.split(" | "):
                    buf = f"{buf} | {piece}" if buf else piece
                    if buf.count("\\(") == buf.count("\\)"): parts.append(buf.strip()); buf = ""
                assert not buf, line
                out[f"{chap}/{int(k)}"] = [dict(t=p.lstrip("!"), trap=p.startswith("!")) for p in parts]
            else:
                chap = line.strip(); assert chap in load(), chap
    return out


def missing() -> list[str]:
    return [t for t, (c, _) in topics().items() if c.active and t not in notes()]
