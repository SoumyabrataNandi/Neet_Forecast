"""Build data/corpus.json from data/raw. Refuses any row from the sealed holdout years."""
from __future__ import annotations
import hashlib, inspect, json, re, sys, zlib
from concurrent.futures import ProcessPoolExecutor
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from .classify import Classifier, norm, toks
from .syllabus import load

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data/raw", ROOT / "data/corpus.json"
LAST_TRAIN_YEAR = 2024  # 2025 and 2026 are verification-only

YUT = {  # chapter names in the labelled source that differ from ours
    "the living world": "B-the-living-world", "human health and diseases": "B-human-health-and-disease",
    "organisms and population": "B-organisms-and-populations", "biodiversity and its conservation": "B-biodiversity-and-conservation",
    "biotechnology principle and processes": "B-biotechnology-principles-and-processes",
    "cell the unit of life": "B-cell-the-unit-of-life",
    "classification of elements and periodicity in properties": "C-classification-of-elements-and-periodicity",
}


def yut_chapter(cls: str, slug: str) -> str:
    n = slug.replace("-", " ")
    if n in YUT:
        return YUT[n]
    if slug == "biomolecules" and cls[0] == "C":
        return "C-biomolecules-chemistry"
    cid = cls[0] + "-" + slug
    if cid in load():
        return cid
    raise KeyError(cid)


def fix_math(t: str) -> str:
    t = re.sub(r"\\+([()\[\]])", r"\\\1", t)
    t = re.sub(r"\\\\(?=[A-Za-z])", r"\\", t)
    return re.sub(r"[ \t]+", " ", t).strip()


def clean(t: str) -> str:
    t = re.sub(r"[\[(]\s*(?:NEET|AIPMT|Re-?NEET)?[^\])]{0,18}20[012]\d[^\])]{0,10}[\])]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def segment_pdf(path: Path) -> list[str]:
    import pymupdf
    t = "\n".join(p.get_text(sort=False) for p in pymupdf.open(path))
    m = [(x.start(), x.end(), int(x.group(1) or x.group(2))) for x in
         re.finditer(r"(?m)^[ \t]*(?:Q\.?[ ]*(\d{1,3})\b[ \t]*\.?|(\d{1,3})[ \t]*[.)](?=\s))[ \t]*", t)]
    chains, used = [], -1
    while True:
        if len(m) < 15:
            break
        best, prev = [1.0] * len(m), [-1] * len(m)
        for i in range(len(m)):
            for j in range(max(0, i - 60), i):
                st = m[i][2] - m[j][2]
                v = best[j] + 1 - 0.3 * (st - 1)
                if 1 <= st <= 4 and v > best[i]:
                    best[i], prev[i] = v, j
        i = max(range(len(m)), key=best.__getitem__)
        if best[i] < 15:
            break
        ch = []
        while i >= 0:
            ch.append(m[i]); i = prev[i]
        ch.reverse(); chains.append(ch)
        m = [x for x in m if x[0] > ch[-1][0] or x[0] < ch[0][0]]
    qs = sorted(x for c in chains for x in c)
    return [t[a[1]:b[0]] for a, b in zip(qs, qs[1:] + [(len(t),) * 3])]


def cached(name: str, files: list[Path], funcs: list, make):
    """Reuse a slow extraction until its input files or its code change."""
    h = hashlib.sha256()
    for f in files: h.update(f.name.encode()); h.update(f.read_bytes())
    for f in funcs: h.update(inspect.getsource(f).encode())
    path = ROOT / f"data/cache/{name}.json"
    if path.exists():
        c = json.loads(path.read_text(encoding="utf8"))
        if c["key"] == h.hexdigest(): return c["value"]
    value = make(); path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(dict(key=h.hexdigest(), value=value), ensure_ascii=False), encoding="utf8")
    return json.loads(path.read_text(encoding="utf8"))["value"]


def text_key(t: str) -> str:
    return hashlib.sha1(re.sub(r"\W+", "", t.lower()).encode()).hexdigest()[:16]


# Exam-hall rules are numbered like questions in the PDFs; they are not questions.
RULES = re.compile(r"invigilator|test booklet|answer sheet|admission card|rough work|calculator is|for this booklet|"
                   r"examination hall|each question carries|particulars on this page|rules and regulations", re.I)


def tidy(q: str) -> str:
    """Remove scan artefacts that do not change the meaning."""
    q = re.sub(r"^\\\(\s*\d+\s*\\quad\s*(\d*)\s*\\\)", r"\1", q)                      # stray question number inside math
    q = re.sub(r"\\\(\s*\\q?quad\s*\\\)", "______", q)
    if re.search(r"\(1\).+\(2\).+\(3\).+\(4\)", q):                               # options repeated in the stem
        q = re.sub(r"\s*\(1\).+\(2\).+\(3\).+\(4\).*$", "", q)
    q = re.sub(r"^Section\s*-?\s*[AB]\s*\([^)]*\)\s*", "", q)                       # section heading glued to the question
    return q.strip()


MISSING = re.compile(r"\(a\)\s*\(b\)\s*\(c\)\s*\(d\)\s*\(|\bgiven (?:electrical|compound|circuit|network|structure|reaction|figure|below compound|molecule|arrangement|set-?up)|"
                     r"(?:following|given) (?:reactions?|conversion|sequence|compounds?(?:/species)?|structures?|circuit)[^:.?]{0,40}[:.?]?\s*(?:identify|the product|product|is|are|what|i\.\s*ii\.)?[^=>→]{0,70}$|"
                     r"\bi\.\s*ii\.|\bA\.\s*B\.\s*C\.|\ba\.\s*b\.\s*c\.|(?:codes?|value|is|are|of|a|an|the|by|to)\s*[,;:]\s*(?:its|given|the colour)|"
                     r"\b(?:is|are|of|codes is)\s+(?:Ω|\\\(\s*\\Omega)|\bof an? ,|\bfor ideal \?|\bfollowing s\b|\bthese s\b|\bof the is\b", re.I)


# Damage and removed-syllabus material found when reading whole papers by eye.
DAMAGED = re.compile(r"consider the reactions?\s*:\s*identify|equimolar s\b|length\s*/\s|e\s*\^\s*\{\s*-\s*R\s*t\s*2\s*L|-<|\bb\.\s*II\.|"
                     r"\(Function\)\s*\(Part|gout muscular|ZSM-5|zeolite|analgesic|antacid|tranquil|antihistamine|"
                     r"antiseptic|detergents? (?:is|are)|artificial sweeten", re.I)


def usable(q: str, opts: list[str]) -> bool:
    """Can this be shown as a self-contained text question?"""
    l = q.lower(); both = q + " " + " ".join(opts)
    if re.search(r"\.png|\.jpe?g|image_|\\begin|\\hline|\\\$|\\xrightarrow\s*\[[^\]]*\]\s*\{[^}]*\}\s*\(|\\\[\s*\\xrightarrow", both) or MISSING.search(q) or DAMAGED.search(both):
        return False
    if re.search(r"\\(?:mathrm|frac|Delta|times)", re.sub(r"\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]", "", both)):
        return False  # broken math delimiters
    if len(opts) != 4 or any(not o.strip() for o in opts) or len({norm(o) for o in opts}) < 4 or len(q) < 18:
        return False
    if re.search(r"figure|diagram|shown|graph|sketch|circuit given|following circuit|structure given|picture|"
                 r"the plot|\bplot of|given below is|identify the (?:structure|part)|\[image|!\[|<img|labelled|marked", l + " ".join(opts).lower()):
        return False
    if re.search(r"match|column|list\s*-?\s*i\b", l) and len(q) < 160:
        return False
    if re.search(r"consider (?:the )?following|following (?:statements|features|reaction|compound)", l) and len(q) < 90 and \
            re.search(r"^\W*\(?[a-e]\)?\W*(?:,|and|only|&)", " ".join(opts).lower()):
        return False
    if re.search(r"ans\s*[:.]|solution", " ".join(opts).lower()):
        return False
    if re.search(r"(?:reaction|product|compound|structure)s?\W*(?:is|are)?\W*$", l) and len(q) < 60:
        return False
    return l.count("(") - l.count(")") < 3 and "\ufffd" not in q


def tfidf(texts):
    df, docs = Counter(), [Counter(toks(t)) for t in texts]
    for d in docs:
        df.update(d.keys())
    n = len(docs); out = []
    for d in docs:
        v = {w: (1 + np.log(c)) * np.log(1 + n / df[w]) for w, c in d.items()}
        z = np.sqrt(sum(x * x for x in v.values())) or 1
        out.append({w: x / z for w, x in v.items()})
    return out


def cos(a, b):
    if len(a) > len(b): a, b = b, a
    return sum(x * b.get(w, 0) for w, x in a.items())


def build():
    lab = json.loads((RAW / "labelled.json").read_text(encoding="utf8"))
    archive = json.loads((RAW / "archive.json").read_text(encoding="utf8"))
    assert all(int(x["year"]) <= LAST_TRAIN_YEAR for x in lab + archive), "holdout year leaked into data/raw"
    for x in lab:
        x["cid"] = yut_chapter(x["class"], x["slug"])
    full = lambda x: x["text"] + " " + " ".join(x["options"].values())
    reviewed = json.loads((ROOT / "data/history_labels.json").read_text(encoding="utf8"))  # text key -> topic, or null = not a question
    lab_x, lab_y = [full(x) + " " + x["explanation"][:400] for x in lab], [x["cid"] for x in lab]
    clf = Classifier().fit(lab_x, lab_y)

    # ---- 1. exam history: one full paper per year -> (chapter, topic) of every question
    rows = [dict(year=int(x["year"]), subject=x["subject"], t=x["question"] + " " + " ".join(map(str, x["options"])))
            for x in archive if int(x["year"]) in (2016, 2017, 2018, 2019, 2020, 2021, 2023)]
    pdf_years = (2008, 2009, 2010, 2011, 2012, 2013, 2014, 2015, 2022, 2024)
    pdfs = [RAW / f"papers/{y}.pdf" for y in pdf_years]

    def read_pdfs():
        with ProcessPoolExecutor(4) as pool: return list(pool.map(segment_pdf, pdfs))
    names = ("Physics", "Chemistry", "Biology"); own = {s: [c.subject == s for c in clf.chapters] for s in names}
    for y, qs in zip(pdf_years, cached("segments", pdfs, [segment_pdf], read_pdfs)):
        S = np.array([[clf.scores(q)[0][own[s]].max() for s in names] for q in qs])
        for i, q in enumerate(qs[:200]):  # some PDFs repeat the numbering in a solutions section
            w = S[max(0, i - 6):i + 7].mean(0) + 0.5 * S[i]          # subjects come in blocks: smooth over neighbours
            rows.append(dict(year=y, subject=names[int(w.argmax())], t=q))
    n0 = len(rows)
    rows = [r for r in rows if not RULES.search(r["t"][:260]) and reviewed.get(text_key(r["t"]), "") is not None]
    print("history: dropped exam rules and unreadable rows", n0 - len(rows))

    lv = tfidf([full(x) for x in lab] + [r["t"] for r in rows]); lv, rv = lv[:len(lab)], lv[len(lab):]
    top = lambda v: sorted(v, key=v.get, reverse=True)[:8]
    linv = defaultdict(list)
    for i, v in enumerate(lv):
        for w in top(v): linv[w].append(i)

    def human_label(r, v):
        """Chapter from the labelled source when the same question appears there."""
        cand = Counter()
        for w in top(v): cand.update(linv[w])
        for j, _ in cand.most_common(8):
            if lab[j]["class"][0] == r["subject"][0] and cos(v, lv[j]) > 0.75: return lab[j]["cid"]

    for r, v in zip(rows, rv):
        r["topic"], r["how"], r["human"] = reviewed.get(text_key(r["t"])), "read", human_label(r, v)
    # learn from the reviewed questions, then tag the rest; confident tags teach the topic model
    read = [r for r in rows if r["topic"]]
    clf = Classifier().fit(lab_x + [r["t"] for r in read], lab_y + [r["topic"].split("/")[0] for r in read])
    sure = []
    for r in rows:
        if r["topic"]: continue
        c, tp, _ = clf.predict(r["t"], r["subject"], r["human"]); k = np.sort(clf._memo[r["t"]][1][clf.cidx[c]])
        if len(k) == 1 or k[-1] - k[-2] >= 1: sure.append((r["t"], tp))
    clf.fit_topics([r["t"] for r in read] + [t for t, _ in sure], [r["topic"] for r in read] + [t for _, t in sure])
    hist, seen = [], Counter()
    for r in rows:
        if not r["topic"]:
            _, r["topic"], _ = clf.predict(r["t"], r["subject"], r["human"]); r["how"] = "human chapter" if r["human"] else "auto"
        c = r["topic"].split("/")[0]
        hist.append(dict(year=r["year"], subject=load()[c].subject, chapter=c, topic=r["topic"], how=r["how"])); seen[r["year"]] += 1
    print("history labels", dict(Counter(h["how"] for h in hist)))
    # ---- 2. question bank: self-contained questions with verified answers
    bank = []
    for x in archive:
        bank.append(dict(year=int(x["year"]), subject=x["subject"], q=fix_math(clean(x["question"])),
                         o=[fix_math(str(o)) for o in x["options"]], a=int(x["answer"]), e="", src="archive", cid=None))
    for x in lab:
        a = "abcd".find(x["answer"].strip().lower()[:1]) if x["answer"].strip() else -1
        if x["images"] or x["tables"] or a < 0: continue
        bank.append(dict(year=int(x["year"]), subject={"P": "Physics", "C": "Chemistry", "B": "Biology"}[x["class"][0]],
                         q=clean(x["text"]), o=[clean(o) for o in x["options"].values()], a=a,
                         e=re.sub(r"^\s*(?:Solution|Sol|Ans)\s*[:.]\s*", "", x["explanation"]).strip(), src="labelled", cid=x["cid"]))
    from .keys import answer_index, load_keys
    from . import keys as K
    keys = cached("keys", sorted((RAW / "papers").glob("*.pdf")) + [Path(K.__file__)], [], lambda: load_keys(RAW))
    assert all(k[0] <= LAST_TRAIN_YEAR for k in keys)
    junk = re.compile(r"[\ue000-\uf8ff\ufffd]|www\.|NEET|AIPMT|Page|CODE|Corporate|Aakash|^\W*$")
    for y, q, o, a in keys:  # Biology text survives PDF extraction; formula-heavy subjects do not
        if y >= 2010 and max(map(len, o)) < 170 and len(q) < 600 and not junk.search(q + " ".join(o)) \
                and clf.predict(q + " " + " ".join(o))[0][0] == "B":
            bank.append(dict(year=y, subject="Biology", q=clean(q), o=[clean(x) for x in o], a=a, e="", src="paper", cid=None, key=True))
    for b in bank: b["q"] = tidy(b["q"])
    n0 = len(bank); bank = [b for b in bank if usable(b["q"], b["o"])]; print("self-contained", len(bank), "of", n0)
    active = np.array([c.active for c in clf.chapters])
    vec = tfidf([b["q"] + " " + " ".join(b["o"]) for b in bank])
    inv = defaultdict(list); keep = []; conflicts = 0
    for i, b in enumerate(bank):
        cand = Counter()
        for w in sorted(vec[i], key=vec[i].get, reverse=True)[:8]:
            cand.update(inv[w])
        dup = next((j for j, _ in cand.most_common(12) if bank[j]["subject"] == b["subject"] and cos(vec[i], vec[j]) > 0.8), None)
        if dup is None:
            keep.append(i); b["years"] = [b["year"]]
            for w in sorted(vec[i], key=vec[i].get, reverse=True)[:8]: inv[w].append(i)
            continue
        d = bank[dup]
        if b["year"] not in d["years"]: d["years"].append(b["year"])
        na = lambda z: re.sub(r"[^a-z0-9]", "", norm(z["o"][z["a"]]))
        if b["src"] != d["src"]:
            if na(b) == na(d):
                d["verified"] = True
                if not d["e"]: d["e"] = b["e"]
            elif cos(vec[i], vec[dup]) > 0.93: d["conflict"] = True; conflicts += 1
        d["cid"] = d["cid"] or b["cid"]
    # the same question may have been read by hand in the exam history
    df = Counter(w for v in vec for w in v); pin = defaultdict(list); pv = []
    for r in read:
        z = {w: (1 + np.log(c)) * np.log(1 + len(vec) / df[w]) for w, c in Counter(toks(r["t"])).items() if w in df}
        n = np.sqrt(sum(x * x for x in z.values())) or 1; pv.append({w: x / n for w, x in z.items()})
        for w in top(pv[-1]): pin[w].append(len(pv) - 1)

    def known(v):
        cand = Counter()
        for w in top(v): cand.update(pin[w])
        best = max(((cos(v, pv[j]), j) for j, _ in cand.most_common(8)), default=(0, 0))
        return read[best[1]]["topic"] if best[0] > 0.75 else None
    # gate every answer on the solved papers: agreement -> verified, disagreement -> dropped
    allv = tfidf([bank[i]["q"] + " " + " ".join(bank[i]["o"]) for i in keep] + [k[1] + " " + " ".join(k[2]) for k in keys])
    bv, kv = allv[:len(keep)], allv[len(keep):]
    kinv = defaultdict(list)
    for j, v in enumerate(kv):
        for w in sorted(v, key=v.get, reverse=True)[:8]: kinv[w].append(j)
    wrong_key = 0
    for i, v in zip(keep, bv):
        b, cand = bank[i], Counter()
        if b.get("key"): b["verified"] = True; continue
        for w in sorted(v, key=v.get, reverse=True)[:8]: cand.update(kinv[w])
        best = max(((cos(v, kv[j]), j) for j, _ in cand.most_common(8)), default=(0, 0))
        if best[0] < 0.7: continue
        k = answer_index(b["o"], keys[best[1]][2][keys[best[1]][3]])
        if k == b["a"]: b["verified"] = True; b["conflict"] = False
        elif k is not None: b["conflict"] = True; wrong_key += 1
    print("dropped: answer disagrees with solved paper", wrong_key)
    out = []; off = 0
    for i in keep:
        b = bank[i]
        if b.get("conflict"): continue
        t = b["q"] + " " + " ".join(b["o"]) + " " + b["e"][:300]
        c, tp, _ = clf.predict(t, b["subject"], b["cid"])
        seen_topic = known(vec[i])
        if seen_topic and load()[seen_topic.split("/")[0]].subject == b["subject"]: c, tp = seen_topic.split("/")[0], seen_topic
        elif b["cid"] is None:  # unlabelled: drop questions that look like a removed chapter, or match nothing
            kw = clf._memo[t][1]; own = np.array([ch.subject == b["subject"] for ch in clf.chapters])
            tot = np.array([k.sum() for k in kw]); mine = tot[clf.cidx[c]]
            if mine == 0 or (load()[c].active and tot[own & ~active].max(initial=0) >= mine):
                off += 1; continue
        out.append(dict(id=f"q{len(out):04d}", subject=b["subject"], chapter=c, topic=tp, years=sorted(b["years"]),
                        q=b["q"], options=b["o"], answer=b["a"], explanation=b["e"][:1200], verified=b.get("verified", False)))
    print("dropped: removed syllabus or unclear concept", off)
    (ROOT / "data/explanations.json").write_text(json.dumps({b["id"]: b["explanation"] for b in out if b["explanation"]}, ensure_ascii=False), encoding="utf8")
    public = [{k: v for k, v in b.items() if k != "explanation"} | dict(explained=bool(b["explanation"])) for b in out]
    OUT.write_text(json.dumps(dict(history=hist, bank=public), ensure_ascii=False), encoding="utf8")
    print("history", dict(sorted(seen.items()))); print("bank", len(out), Counter(b["subject"] for b in out),
          "verified", sum(b["verified"] for b in out), "answer conflicts dropped", conflicts, "explained", sum(bool(b["explanation"]) for b in out))


def crossval():
    lab = json.loads((RAW / "labelled.json").read_text(encoding="utf8"))
    X = [x["text"] + " " + " ".join(x["options"].values()) for x in lab]
    Y = [yut_chapter(x["class"], x["slug"]) for x in lab]
    key = [zlib.crc32(" ".join(sorted(set(toks(t)))[:12]).encode()) % 5 for t in X]  # near-identical repeats share a fold
    S = [{"P": "Physics", "C": "Chemistry", "B": "Biology"}[x["class"][0]] for x in lab]
    ok = Counter(); n = Counter(); conf = Counter()
    for f in range(5):
        tr = [i for i in range(len(X)) if key[i] != f]
        c = Classifier().fit([X[i] + " " + lab[i]["explanation"][:400] for i in tr], [Y[i] for i in tr])
        for i in (i for i in range(len(X)) if key[i] == f):
            p = c.predict(X[i], S[i])[0]; n[S[i]] += 1; ok[S[i]] += p == Y[i]
            if p != Y[i]: conf[(Y[i], p)] += 1
    print("chapter accuracy (5-fold):", {s: round(ok[s] / n[s], 3) for s in n}, round(sum(ok.values()) / sum(n.values()), 3))
    print(conf.most_common(14))


if __name__ == "__main__":
    crossval() if "cv" in sys.argv else build()
