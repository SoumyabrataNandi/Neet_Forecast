"""Independent answer keys parsed from the solved-paper PDFs (third source for answer checking)."""
from __future__ import annotations
import re
from concurrent.futures import ProcessPoolExecutor
from difflib import SequenceMatcher

from .classify import norm

ANS = re.compile(r"(?:Answer|Ans|Sol(?:ution)?)\s*[:.]*\s*(?:Ans(?:wer)?\s*[:.]*\s*)?[\[(]\s*([1-4])\s*[\])]", re.I)


def squash(s: str) -> str:
    return re.sub(r"[^a-z0-9.+-]", "", norm(s))


def parse(block: str):
    m = ANS.search(block)
    if not m: return None
    head = block[:m.start()]
    pos = [None] * 4; at = 0
    first = [x.start() for x in re.finditer(r"\(1\)", head)]
    if not first: return None
    # option list = last "(1)" that is still followed by (2),(3),(4)
    for st in reversed(first):
        at, p = st, []
        for k in range(1, 5):
            i = head.find(f"({k})", at)
            if i < 0: break
            p.append(i); at = i + 3
        if len(p) == 4:
            opts = [head[p[k] + 3:(p[k + 1] if k < 3 else len(head))].strip() for k in range(4)]
            return re.sub(r"\s+", " ", head[:p[0]]).strip(), [re.sub(r"\s+", " ", o) for o in opts], int(m.group(1)) - 1
    return None


def _one(path):
    from .ingest import segment_pdf
    return [r for r in map(parse, segment_pdf(path)) if r]


def load_keys(raw):
    files = sorted((raw / "papers").glob("*.pdf"))
    with ProcessPoolExecutor(4) as pool:
        return [(int(f.stem[:4]), *r) for f, rows in zip(files, pool.map(_one, files)) for r in rows]


def answer_index(options: list[str], key_text: str) -> int | None:
    """Which option is the keyed one? Compared by text, because option order differs between paper codes."""
    t = squash(key_text)
    s = [SequenceMatcher(None, t, squash(o)).ratio() for o in options]
    k = max(range(4), key=s.__getitem__)
    return k if s[k] >= 0.8 and sorted(s)[-2] <= s[k] - 0.05 else None
