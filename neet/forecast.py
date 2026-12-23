"""Concept-level forecast of a future NEET paper.

For target year Y, using only papers with year < Y:
  1. every past paper is rescaled to today's 45/45/90 pattern and weighted by age (half_life years)
  2. chapter rate = weighted mean, blended with `chapter_prior` pseudo-years of a neutral paper
     (neutral = proportional to the square root of the chapter's number of topics)
  3. topic share  = share inside the chapter, blended with `topic_prior` pseudo-questions spread evenly
  4. chapters removed by NTA are zeroed from the year the change took effect (2024)
  5. N[topic] ~ Poisson(rate); the paper is filled greedily by P(N >= k), which maximises the expected
     number of questions landing on a concept that really appears.
Settings come from rolling-origin validation on 2015-2024 only (see tune()). 2025 and 2026 are left out
unless data/settings.json says {"use_verification_years": true}; then they inform 2027 and later only.
"""
from __future__ import annotations
import itertools, json, math
from functools import lru_cache
from pathlib import Path

import numpy as np

from .syllabus import SLOTS, load, topics

ROOT = Path(__file__).resolve().parent.parent
LAST_TRAIN_YEAR = 2024
SYLLABUS_CHANGE = 2024
PARAMS_FILE = ROOT / "data/params.json"
SETTINGS_FILE = ROOT / "data/settings.json"
DEFAULT = dict(half_life=5.0, topic_prior=10.0, chapter_prior=2.5)


@lru_cache
def corpus() -> dict:
    """Question history and bank. The answer explanations belong to others, so they sit in a file that is not published."""
    c = json.loads((ROOT / "data/corpus.json").read_text(encoding="utf8")); f = ROOT / "data/explanations.json"
    ex = json.loads(f.read_text(encoding="utf8")) if f.exists() else {}
    for q in c["bank"]: q["explanation"] = ex.get(q["id"], "")
    return c


TOPICS = list(topics())
TIDX = {t: i for i, t in enumerate(TOPICS)}
CHAPS = list(load())
T2C = np.array([CHAPS.index(topics()[t][0].id) for t in TOPICS])
SUBJ = np.array([topics()[t][0].subject for t in TOPICS])
ACTIVE = np.array([topics()[t][0].active for t in TOPICS])


@lru_cache
def counts() -> tuple[tuple[int, ...], np.ndarray]:
    h = corpus()["history"]
    years = tuple(sorted({x["year"] for x in h}))
    assert max(years) <= LAST_TRAIN_YEAR, "holdout data must never enter training"
    M = np.zeros((len(years), len(TOPICS)))
    for x in h:
        M[years.index(x["year"]), TIDX[x["topic"]]] += 1
    return years, M


@lru_cache
def params() -> dict:
    return {**DEFAULT, **(json.loads(PARAMS_FILE.read_text())["params"] if PARAMS_FILE.exists() else {})}


@lru_cache
def verification_counts() -> tuple[tuple[int, ...], np.ndarray]:
    """2025 and 2026, only when the owner has switched them on."""
    on = SETTINGS_FILE.exists() and json.loads(SETTINGS_FILE.read_text(encoding="utf8")).get("use_verification_years")
    if not on: return (), np.zeros((0, len(TOPICS)))
    papers = json.loads((ROOT / "data/holdout/papers.json").read_text(encoding="utf8"))["papers"]
    ys = tuple(sorted(int(y) for y in papers)); M = np.zeros((len(ys), len(TOPICS)))
    for i, y in enumerate(ys):
        for r in papers[str(y)]: M[i, TIDX[r["topic"]]] += 1
    return ys, M


def history(target: int) -> tuple[np.ndarray, np.ndarray]:
    """Years and rescaled counts that a forecast for `target` may use."""
    years, M = counts(); X = [(y, r) for y, r in zip(years, M) if y < target]
    if target > 2026: X += list(zip(*verification_counts()))
    return np.array([y for y, _ in X]), np.array([scaled(r) for _, r in X])


def expected(target: int, p: dict | None = None) -> np.ndarray:
    """Expected number of questions per topic in the target year's paper."""
    p = p or params()
    ys, X = history(target)
    w = 0.5 ** ((ys.max() - ys) / p["half_life"])
    past = w @ X
    mask = ACTIVE if target >= SYLLABUS_CHANGE else np.ones_like(ACTIVE)
    size = np.bincount(T2C, minlength=len(CHAPS)); chap = np.bincount(T2C, past, len(CHAPS))
    lam = np.zeros(len(TOPICS))
    for s, slots in SLOTS.items():
        k = (SUBJ == s) & mask; cs = np.unique(T2C[k])
        neutral = np.zeros(len(CHAPS)); neutral[cs] = np.sqrt(size[cs]); neutral *= slots / neutral.sum()
        rate = (chap + p["chapter_prior"] * neutral) / (w.sum() + p["chapter_prior"])
        share = (past + p["topic_prior"] / size[T2C]) / (chap + p["topic_prior"])[T2C]
        lam[k] = (rate[T2C] * share)[k]
        lam[k] *= slots / lam[k].sum()
    return lam


def p_at_least(lam: np.ndarray, k: int) -> np.ndarray:
    c = sum(np.exp(-lam) * lam ** j / math.factorial(j) for j in range(k))
    return 1 - c


def allocate(lam: np.ndarray, slots=SLOTS) -> np.ndarray:
    n = np.zeros(len(lam), int)
    for s, q in slots.items():
        cells = sorted(((p, i) for k in range(1, 9) for i, p in enumerate(p_at_least(lam, k)) if SUBJ[i] == s), reverse=True)
        for _, i in cells[:q]:
            n[i] += 1
    return n


def overlap(pred: np.ndarray, actual: np.ndarray, by_chapter=False) -> float:
    if by_chapter:
        pred, actual = np.bincount(T2C, pred, len(CHAPS)), np.bincount(T2C, actual, len(CHAPS))
    return float(np.minimum(pred, actual).sum() / actual.sum())


def scaled(row: np.ndarray) -> np.ndarray:
    out = np.zeros(len(row))
    for s, q in SLOTS.items():
        k = SUBJ == s
        out[k] = row[k] * q / max(row[k].sum(), 1)
    return out


def score(target: int, actual: np.ndarray, p=None, lam=None) -> dict:
    n = allocate(expected(target, p) if lam is None else lam)
    a = scaled(actual)
    return dict(chapter=overlap(n, a, True), topic=overlap(n, a),
                topic_seen=float(a[n > 0].sum() / a.sum()))


def baselines(target: int) -> dict[str, np.ndarray]:
    years, M = counts()
    use = [i for i, y in enumerate(years) if y < min(target, LAST_TRAIN_YEAR + 1)]
    mask = ACTIVE if target >= SYLLABUS_CHANGE else np.ones_like(ACTIVE)
    uni = mask / np.bincount(T2C, mask, len(CHAPS)).clip(1)[T2C]
    return {"Every chapter equal": scaled(uni.astype(float)), "Copy last paper": scaled(M[use[-1]] * mask),
            "Plain average": scaled(np.mean([scaled(M[i]) for i in use], 0) * mask)}


def likelihood(lam: np.ndarray, actual: np.ndarray) -> float:
    """Poisson log-likelihood per question: rewards honest probabilities, not only lucky hits."""
    k = lam > 0; l = np.maximum(lam[k], 1e-3)
    return float((scaled(actual)[k] * np.log(l) - l).sum() / sum(SLOTS.values()))


def tune(years_eval=range(2015, 2025)) -> dict:
    years, M = counts()
    best = None
    for h, tp, cp in itertools.product((3, 5, 8, 15, 50), (1, 4, 10, 20), (0.3, 1, 2.5)):
        p = dict(half_life=float(h), topic_prior=float(tp), chapter_prior=float(cp)); r = []
        for y in years_eval:
            a, lam = M[years.index(y)], expected(y, p); x = score(y, a, lam=lam)
            r.append((x["chapter"] + x["topic"]) / 2 + likelihood(lam, a))
        if best is None or np.mean(r) > best[0] + 1e-9: best = (float(np.mean(r)), p)
    PARAMS_FILE.write_text(json.dumps(dict(params=best[1], objective=round(best[0], 4),
                                           tuned_on=[min(years_eval), max(years_eval)]), indent=1))
    params.cache_clear()
    return best


if __name__ == "__main__":
    print(tune())
    years, M = counts()
    rows = {"Model": [score(y, M[years.index(y)]) for y in range(2016, 2025)]}
    for b in baselines(2024):
        rows[b] = [score(y, M[years.index(y)], lam=baselines(y)[b]) for y in range(2016, 2025)]
    for k, r in rows.items():
        print(f"{k:22}", {m: round(float(np.mean([x[m] for x in r])), 3) for m in r[0]}, [round(x["topic"], 2) for x in r])
