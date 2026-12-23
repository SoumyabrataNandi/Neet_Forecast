"""Seal the predictions for the verification years before the real papers are opened."""
import datetime, hashlib, json, sys
from pathlib import Path

from .forecast import TOPICS, allocate, expected
from .paper import build_paper

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "data/frozen_predictions.json"
INPUTS = ["neet/taxonomy.txt", "neet/syllabus.py", "neet/classify.py", "neet/ingest.py", "neet/keys.py", "neet/forecast.py",
          "neet/generate.py", "neet/paper.py", "data/params.json", "data/corpus.json"]


def digest():
    return {f: hashlib.sha256((ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in INPUTS}


if __name__ == "__main__":
    if LOCK.exists() and "--force" not in sys.argv:
        sys.exit("already frozen; the holdout has been opened, so re-freezing would invalidate the test")
    out = dict(frozen_at=datetime.datetime.now().isoformat(timespec="seconds"), sha256=digest(), years={})
    for y in (2025, 2026):
        n = allocate(expected(y))
        out["years"][y] = dict(topics={TOPICS[i]: int(k) for i, k in enumerate(n) if k},
                               questions=[dict(q=q["q"], options=q["options"], topic=q["topic_id"], chapter=q["chapter_id"], source=q["source"], likelihood=q["likelihood"]) for q in build_paper(y)])
    LOCK.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf8")
    print("frozen", out["frozen_at"], hashlib.sha256(LOCK.read_bytes()).hexdigest())
