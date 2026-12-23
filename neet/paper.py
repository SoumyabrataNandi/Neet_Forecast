"""Turn a concept forecast into a concrete 180-question paper."""
from __future__ import annotations
import random
from collections import defaultdict
from functools import lru_cache

import numpy as np

from .forecast import ACTIVE, LAST_TRAIN_YEAR, SUBJ, T2C, TIDX, TOPICS, allocate, corpus, expected, p_at_least
from .generate import make
from .ingest import cos, tfidf
from .syllabus import SLOTS, topics

GEN_SHARE = {"Physics": 0.4, "Chemistry": 0.25, "Biology": 0.0}
FIRST_YEAR, LAST_YEAR = 2021, 2035


@lru_cache
def bank():
    b = corpus()["bank"]
    return b, tfidf([x["q"] + " " + " ".join(x["options"]) for x in b])


@lru_cache(64)
def build_paper(year: int, variant: int = 0) -> list[dict]:
    if not FIRST_YEAR <= year <= LAST_YEAR:
        raise ValueError(f"year must be between {FIRST_YEAR} and {LAST_YEAR}")
    lam = expected(year); n = allocate(lam); rng = random.Random(f"{year}:{variant}")
    qs, vec = bank(); cutoff = min(year - 1, LAST_TRAIN_YEAR)
    pool = defaultdict(list)
    for i, q in enumerate(qs):
        yrs = [y for y in q["years"] if y <= cutoff]
        if yrs: pool[TIDX[q["topic"]]].append((i, yrs))
    used: set[int] = set(); out = []
    probs = {k: p_at_least(lam, k) for k in range(1, 9)}

    def value(i, yrs, group):
        q = qs[i]
        typical = np.mean([cos(vec[i], vec[j]) for j, _ in group[:40] if j != i]) if len(group) > 1 else 0
        return (0.9 * 0.5 ** ((cutoff - max(yrs)) / 5) + 0.25 * (len(yrs) - 1) + 2.0 * typical + 0.9 * q["verified"]
                + 0.15 * q["explained"] - 0.35 * (max(yrs) == year - 1) + 0.9 * rng.random())

    def take(t, chosen):
        group = [x for x in pool[t] if x[0] not in used]
        if not group: return None
        ranked = sorted(((value(i, y, pool[t]) - 1.5 * max([cos(vec[i], vec[j]) for j in chosen] or [0]), i, y) for i, y in group), reverse=True)
        return ranked[0][1], ranked[0][2]

    for s, slots in SLOTS.items():
        want = [(probs[k][t], int(t), k) for t in np.where((n > 0) & (SUBJ == s))[0] for k in range(1, n[t] + 1)]
        want.sort(reverse=True)
        budget = round(GEN_SHARE[s] * slots); rows = []; templates = set(); chosen = defaultdict(list)
        for p, t, k in want:
            item = None
            if budget and (k >= 2 or not pool[t] or rng.random() < GEN_SHARE[s]):
                m = make(TOPICS[t], rng)
                if m and m["template"] not in templates:
                    templates.add(m["template"]); budget -= 1
                    item = dict(m, id=None, source="new", years=[], verified=True); item.pop("template")
            if item is None:
                got, tt = take(t, chosen[t]), t
                if got is None:  # concept has no text-only question in the bank: nearest concept in the chapter, then subject
                    alt = [x for x in np.where((T2C == T2C[t]) & (SUBJ == s))[0]] + \
                          sorted(np.where((SUBJ == s) & (T2C != T2C[t]) & ACTIVE)[0], key=lambda x: -(lam[x] - n[x]))
                    for tt in alt:
                        got = take(tt, chosen[tt])
                        if got: break
                i, yrs = got; used.add(i); chosen[tt].append(i); q = qs[i]
                item = dict(id=q["id"], q=q["q"], options=q["options"], answer=q["answer"], explanation=q["explanation"], verified=q["verified"], source="past", years=yrs)
                if tt != t: p = float(probs[1][tt]); t = int(tt)
            c, tp = topics()[TOPICS[t]]
            rows.append(dict(item, subject=s, chapter=c.name, chapter_id=c.id, topic=tp.name, topic_id=tp.id, likelihood=round(float(p), 3)))
        order = {c: i for i, c in enumerate(dict.fromkeys(topics()[t][0].id for t in TOPICS))}
        rows.sort(key=lambda r: (order[r["chapter_id"]], -r["likelihood"]))
        out += rows
    for i, r in enumerate(out, 1): r["n"] = i
    return out
