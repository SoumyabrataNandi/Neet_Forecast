"""Loads the chapter -> topic -> signature-term taxonomy."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

SUBJECTS = {"P": "Physics", "C": "Chemistry", "B": "Biology"}
SLOTS = {"Physics": 45, "Chemistry": 45, "Biology": 90}  # official 180-question pattern (2025 onwards)


@dataclass
class Topic:
    id: str
    name: str
    terms: list[str]


@dataclass
class Chapter:
    id: str
    name: str
    subject: str
    klass: int
    active: bool  # in the NTA syllabus notified for 2024 onwards
    topics: list[Topic] = field(default_factory=list)


@lru_cache
def load() -> dict[str, Chapter]:
    out: dict[str, Chapter] = {}
    cur = None
    for line in (Path(__file__).parent / "taxonomy.txt").read_text(encoding="utf8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        m = re.match(r"^([PCB])\|(\d+)\|(.+)\|([01])$", line)
        if m:
            s, k, name, act = m.groups()
            cid = s + "-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
            cur = out[cid] = Chapter(cid, name, SUBJECTS[s], int(k), act == "1")
        else:
            name, terms = line.split(":", 1)
            cur.topics.append(Topic(f"{cur.id}/{len(cur.topics)}", name.strip(),
                                    [t.strip() for t in terms.split(";") if t.strip()]))
    return out


@lru_cache
def topics() -> dict[str, tuple[Chapter, Topic]]:
    return {t.id: (c, t) for c in load().values() for t in c.topics}
