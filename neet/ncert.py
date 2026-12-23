"""Links questions and topics to the NCERT textbooks (book, section, printed page, exact lines).

    python -m neet.ncert fetch   download the official chapter PDFs from ncert.nic.in into data/ncert/pdf
    python -m neet.ncert         index them and link the question bank

A link is found by text overlap: every run of lines in the subject's books is scored against the question and its
correct answer, with a bonus for the question's own chapter. Weak matches are not shown as an exact source.
"""
from __future__ import annotations
import json, math, re, sys, time, urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

from .classify import norm, toks
from .syllabus import load, topics

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "data/ncert"; PDF = DIR / "pdf"
URL = "https://ncert.nic.in/textbook/pdf/{}.pdf"
BOOKS = {"kebo1": ("Biology", 11, "Biology, Class 11"), "lebo1": ("Biology", 12, "Biology, Class 12"),
         "keph1": ("Physics", 11, "Physics Part I, Class 11"), "keph2": ("Physics", 11, "Physics Part II, Class 11"),
         "leph1": ("Physics", 12, "Physics Part I, Class 12"), "leph2": ("Physics", 12, "Physics Part II, Class 12"),
         "kech1": ("Chemistry", 11, "Chemistry Part I, Class 11"), "kech2": ("Chemistry", 11, "Chemistry Part II, Class 11"),
         "lech1": ("Chemistry", 12, "Chemistry Part I, Class 12"), "lech2": ("Chemistry", 12, "Chemistry Part II, Class 12")}
_C = {  # our chapters in textbook order
    "kebo1": "the-living-world biological-classification plant-kingdom animal-kingdom morphology-of-flowering-plants anatomy-of-flowering-plants "
             "structural-organisation-in-animals cell-the-unit-of-life biomolecules cell-cycle-and-cell-division photosynthesis-in-higher-plants "
             "respiration-in-plants plant-growth-and-development breathing-and-exchange-of-gases body-fluids-and-circulation "
             "excretory-products-and-their-elimination locomotion-and-movement neural-control-and-coordination chemical-coordination-and-integration",
    "lebo1": "sexual-reproduction-in-flowering-plants human-reproduction reproductive-health principles-of-inheritance-and-variation "
             "molecular-basis-of-inheritance evolution human-health-and-disease microbes-in-human-welfare biotechnology-principles-and-processes "
             "biotechnology-and-its-applications organisms-and-populations ecosystem biodiversity-and-conservation",
    "keph1": "units-and-measurements motion-in-a-straight-line motion-in-a-plane laws-of-motion work-energy-and-power "
             "system-of-particles-and-rotational-motion gravitation",
    "keph2": "mechanical-properties-of-solids mechanical-properties-of-fluids thermal-properties-of-matter thermodynamics kinetic-theory oscillations waves",
    "leph1": "electric-charges-and-fields electrostatic-potential-and-capacitance current-electricity moving-charges-and-magnetism "
             "magnetism-and-matter electromagnetic-induction alternating-current electromagnetic-waves",
    "leph2": "ray-optics-and-optical-instruments wave-optics dual-nature-of-radiation-and-matter atoms nuclei semiconductor-electronics",
    "kech1": "some-basic-concepts-of-chemistry structure-of-atom classification-of-elements-and-periodicity "
             "chemical-bonding-and-molecular-structure chemical-thermodynamics equilibrium",
    "kech2": "redox-reactions organic-chemistry-basic-principles hydrocarbons",
    "lech1": "solutions electrochemistry chemical-kinetics d-and-f-block-elements coordination-compounds",
    "lech2": "haloalkanes-and-haloarenes alcohols-phenols-and-ethers aldehydes-ketones-and-carboxylic-acids amines biomolecules-chemistry"}
FILES = {f"{b}{i:02d}": BOOKS[b][0][0] + "-" + s for b, v in _C.items() for i, s in enumerate(v.split(), 1)}
FILE_OF = {c: f for f, c in FILES.items()}
CH_OFFSET = {"keph2": 7, "leph2": 8, "kech2": 6, "lech2": 5}   # Part II continues the numbering of Part I
FIX = {  # headings the PDF text gets wrong: file -> section -> title
    "kech202": {"8.1": "General introduction", "8.2": "Tetravalence of carbon: shapes of organic compounds", "8.3": "Structural representations of organic compounds",
                "8.4": "Classification of organic compounds", "8.4.2": "Homologous series", "8.5": "Nomenclature of organic compounds", "8.5.1": "The IUPAC system of nomenclature",
                "8.5.3": "Nomenclature of organic compounds having functional groups", "8.5.4": "Nomenclature of substituted benzene compounds", "8.6": "Isomerism",
                "8.6.1": "Structural isomerism", "8.6.2": "Stereoisomerism", "8.7": "Fundamental concepts in organic reaction mechanism", "8.7.1": "Fission of a covalent bond",
                "8.7.2": "Substrate and reagent", "8.7.3": "Electron movement in organic reactions", "8.7.4": "Electron displacement effects in covalent bonds", "8.7.5": "Inductive effect",
                "8.7.6": "Resonance structure", "8.7.7": "Resonance effect", "8.7.8": "Electromeric effect", "8.7.9": "Hyperconjugation", "8.7.10": "Types of organic reactions and mechanisms",
                "8.8": "Methods of purification of organic compounds", "8.8.1": "Sublimation", "8.8.2": "Crystallisation", "8.8.3": "Distillation", "8.8.4": "Differential extraction",
                "8.8.5": "Chromatography", "8.9": "Qualitative analysis of organic compounds", "8.9.1": "Detection of carbon and hydrogen", "8.9.2": "Detection of other elements",
                "8.10": "Quantitative analysis", "8.10.1": "Carbon and hydrogen", "8.10.2": "Nitrogen", "8.10.3": "Halogens", "8.10.4": "Sulphur"},
    "kech101": {"1.5.4": "Gay-Lussac's law of gaseous volumes"}, "kech103": {"3.6": "Electronic configurations and types of elements: s-, p-, d-, f-blocks"},
    "kech104": {"4.1.2": "Covalent bond", "4.1.3": "Lewis representation of simple molecules", "4.2.1": "Lattice enthalpy", "4.3.1": "Bond length", "4.3.4": "Bond order",
                "4.6.2": "Other examples of sp3, sp2 and sp hybridisation", "4.7.1": "Formation of molecular orbitals"},
    "kech105": {"5.2.2": "Enthalpy, H", "5.4": "Enthalpy change of a reaction", "5.6": "Spontaneity"}, "kech106": {"6.1": "Equilibrium in physical processes"},
    "kech201": {"7.3.1": "Types of redox reactions"}, "kech203": {"9.5.5": "Properties"},
    "lech105": {"5.3": "Nomenclature of coordination compounds"}, "lech102": {"2.8": ""}, "lech205": {"10.2.2": "Classification of proteins", "10.2.4": "Denaturation of proteins", "10.5": ("Nucleic acids", 16)},
    "lech204": {"9.7": "Preparation of diazonium salts"}, "lebo105": {"5.3": "RNA world", "5.10": "DNA fingerprinting"},
    "kebo114": {"14.2.1": "Respiratory volumes and capacities"}, "keph105": {"5.2": "Notions of work and kinetic energy: the work-energy theorem"},
    "keph102": {"2.4": "Kinematic equations for uniformly accelerated motion"}, "keph101": {"1.5": "Dimensional formulae and dimensional equations"},
    "keph204": {"11.7": ("Thermodynamic state variables and equation of state", 6)}, "leph105": {"5.2": "The bar magnet"}, "leph204": {"12.2": "Alpha-particle scattering and Rutherford's nuclear model"},
    "leph104": {"4.4": "Magnetic field due to a current element, Biot-Savart law"}, "leph103": {"3.11": "Cells in series and in parallel"}}
SPAN = 5          # lines per passage


def fetch():
    PDF.mkdir(parents=True, exist_ok=True)

    def one(f):
        path = PDF / f"{f}.pdf"
        for _ in range(4):
            if path.exists() and intact(path): return
            try:
                req = urllib.request.Request(URL.format(f), headers={"User-Agent": "Mozilla/5.0"})
                path.write_bytes(urllib.request.urlopen(req, timeout=300).read())
            except OSError: time.sleep(3)
        print("could not download", f)
    with ThreadPoolExecutor(3) as pool: list(pool.map(one, FILES))


def intact(path: Path) -> bool:
    return b"%%EOF" in path.read_bytes()[-2048:]


def chapter_no(f: str) -> int:
    return int(f[-2:]) + CH_OFFSET.get(f[:-2], 0)


def unspace(t: str) -> str:
    """'E Q U I L  I N' -> 'EQUIL IN': letterspaced headings."""
    if len(re.findall(r"\b\w\b", t)) > 6 and len(re.findall(r"\b\w{3,}", t)) < 2:
        t = " ".join(re.sub(r"\s", "", w) for w in re.split(r"\s{2,}", t))
    return re.sub(r"\s+", " ", t).strip()


def read_chapter(f: str) -> dict:
    """Pages with their lines (box + text), printed page numbers and section headings."""
    import pymupdf
    doc = pymupdf.open(PDF / f"{f}.pdf"); pages = []; votes = Counter(); num = chapter_no(f); heads = []
    for i, p in enumerate(doc):
        H, W = p.rect.height, p.rect.width; lines = []
        for bi, b in enumerate(p.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]):
            for l in b.get("lines", []):
                t = unspace("".join(s["text"] for s in l["spans"]))
                x0, y0, x1, y1 = l["bbox"]
                if not t or any(o["t"] == t and abs(o["b"][0] - x0) < 5 and abs(o["b"][1] - y0) < 5 for o in lines[-12:]): continue  # fake bold
                if re.fullmatch(r"\d{1,3}", t) and (y0 < 95 or y1 > H - 75 or x0 > W - 95 or x1 < 95): votes[int(t) - i] += 1
                if "Reprint 20" in t or re.fullmatch(r"\W*", t): continue
                s = max(l["spans"], key=lambda s: len(s["text"]))
                lines.append(dict(b=[round(v, 1) for v in (x0, y0, x1, y1)], t=t, g=bi, z=round(max((o["size"] for o in l["spans"] if re.search(r"\w", o["text"])), default=s["size"]), 1),
                                  k=bool(re.search(r"Bold|Demi|Tango|Black|Heavy", s["font"]))))
        for n, l in enumerate(lines):
            m = re.match(r"^(\d{1,2})\s?\.\s?(\d{1,2})(?:\s?\.\s?(\d{1,2}))?\b\.?\s*(.*)$", l["t"])
            if not m or int(m[1]) != num or not (l["k"] or l["z"] > 11.4): continue
            title = m[4]; y, x = l["b"][3], l["b"][0]; big = lambda o: (o["k"] or o["z"] > 11.4) and abs(o["z"] - l["z"]) < 1.2
            if not title:                            # number and title are separate pieces on one line
                side = sorted((o for o in lines if o is not l and big(o) and abs(o["b"][1] - l["b"][1]) < 5 and 0 < o["b"][0] - x < 90), key=lambda o: o["b"][0])
                if side: title, x, y = side[0]["t"], side[0]["b"][0], side[0]["b"][3]
            for _ in range(2):                       # wrapped title
                more = next((o for o in lines if o is not l and big(o) and -3 <= o["b"][1] - y < 7 and -6 < o["b"][0] - x < 60
                             and not re.match(r"^\d+\.\d", o["t"]) and len(o["t"]) < 45 and len(title) < 80), None)
                if not title or not more: break
                title += " " + more["t"]; y = more["b"][3]
            title = re.sub(r"\s+", " ", title).strip(" :.-")
            if 3 < len(title) < 120 and re.match(r"[A-Z‘'\"]|[a-z]-", title):
                sec = ".".join(x for x in m.groups()[:3] if x)
                if sec not in {h["s"] for h in heads}: heads.append(dict(s=sec, t=title, p=i, y=l["b"][1], x=l["b"][0]))
        pages.append(dict(w=round(W, 1), h=round(H, 1), lines=lines))
    top = votes.most_common(1)
    off = top[0][0] if top and top[0][1] >= 0.4 * len(doc) else None     # None: settled from the neighbouring chapters
    for h in heads:
        if h["t"].isupper(): h["t"] = nice(h["t"])
    for sec, title in FIX.get(f, {}).items():
        title, page = title if isinstance(title, tuple) else (title, None)
        h = next((h for h in heads if h["s"] == sec), None)
        if h and title: h["t"] = title
        elif h: heads.remove(h)
        else:
            i, l = next((i, l) for i, p in enumerate(pages) for l in p["lines"] if (i or l["b"][1] > 380) and (l["k"] or l["z"] > 11.4)
                        and (l["t"].startswith(sec) if page == i else page is None and re.match(re.escape(sec) + r"(?![.\d]\d|\d)", l["t"])))
            heads.append(dict(s=sec, t=title, p=i, y=l["b"][1], x=l["b"][0]))
    heads.sort(key=lambda h: [int(x) for x in h["s"].split(".")])
    return dict(pages=pages, first=off, heads=heads, votes=votes.most_common(3))


def settle_pages(idx: dict):
    """A chapter whose own numbers are unreadable starts where the previous one ends."""
    files = list(idx)
    for a, b in zip(files, files[1:]):
        if idx[b]["first"] is None:
            nxt = next((c for c in files[files.index(b) + 1:] if c[:-2] == b[:-2]), None)
            idx[b]["first"] = idx[nxt]["first"] - len(idx[b]["pages"]) if nxt and idx[nxt]["first"] else idx[a]["first"] + len(idx[a]["pages"])


def nice(t: str) -> str:
    t = t.lower().capitalize()
    return re.sub(r"\b(dna|rna|atp|ivf|hiv|aids|pcr|ph|emf|lcr|ecg|c4|c3|n-p-k|ohm|mendel|newton|kepler|kirchhoff|hooke|gauss|ampere|faraday|lenz|bernoulli|huygens|young|bohr|rutherford|de broglie)\b",
                  lambda m: m[0].upper() if len(m[0]) <= 4 and m[0] not in ("ohm", "lenz", "bohr") else m[0].title(), t)


def section_at(ch: dict, page: int, y: float, x: float = 0) -> dict | None:
    """The heading that a position falls under, following the text column by column."""
    w = ch["pages"][page]["w"]; col = lambda v: v > w * 0.46 if two_col(ch, page) else False
    pos = (page, col(x), y + 2); best = None; best_pos = (-1,)
    for h in ch["heads"]:
        if best_pos < (at := (h["p"], col(h["x"]), h["y"])) <= pos: best, best_pos = h, at
    return best


def two_col(ch, page) -> bool:
    p = ch["pages"][page]; L = [l for l in p["lines"] if len(l["t"]) > 25]
    across = sum(l["b"][0] < p["w"] * 0.4 and l["b"][2] > p["w"] * 0.62 for l in L)          # full-width lines rule columns out
    return bool(L) and sum(l["b"][0] > p["w"] * 0.46 for l in L) > 0.25 * len(L) and across < 0.25 * len(L)


@lru_cache
def index() -> dict:
    f = DIR / "index.json"
    return json.loads(f.read_text(encoding="utf8")) if f.exists() else {}


def skip_from(ch: dict) -> tuple[int, float]:
    """Summary and exercises repeat the chapter; prefer the explanation itself."""
    for i, p in enumerate(ch["pages"]):
        for l in p["lines"]:
            if i > 1 and re.fullmatch(r"(?i)\W*(summary|s u m m a r y|exercises?|e x e r c i s e s?)\W*", l["t"]): return i, l["b"][1]
    return len(ch["pages"]), 0


class Matcher:
    def __init__(self, idx: dict):
        self.idx = idx; self.P = defaultdict(list)      # subject -> passages
        for f, ch in idx.items():
            end = skip_from(ch)
            for i, p in enumerate(ch["pages"]):
                L = [l for l in p["lines"] if (i, l["b"][1]) < end]
                for n in range(0, max(1, len(L) - 1), 2):
                    w = L[n:n + SPAN]
                    # a passage stays inside one text column
                    w = [l for l in w if abs(l["b"][0] - w[0]["b"][0]) < 0.3 * p["w"] and -4 <= l["b"][1] - w[0]["b"][1] < 100] if w else w
                    if sum(len(l["t"]) for l in w) > 60: self.P[FILES[f][0]].append((f, i, w))
        self.inv, self.idf = {}, {}
        for s, ps in self.P.items():
            inv = defaultdict(list)
            for j, (_, _, w) in enumerate(ps):
                for t in set(toks(re.sub(r"(\w)-\s", r"\1", " ".join(l["t"] for l in w)))): inv[t].append(j)
            self.inv[s] = {t: np.array(v) for t, v in inv.items()}
            self.idf[s] = {t: math.log(1 + len(ps) / len(v)) for t, v in inv.items()}
        self.chap = {s: np.array([FILES[f] for f, _, _ in ps]) for s, ps in self.P.items()}

    def find(self, subject: str, chapter: str, weights: dict[str, float]) -> dict | None:
        s = subject[0]
        if s not in self.P: return None
        score = np.zeros(len(self.P[s])); total = 0.0
        for t, w in weights.items():
            v = w * self.idf[s].get(t, 6.0 if "_" not in t else 0) * (0.5 if "_" in t else 1); total += v
            if t in self.inv[s]: score[self.inv[s][t]] += v
        score /= max(total, 1e-9)
        ranked = score * np.where(self.chap[s] == chapter, 1.45, 1.0); j = int(ranked.argmax())
        if score[j] <= 0: return None
        f, i, w = self.P[s][j]; ch = self.idx[f]
        hits = [l for l in w if set(toks(l["t"])) & {t for t, v in weights.items() if v >= 1 and self.idf[s].get(t, 0) > 2.5}] or w
        lo, hi = w.index(hits[0]), w.index(hits[-1]); w = w[lo:hi + 1]
        h = section_at(ch, i, w[0]["b"][1], w[0]["b"][0])
        return dict(file=f, page=i, printed=i + ch["first"], sec=h["s"] if h else "", title=h["t"] if h else "",
                    boxes=[l["b"] for l in w], text=" ".join(l["t"] for l in w)[:420], score=round(float(score[j]), 3), own=bool(FILES[f] == chapter))


def query(q: dict) -> dict[str, float]:
    """What to look for: the question, more strongly its correct answer, and lightly the explanation."""
    w: dict[str, float] = {}
    ans = q["options"][q["answer"]]
    if re.search(r"\b(?:only|both|statement|[A-E]\s*[-–]\s*(?:I|V|\d)|[(]?[a-e][)]?\s*(?:,|and))", ans) and len(ans) < 90: ans = ""
    for text, v in ((q.get("explanation", "")[:300], 0.35), (q["q"], 1.0), (ans, 1.7)):
        for t in toks(text): w[t] = max(w.get(t, 0), v)
    return {t: v for t, v in w.items() if not re.fullmatch(r"list|match|column|statement|assertion|reason|code|codes|\d+", t)}


@lru_cache
def topic_sections() -> dict[str, str]:
    out = {}
    for line in (Path(__file__).parent / "ncert_topics.txt").read_text(encoding="utf8").splitlines():
        if line and not line.startswith("#"):
            c, secs = line.split(":"); out |= {f"{c}/{i}": s for i, s in enumerate(secs.split())}
    return out


def section_ref(idx: dict, f: str, sec: str) -> dict:
    """The heading of a section and the first lines under it."""
    ch = idx[f]; h = next(h for h in ch["heads"] if h["s"] == sec); p = ch["pages"][h["p"]]
    L = sorted((l for l in p["lines"] if h["y"] - 4 <= l["b"][1] < h["y"] + 90 and (not two_col(ch, h["p"]) or abs(l["b"][0] - h["x"]) < 0.3 * p["w"])), key=lambda l: l["b"][1])[:6]
    return dict(file=f, page=h["p"], printed=h["p"] + ch["first"], sec=sec, title=h["t"], boxes=[l["b"] for l in L], text=" ".join(l["t"] for l in L)[:420], score=1.0, own=True)


def build():
    missing = [f for f in FILES if not (PDF / f"{f}.pdf").exists() or not intact(PDF / f"{f}.pdf")]
    if missing: sys.exit(f"missing or incomplete NCERT chapters: {missing}. Run: python -m neet.ncert fetch")
    with ProcessPoolExecutor(4) as pool: idx = dict(zip(FILES, pool.map(read_chapter, FILES)))
    settle_pages(idx)
    (DIR / "index.json").write_text(json.dumps(idx, ensure_ascii=False), encoding="utf8"); index.cache_clear()
    slim = {f: dict(first=c["first"], heads=[dict(s=h["s"], t=h["t"], p=h["p"]) for h in c["heads"]], pages=[[p["w"], p["h"]] for p in c["pages"]]) for f, c in idx.items()}
    (DIR / "books.json").write_text(json.dumps(slim, ensure_ascii=False), encoding="utf8")
    from .forecast import corpus
    m = Matcher(idx); out = dict(questions={}, topics={})
    for q in corpus()["bank"]:
        r = m.find(q["subject"], q["chapter"], query(q))
        if r: out["questions"][q["id"]] = r
    for tid, sec in topic_sections().items():
        if sec != "-": out["topics"][tid] = section_ref(idx, FILE_OF[tid.split("/")[0]], sec)
    (DIR / "links.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf8")
    print("chapters", len(idx), "sections", sum(len(c["heads"]) for c in idx.values()), "questions", len(out["questions"]), "topics", len(out["topics"]))


if __name__ == "__main__":
    if "fetch" in sys.argv: fetch()
    else: build()
