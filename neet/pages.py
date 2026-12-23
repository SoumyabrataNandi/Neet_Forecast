"""Pictures of the textbook pages, stored in public/ncert and sent out with the website.

python -m neet.pages      download the chapters, draw their pages and line the highlights up with them

The chapters come from DIKSHA (diksha.gov.in), where NCERT publishes them under Creative Commons BY-NC-ND 4.0 (one
chapter under BY-ND 4.0). So they may be shown with credit, unchanged, and only while the website is not commercial.
The files on ncert.nic.in are the same books without that licence: use those for your own study, never here.
The licence of every chapter is checked again on each run, and a chapter without one of these two is refused.
"""
from __future__ import annotations
import collections, difflib, io, json, os, statistics, urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache

from .forecast import ROOT
from .ncert import DIR, PDF

OUT, INDEX, SAVED = ROOT / "public/ncert", ROOT / "data/ncert_pages.json", DIR / "diksha"
WIDTH, QUALITY = 1000, 40
SITE = "https://diksha.gov.in"
BOOKS = """do_31307360995984998412692 do_31307360996459315213259 do_31307361000887910413075 do_31307361001588326413385 do_31307360991884083212735
do_31307360993733836812154 do_31307360994716057613258 do_31307360994997043212822 do_31307360987577548812153 do_31307360987826585612731""".split()
ALLOWED = {"CC BY-NC-ND 4.0", "CC BY-ND 4.0"}
NAMES = {"chap-2": "kebo102"}       # the one chapter whose file has another name


@lru_cache
def index() -> dict:
    """Chapter file -> where it came from, its licence, its page sizes, and how far the highlights move."""
    try: return json.loads(INDEX.read_text(encoding="utf8"))
    except FileNotFoundError: return {}


def ready(files) -> bool:
    """Only the list is checked: on the website the pictures are not on the server's own disk."""
    return bool(index()) and all(f in index() for f in files)


def key(page: int, box) -> str: return f"{page}:" + ",".join(f"{v:.1f}" for v in box)


def fit(f: str, page: int, boxes: list) -> list:
    """Highlight boxes were measured on the ncert.nic.in file; give their place on the stored picture."""
    x = index()[f]
    if page >= len(x["shift"]): return []
    dx, dy = x["shift"][page]; out = []
    for b in boxes:
        moved = x["moved"].get(key(page, b), 0)
        if moved == 0: out.append([b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy])
        elif moved: out.append(moved)
    return out


# ---------- making the pictures ----------
def _get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r: return r.read()


def _chapters(wanted) -> dict[str, dict]:
    def leaves(n):
        if n.get("mimeType") == "application/pdf": yield n
        for c in n.get("children") or []: yield from leaves(c)
    found = {}
    for b in BOOKS:
        for l in leaves(json.loads(_get(f"{SITE}/api/course/v1/hierarchy/{b}"))["result"]["content"]):
            name = l["artifactUrl"].rsplit("/", 1)[-1][:-4]; f = NAMES.get(name, name)
            if f in wanted and l.get("license") in ALLOWED and l.get("copyright") == "NCERT": found[f] = dict(id=l["identifier"], url=l["artifactUrl"], licence=l["license"], year=l.get("copyrightYear"))
    if lost := [f for f in wanted if f not in found]: raise SystemExit(f"No openly licensed copy was found for: {', '.join(lost)}")
    return found


def _download(f: str, url: str):
    p = SAVED / f"{f}.pdf"
    if not p.exists(): t = p.with_suffix(".tmp"); t.write_bytes(_get(url)); t.replace(p)


def _shift(A, B) -> tuple[float, float] | None:
    """How far the text of a page moved, from the words that occur once on both copies."""
    ca, cb = (collections.Counter(w[4] for w in W) for W in (A, B)); at = {w[4]: w for w in B if cb[w[4]] == 1}
    P = [(w, at[w[4]]) for w in A if ca[w[4]] == 1 and w[4] in at]
    return (statistics.median(q[0] - p[0] for p, q in P), statistics.median(q[1] - p[1] for p, q in P)) if len(P) >= 5 else None


def _looks_alike(a, x, b, y) -> bool:
    """Some files spell their letters with private codes, so the words differ but the print is the same."""
    import numpy as np, pymupdf
    P, Q = (np.frombuffer((m := p.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=pymupdf.Rect(*r), colorspace=pymupdf.csGRAY, alpha=False)).samples, np.uint8).reshape(m.height, m.width).astype(float) for p, r in ((a, x), (b, y)))
    h, w = min(P.shape[0], Q.shape[0]) - 6, min(P.shape[1], Q.shape[1]) - 6
    if h < 6 or w < 6: return False
    mid = P[3:3 + h, 3:3 + w]        # allow for a pixel or three of drift
    return max((float(np.corrcoef(mid.ravel(), R.ravel())[0, 1]) for i in range(7) for j in range(7) if (R := Q[i:i + h, j:j + w]).shape == mid.shape and R.std() and mid.std()), default=0) >= 0.8


def _chapter(job) -> tuple[str, dict, int]:
    import pymupdf
    from PIL import Image
    f, boxes = job; old, new = pymupdf.open(PDF / f"{f}.pdf"), pymupdf.open(SAVED / f"{f}.pdf"); n = min(len(old), len(new))
    W = [(old[i].get_text("words"), new[i].get_text("words")) for i in range(n)]; S = [_shift(*w) for w in W]
    usual = tuple(statistics.median(s[k] for s in S if s) for k in (0, 1)); S = [s or usual for s in S]
    under = lambda ws, x0, y0, x1, y1: " ".join(w[4] for w in ws if x0 - 1 <= (w[0] + w[2]) / 2 <= x1 + 1 and y0 - 1 <= (w[1] + w[3]) / 2 <= y1 + 1)
    like = lambda a, b: difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
    moved = {}
    for page, box in boxes:
        if page >= n: moved[key(page, box)] = None; continue
        A, B = W[page]; dx, dy = S[page]; text = under(A, *box)
        there = (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)
        if like(text, under(B, *there)) >= 0.6 or _looks_alike(old[page], box, new[page], there): continue
        lines = [(l["bbox"], "".join(s["text"] for s in l["spans"]).strip()) for b in new[page].get_text("dict")["blocks"] for l in b.get("lines", [])]
        best = max(lines, key=lambda l: like(text, l[1]), default=None)
        moved[key(page, box)] = [round(v, 1) for v in best[0]] if best and like(text, best[1]) >= 0.6 else None     # not on the page any more: no highlight
    (OUT / f).mkdir(parents=True, exist_ok=True); size = 0
    for i in range(n):
        r = new[i].rect; z = WIDTH / r.width; p = new[i].get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csRGB, alpha=False); path = OUT / f / f"{i}.webp"
        Image.frombytes("RGB", (p.width, p.height), p.samples).save(path, "WEBP", quality=QUALITY, method=5); size += path.stat().st_size
    return f, dict(pages=[[round(new[i].rect.width, 1), round(new[i].rect.height, 1)] for i in range(n)], shift=[[round(v, 2) for v in s] for s in S], moved=moved), size


def build():
    from . import study
    if not study.has_images(): raise SystemExit("Set up the books first: python -m neet.ncert fetch, then python -m neet.ncert")
    T, books = study.links(); need = collections.defaultdict(set)
    for k in ("questions", "topics"):
        for r in T[k].values(): need[r["file"]] |= {(r["page"], tuple(b)) for b in r["boxes"]}
    SAVED.mkdir(parents=True, exist_ok=True); src = _chapters(books)
    with ThreadPoolExecutor(5) as ex: list(ex.map(lambda f: _download(f, src[f]["url"]), src))
    out, size, gone = {}, 0, 0
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
        for f, x, s in ex.map(_chapter, [(f, sorted(need[f])) for f in books]):
            out[f] = src[f] | x; size += s; gone += sum(v is None for v in x["moved"].values())
    INDEX.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    print(f"{len(out)} chapters, {sum(len(x['pages']) for x in out.values())} pages, {size / 1e6:.0f} MB. Highlight lines: {sum(map(len, need.values()))}, moved {sum(len(x['moved']) for x in out.values()) - gone}, dropped {gone}.")


if __name__ == "__main__": build()
