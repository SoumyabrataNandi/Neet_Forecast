"""Score the frozen 2025/2026 predictions, plus rolling 2016-2024 results. Writes data/backtest.json."""
from __future__ import annotations
import json
from collections import Counter

import numpy as np

from .classify import Classifier
from .forecast import (CHAPS, ROOT, SUBJ, T2C, TIDX, TOPICS, allocate, baselines, corpus, counts, expected, overlap,
                       p_at_least, scaled, score)
from .freeze import LOCK, digest
from .ingest import cos, tfidf, yut_chapter
from .syllabus import SLOTS, load, topics


def ceiling(lam, sims=400, seed=0):
    """Best average score possible even if our probabilities were exactly right: exams are random draws."""
    rng = np.random.default_rng(seed); n = allocate(lam); r = []
    for _ in range(sims):
        a = np.zeros(len(lam))
        for s, q in SLOTS.items():
            k = np.where(SUBJ == s)[0]
            a[k] = rng.multinomial(q, lam[k] / lam[k].sum())
        r.append((overlap(n, a, True), overlap(n, a)))
    return [float(x) for x in np.mean(r, 0)]


def score_part(n, a, k):
    return dict(chapter=overlap(n * k, a * k, True), topic=overlap(n * k, a * k))


def main():
    hold = json.loads((ROOT / "data/holdout/papers.json").read_text(encoding="utf8"))["papers"]
    lock = json.loads(LOCK.read_text(encoding="utf8"))
    changed = [f for f, h in digest().items() if lock["sha256"][f] != h]
    if changed: print("NOTE: changed since freeze (scores below still use the frozen predictions):", changed)
    out = dict(frozen_at=lock["frozen_at"], years={}, rolling=[], calibration=[])
    pairs = []
    for y in (2025, 2026):
        a = np.zeros(len(TOPICS)); rows = hold[str(y)]
        for r in rows: a[TIDX[r["topic"]]] += 1
        n = np.zeros(len(TOPICS), int)
        for t, k in lock["years"][str(y)]["topics"].items(): n[TIDX[t]] = k
        lam = expected(y); now = score(y, a, lam=lam); pairs += list(zip(p_at_least(lam, 1), a > 0))
        ch, tp = ceiling(lam)
        rec = dict(chapter=overlap(n, a, True), topic=overlap(n, a), topic_seen=float(a[n > 0].sum() / a.sum()), ceiling_chapter=ch, ceiling_topic=tp,
                   baselines={k: score(y, a, lam=v) for k, v in baselines(y).items()}, subjects={})
        for s in SLOTS:
            k = SUBJ == s
            rec["subjects"][s] = dict(chapter=overlap(n * k, a * k, True), topic=overlap(n * k, a * k), topic_seen=float((a * k)[n > 0].sum() / (a * k).sum()))
        P, A = np.bincount(T2C, n, len(CHAPS)), np.bincount(T2C, a, len(CHAPS))
        rec["improved"] = dict(now, subjects={s: score_part(allocate(lam), a, SUBJ == s) for s in SLOTS})  # second version: not a blind test
        rec["chapters"] = [dict(id=c, name=load()[c].name, subject=load()[c].subject, predicted=int(P[i]), actual=int(A[i])) for i, c in enumerate(CHAPS) if P[i] or A[i]]
        rec["exact_chapters"] = int(sum(P[i] == A[i] for i in range(len(CHAPS)) if P[i] or A[i])); rec["within_one"] = int(sum(abs(P[i] - A[i]) <= 1 for i in range(len(CHAPS)) if P[i] or A[i]))
        # literal question matches
        texts = [r["text"] for r in rows if r.get("text")]
        if y == 2025:
            part = json.loads((ROOT / "data/holdout/labelled_2025_partial.json").read_text(encoding="utf8"))
            texts = [x["text"] + " " + " ".join(x["options"].values()) for x in part if len(x["text"]) > 25]
        Q = [q["q"] + " " + " ".join(q["options"]) for q in lock["years"][str(y)]["questions"]]
        B = [q["q"] + " " + " ".join(q["options"]) for q in corpus()["bank"]]
        V = tfidf(texts + Q + B); t, q, b = V[:len(texts)], V[len(texts):len(texts) + len(Q)], V[len(texts) + len(Q):]
        mq = [max((cos(x, z), j) for j, z in enumerate(q)) for x in t]; mb = [max(cos(x, z) for z in b) for x in t]
        rec["literal"] = dict(checked=len(texts), near_identical=sum(m[0] > .7 for m in mq), very_similar=sum(m[0] > .45 for m in mq), bank_near_identical=sum(m > .7 for m in mb))
        rec["examples"] = [dict(real=texts[i][:260], predicted=Q[j][:260], sim=round(s, 2)) for s, j, i in sorted(((s, j, i) for i, (s, j) in enumerate(mq)), reverse=True)[:6]]
        rec["questions"] = [dict(n=r["n"], chapter=topics()[r["topic"]][0].name, topic=topics()[r["topic"]][1].name, subject=topics()[r["topic"]][0].subject, hit=bool(n[TIDX[r["topic"]]])) for r in rows]
        out["years"][y] = rec
    # label audit: independent chapter tags exist for part of 2025
    clf_rows = [x for x in json.loads((ROOT / "data/holdout/labelled_2025_partial.json").read_text(encoding="utf8"))]
    mine = Counter(topics()[r["topic"]][0].id for r in hold["2025"]); theirs = Counter(yut_chapter(x["class"], x["slug"]) for x in clf_rows)
    out["label_audit"] = dict(independent_rows=len(clf_rows), consistent=sum(min(mine[c], k) for c, k in theirs.items()))
    # same 2026 paper labelled by the automatic classifier instead of by hand
    lab = json.loads((ROOT / "data/raw/labelled.json").read_text(encoding="utf8"))
    clf = Classifier().fit([x["text"] + " " + " ".join(x["options"].values()) + " " + x["explanation"][:400] for x in lab], [yut_chapter(x["class"], x["slug"]) for x in lab])
    a = np.zeros(len(TOPICS)); same = [0, 0]; m = 0
    for r in hold["2026"]:
        if not r.get("text"): continue
        c, t, _ = clf.predict(r["text"], topics()[r["topic"]][0].subject); a[TIDX[t]] += 1; m += 1
        same[0] += c == topics()[r["topic"]][0].id; same[1] += t == r["topic"]
    out["auto_label_2026"] = dict(rows=m, chapter_agree=same[0] / m, topic_agree=same[1] / m, **score(2026, a))
    ys, M = counts()
    for y in range(2016, 2025):
        out["rolling"].append(dict(year=y, **score(y, M[ys.index(y)]), baselines={k: score(y, M[ys.index(y)], lam=v) for k, v in baselines(y).items()}))
    for lo, hi in ((0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, .85), (.85, 1.01)):
        z = [(p, h) for p, h in pairs if lo <= p < hi]
        if z: out["calibration"].append(dict(lo=lo, hi=min(hi, 1), n=len(z), predicted=float(np.mean([p for p, _ in z])), actual=float(np.mean([h for _, h in z]))))
    (ROOT / "data/backtest.json").write_text(json.dumps(out, ensure_ascii=False, indent=0, default=lambda x: x.item()), encoding="utf8")
    return out


if __name__ == "__main__":
    o = main()
    for y, r in o["years"].items():
        print(y, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k not in ("chapters", "improved", "baselines", "examples", "questions", "subjects")})
        print("   improved version (not blind)", {k: round(v, 3) for k, v in r["improved"].items() if k != "subjects"})
        for k, v in r["baselines"].items(): print("   ", k, {a: round(b, 3) for a, b in v.items()})
        print("   ", {s: {a: round(b, 2) for a, b in v.items()} for s, v in r["subjects"].items()})
        for e in r["examples"][:3]: print("    ~", e["sim"], e["real"][:110], "||", e["predicted"][:110])
    print(o["label_audit"], o["auto_label_2026"])
    for c in o["calibration"]: print(c)
