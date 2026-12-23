"""NCERT sources, focus map and revision list: joins the forecast, the question bank and the textbook links."""
from __future__ import annotations
import http.client, json, re, threading, time
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from functools import lru_cache

import numpy as np

from .forecast import ACTIVE, LAST_TRAIN_YEAR, ROOT, SUBJ, TIDX, TOPICS, corpus, expected, p_at_least
from . import pages as shelf
from .db import setting
from .ncert import BOOKS, DIR, FILES, FILE_OF, PDF
from .revision import notes
from .syllabus import load, topics

# Set by reading about 66 linked questions: from EXACT up the passage was nearly always the right one,
# from RELATED up usually the right section, below that not reliable enough to show.
EXACT, RELATED = 0.40, 0.25
MAP, MAP_KEYS = ROOT / "data/ncert_map.json", ("file", "page", "printed", "sec", "title", "score", "own", "boxes")
EDITION = "NCERT reprint 2025-26"


@lru_cache
def links():
    """The links as measured on the ncert.nic.in files."""
    try:
        return (json.loads((DIR / "links.json").read_text(encoding="utf8")), json.loads((DIR / "books.json").read_text(encoding="utf8")))
    except FileNotFoundError: pass
    try: m = json.loads(MAP.read_text(encoding="utf8"))
    except FileNotFoundError: return dict(questions={}, topics={}), {}
    row = lambda r: dict(zip(MAP_KEYS, r))
    return ({k: {i: row(r) for i, r in m[k].items()} for k in ("questions", "topics")},
            {f: dict(b, pages=b["sizes"] if len(b["sizes"]) > 1 else b["sizes"] * b["pages"]) for f, b in m["books"].items()})


@lru_cache
def _data():
    """The links, moved to where the same lines are on the stored page pictures."""
    T, books = links()
    if not books or not shelf.ready(books): return T, books
    move = lambda rows: {i: dict(r, boxes=shelf.fit(r["file"], r["page"], r["boxes"])) for i, r in rows.items()}
    return {k: move(T[k]) for k in ("questions", "topics")}, {f: dict(b, pages=shelf.index()[f]["pages"]) for f, b in books.items()}


def write_map():
    """The public version of the links: which page and section, and where on the page. No textbook text or images."""
    T, books = links()
    if not has_images(): raise SystemExit("Set up the books first: python -m neet.ncert fetch, then python -m neet.ncert")
    row = lambda r: [r[k] for k in MAP_KEYS[:-1]] + [[[round(v, 1) for v in b] for b in r["boxes"]]]
    size = lambda P: [P[0]] if all(p == P[0] for p in P) else P
    MAP.write_text(json.dumps({**{k: {i: row(r) for i, r in T[k].items()} for k in ("questions", "topics")},
                               "books": {f: dict(first=b["first"], heads=b["heads"], pages=len(b["pages"]), sizes=size(b["pages"]),
                                                 bytes=(PDF / f"{f}.pdf").stat().st_size) for f, b in books.items()}},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf8")


def has_images() -> bool:
    """Whether the textbook pages themselves are on this computer. They are never published or hosted."""
    return (DIR / "books.json").exists() and (DIR / "links.json").exists()


def ready() -> bool:
    return bool(_data()[1])


def _pct(r: dict) -> list[list[float]]:
    w, h = _data()[1][r["file"]]["pages"][r["page"]]
    return [[round(100 * x0 / w, 2), round(100 * y0 / h, 2), round(100 * (x1 - x0) / w, 2), round(100 * (y1 - y0) / h, 2)] for x0, y0, x1, y1 in r["boxes"]]


def _public(r: dict, level: str) -> dict:
    c = load()[FILES[r["file"]]]
    return dict(level=level, book=BOOKS[r["file"][:-2]][2], file=r["file"], chapter=c.name, page=r["page"], printed=r["printed"],
                sec=r["sec"], title=r["title"], boxes=_pct(r))


def good(r: dict | None) -> str | None:
    """How far a question link can be trusted; a match in another chapter needs the stronger score."""
    if not r or r["score"] < RELATED or (not r["own"] and r["score"] < EXACT): return None
    return "exact" if r["score"] >= EXACT else "related"


def topic_ref(tid: str) -> dict | None:
    r = _data()[0]["topics"].get(tid)
    return _public(r, "topic") if r else None


def ref(qid: str | None, tid: str) -> dict:
    if not ready(): return dict(level="off")
    r = _data()[0]["questions"].get(qid) if qid else None
    g = good(r); t = topic_ref(tid)
    if g == "related" and not t: g = None           # the books dropped this topic, so a loose match means nothing
    return _public(r, g) if g else t or dict(level="none")


def _landings(year: int):
    """(bank question, years before the target, link) for every question whose place in the book is known."""
    links = _data()[0]["questions"]; cut = min(year - 1, LAST_TRAIN_YEAR)
    for q in corpus()["bank"]:
        ys = [y for y in q["years"] if y <= cut]; r = links.get(q["id"]); g = good(r)
        if ys and g: yield q, ys, r, g


@lru_cache(16)
def focus(year: int) -> dict:
    """Shares each topic's expected questions over the pages and sections its past questions came from."""
    lam = expected(year); T, books = _data(); land = defaultdict(list)
    for q, ys, r, _ in _landings(year): land[q["topic"]].append((r, len(ys), max(ys)))
    sec = defaultdict(lambda: dict(expected=0.0, asked=0, last=0, topics=defaultdict(float))); page = defaultdict(float)
    outside = defaultdict(float)
    for i in np.where(ACTIVE)[0]:
        t = TOPICS[i]; rows = list(land[t]); tr = T["topics"].get(t)
        if not tr: outside[t] += float(lam[i]); continue       # not taught in the current books
        rows.append((tr, 1, 0))
        tot = sum(w for _, w, _ in rows)
        for r, w, last in rows:
            s = sec[r["file"], r["sec"]]; e = float(lam[i]) * w / tot
            s["expected"] += e; s["topics"][t] += e; page[r["file"], r["page"]] += e
            if last: s["asked"] += w; s["last"] = max(s["last"], last)
    chapters = []
    for f, b in books.items():
        c = load()[FILES[f]]; n = len(b["pages"]); heads = {h["s"]: h for h in b["heads"]}
        S = []
        for (ff, s), v in sec.items():
            if ff != f: continue
            h = heads.get(s)
            S.append(dict(s=s, t=h["t"] if h else "Introduction", page=h["p"] if h else 0, printed=(h["p"] if h else 0) + b["first"],
                          expected=round(v["expected"], 2), asked=v["asked"], last=v["last"],
                          topics=[topics()[t][1].name for t in sorted(v["topics"], key=lambda t: -v["topics"][t])[:3]]))
        S.sort(key=lambda s: -s["expected"])
        chapters.append(dict(file=f, id=c.id, name=c.name, subject=c.subject, book=BOOKS[f[:-2]][2], first=b["first"], last=b["first"] + n - 1,
                             expected=round(sum(s["expected"] for s in S), 2), asked=sum(s["asked"] for s in S), sections=S,
                             heat=[round(page[f, p], 2) for p in range(n)]))
    return dict(year=year, edition=EDITION, chapters=chapters,
                outside=[dict(name=topics()[t][1].name, chapter=topics()[t][0].name, subject=topics()[t][0].subject, expected=round(v, 2)) for t, v in sorted(outside.items(), key=lambda x: -x[1])])


@lru_cache(64)
def chapter(year: int, f: str) -> dict:
    """One textbook chapter: pages and the passages that past papers were set from."""
    b = _data()[1][f]; marks = defaultdict(list)
    for q, ys, r, g in _landings(year):
        if r["file"] != f or g != "exact": continue
        m = next((m for m in marks[r["page"]] if any(x in m["raw"] for x in r["boxes"]) or (not r["boxes"] and m["sec"] == r["sec"])), None)
        if not m: m = dict(raw=[], qs=[], sec=r["sec"]); marks[r["page"]].append(m)
        m["raw"] += [x for x in r["boxes"] if x not in m["raw"]]
        m["qs"].append(dict(q=q["q"], a=q["options"][q["answer"]], years=ys, topic=topics()[q["topic"]][1].name))
    lam = expected(year); T = _data()[0]["topics"]; pages = []
    for i, (w, h) in enumerate(b["pages"]):
        ms = [dict(kind="asked", sec=m["sec"], boxes=_pct(dict(file=f, page=i, boxes=m["raw"])), n=sum(len(q["years"]) for q in m["qs"]), qs=m["qs"]) for m in marks[i]]
        for t, r in T.items():
            if r["file"] == f and r["page"] == i and lam[TIDX[t]] >= 0.5 and not any(x in m["raw"] for m in marks[i] for x in r["boxes"]):
                ms.append(dict(kind="concept", sec=r["sec"], boxes=_pct(r), topic=topics()[t][1].name, expected=round(float(lam[TIDX[t]]), 1)))
        pages.append(dict(printed=i + b["first"], ratio=round(w / h, 4), marks=ms))
    return dict(next(c for c in focus(year)["chapters"] if c["file"] == f), year=year, pages=pages)


@lru_cache(16)
def revise(year: int) -> dict:
    lam = expected(year); p1 = p_at_least(lam, 1); last = defaultdict(int); asked = defaultdict(int)
    for h in corpus()["history"]:
        if h["year"] < year and h.get("topic"): last[h["topic"]] = max(last[h["topic"]], h["year"]); asked[h["topic"]] += 1
    rows = []
    for t, ns in notes().items():
        i = TIDX[t]; c, tp = topics()[t]
        if not ACTIVE[i]: continue
        r = topic_ref(t)
        rows.append(dict(id=t, name=tp.name, chapter=c.name, chapter_id=c.id, subject=c.subject, klass=c.klass, expected=round(float(lam[i]), 2),
                         chance=round(float(p1[i]), 2), asked=asked[t], last=last[t], notes=ns, ref=r))
    return dict(year=year, topics=sorted(rows, key=lambda r: -r["expected"]))


def source() -> str:
    """Where the page viewer gets a page: a stored picture, NCERT's own file, or nowhere (NCERT_VIEWER=off)."""
    if not ready() or setting("NCERT_VIEWER") == "off": return ""
    return "image" if shelf.ready(_data()[1]) else "file"


HOST, PIECE = "ncert.nic.in", 1 << 20
_open: list[http.client.HTTPSConnection] = []       # connections that worked, kept for the next piece
_workers = ThreadPoolExecutor(12, thread_name_prefix="ncert")


def _connect() -> http.client.HTTPSConnection:
    """More than half of all new connections to NCERT never answer, and the rest are quick. So try each with a tiny question first."""
    c = http.client.HTTPSConnection(HOST, timeout=5)
    try: c.request("HEAD", "/textbook/pdf/kebo101.pdf", headers={"User-Agent": "Mozilla/5.0"}); r = c.getresponse(); r.read()
    except (OSError, http.client.HTTPException) as e: c.close(); raise ConnectionError(type(e).__name__) from None
    if r.status != 200: c.close(); raise ConnectionError(f"status {r.status}")
    return c


def _keep(done):
    if not done.cancelled() and not done.exception(): _open.append(done.result()) if len(_open) < 6 else done.result().close()


def _line() -> http.client.HTTPSConnection:
    """A connection that works: one kept from before, or the first of a few new ones to answer. The others are kept for later."""
    try: return _open.pop()
    except IndexError: pass
    going, why = set(), "no answer in time"
    for more, seconds in ((2, 0.6), (1, 0.6), (1, 0.8), (1, 0.8), (1, 1), (1, 1), (1, 3)):
        going |= {_workers.submit(_connect) for _ in range(more)}; until = time.monotonic() + seconds
        while going and (left := until - time.monotonic()) > 0:
            done, going = wait(going, left, FIRST_COMPLETED); good = [d for d in done if not d.exception()]
            why = next((str(d.exception()) for d in done if d.exception()), why)
            if good:
                for d in [*good[1:], *going]: d.add_done_callback(_keep)
                return good[0].result()
    raise ConnectionError(why)


def official(f: str, start: int, end: int) -> tuple[bytes, int, bool]:
    """Part of a chapter's PDF, read from NCERT's website at this moment and passed on. Nothing is stored here.
    Browsers cannot read it from NCERT directly. Returns the bytes, the full size, and whether it is the edition the highlights were made for."""
    end = min(end, start + PIECE)
    why = ""
    for _ in range(3):               # a kept connection may have been closed at the other end
        c = _line()
        try:
            c.sock and c.sock.settimeout(3)
            c.request("GET", f"/textbook/pdf/{f}.pdf", headers={"Range": f"bytes={start}-{end - 1}", "User-Agent": "Mozilla/5.0"}); r = c.getresponse()
            if r.status != 206: r.read(0); raise ConnectionError(f"status {r.status}")
            data, size = r.read(), int(r.headers["Content-Range"].rpartition("/")[2])
        except (OSError, http.client.HTTPException, ValueError, TypeError) as e: why = str(e) if str(e).startswith("status ") else type(e).__name__; c.close(); continue
        _open.append(c)
        return data, size, size == _data()[1][f].get("bytes", size)
    raise ConnectionError(why)


def has_page(f: str, page: int) -> bool:
    return bool(re.fullmatch(r"[a-z]{4}\d{3}", f)) and f in _data()[1] and 0 <= page < len(_data()[1][f]["pages"])


if __name__ == "__main__":
    write_map(); print("Wrote", MAP.relative_to(ROOT))
