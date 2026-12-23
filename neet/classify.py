"""Concept classifier: question text -> (chapter, topic).

Log-linear blend of (a) complement-style multinomial NB trained on chapter-labelled past
questions and (b) IDF-weighted matches against the taxonomy's signature terms. (b) covers
chapters for which no labelled examples exist and decides the topic inside a chapter.
"""
from __future__ import annotations
import math
import re
from collections import Counter, defaultdict

import numpy as np

from .syllabus import load, topics

STOP = set("the of and is are in to a an for by with which following be from as on at it its that this "
           "one or not correct statement statements given below option options select choose answer both "
           "incorrect true false will has have was were can between when if then than into their respectively "
           "ii iii iv sol ans solution hence therefore so we".split())


def norm(t: str) -> str:
    t = t.lower().replace("’", "'").replace("–", "-").replace("−", "-")
    t = re.sub(r"\\(?:mathrm|text|mathbf|rm)\b", " ", t)
    t = re.sub(r"\\[a-z]+|[\\{}$^_]", " ", t)
    return re.sub(r"\s+", " ", t)


def toks(t: str) -> list[str]:
    w = [x[:9] for x in re.findall(r"[a-z][a-z0-9'+-]+", norm(t)) if x not in STOP]
    return w + [a + "_" + b for a, b in zip(w, w[1:])]


def _hit(term: str, t: str) -> bool:
    """Short terms must match a whole word; longer ones match as word prefixes."""
    i = t.find(term)
    while i >= 0:
        j = i + len(term)
        if (i == 0 or not t[i - 1].isalnum()) and (len(term) > 4 or j == len(t) or not t[j].isalnum()):
            return True
        i = t.find(term, i + 1)
    return False


class Classifier:
    _seen: dict = {}    # term scores do not depend on training, so every classifier shares them
    topic_model = None  # learned topic weights; without them only signature terms decide the topic

    def __init__(self, kw_weight: float = 2.2, alpha: float = 0.1, nb_temp: float = 0.4):
        self.kw_weight, self.alpha, self.nb_temp = kw_weight, alpha, nb_temp
        self.chapters = list(load().values())
        self._memo: dict = {}
        self.cidx = {c.id: i for i, c in enumerate(self.chapters)}
        df = Counter(t for c in self.chapters for t in {x for tp in c.topics for x in tp.terms})
        # each distinct term once, with the topics it points to: one fast substring scan per question
        self.offsets = np.cumsum([0] + [len(c.topics) for c in self.chapters])
        self.index: dict[str, list] = defaultdict(list)
        for i, c in enumerate(self.chapters):
            for j, tp in enumerate(c.topics):
                for x in tp.terms:
                    self.index[x].append((self.offsets[i] + j, (1 + 0.12 * min(len(x), 14)) / df[x]))

    def fit(self, texts: list[str], labels: list[str]) -> "Classifier":
        self._memo.clear()
        counts = [Counter() for _ in self.chapters]
        for t, l in zip(texts, labels):
            counts[self.cidx[l]].update(set(toks(t)))
        for c, chap in zip(counts, self.chapters):       # signature terms act as pseudo-documents
            for tp in chap.topics:
                for term in tp.terms:
                    for w in toks(term):
                        c[w] += 1.0
        vocab = Counter()
        for c in counts:
            vocab.update(c)
        self.vocab = {w: i for i, (w, n) in enumerate(vocab.items()) if n >= 2 or "_" not in w}
        self.vocab = {w: i for i, w in enumerate(self.vocab)}
        M = np.full((len(self.chapters), len(self.vocab)), self.alpha)
        for i, c in enumerate(counts):
            for w, n in c.items():
                if w in self.vocab:
                    M[i, self.vocab[w]] += n
        P = M / M.sum(1, keepdims=True)
        self.W = np.log(P) - np.log(P.mean(0, keepdims=True))
        return self

    def fit_topics(self, texts: list[str], labels: list[str]) -> "Classifier":
        """Learn which words mark each topic, so questions without a signature term are not dumped on topic 0."""
        C, N = defaultdict(Counter), Counter()
        for t, y in zip(texts, labels):
            C[y].update(set(toks(t))); N[y] += 1
        for y, (_, tp) in topics().items():
            for w in toks(tp.name + " " + " ".join(tp.terms)): C[y][w] += 1
        self.topic_model = (C, N, {t: math.log(sum(C[t].values()) + 900) for t in topics()})
        return self

    def _topic_nb(self, chapter, text: str) -> np.ndarray:
        if self.topic_model is None:
            return np.zeros(len(chapter.topics))
        C, N, Z = self.topic_model; ids = [t.id for t in chapter.topics]; w = set(toks(text))
        used = [x for x in w if any(C[t][x] for t in ids)]
        s = np.array([sum(math.log(C[t][x] + 0.3) for x in used) - len(used) * Z[t] + 0.5 * math.log(N[t] + 1) for t in ids])
        return (s - s.max()) / math.sqrt(len(w) + 4)

    def _kw(self, text: str) -> list[np.ndarray]:
        if text in self._seen: return self._seen[text]
        t = norm(text); v = np.zeros(self.offsets[-1])
        for x, where in self.index.items():
            if x in t and _hit(x, t):
                for j, w in where: v[j] += w
        self._seen[text] = [v[a:b] for a, b in zip(self.offsets, self.offsets[1:])]
        return self._seen[text]

    def scores(self, text: str):
        ids = [self.vocab[w] for w in set(toks(text)) if w in self.vocab]
        nb = self.W[:, ids].sum(1) / math.sqrt(len(ids) + 4) if ids else np.zeros(len(self.chapters))
        kw = self._kw(text)
        flat = np.concatenate(kw); at = self.offsets[:-1]
        k = 0.65 * np.maximum.reduceat(flat, at) + 0.35 * np.add.reduceat(flat, at)
        return self.nb_temp * nb * 4 + self.kw_weight * np.sqrt(k), kw

    def predict(self, text: str, subject: str | None = None, chapter: str | None = None):
        s, kw = self._memo.get(text) or self._memo.setdefault(text, self.scores(text))
        if chapter is None:
            m = np.array([subject is None or c.subject == subject for c in self.chapters])
            i = int(np.where(m, s, -1e9).argmax())
        else:
            i = self.cidx[chapter]
        k = kw[i] + self._topic_nb(self.chapters[i], text)
        return self.chapters[i].id, self.chapters[i].topics[int(k.argmax())].id, float(s[i])
