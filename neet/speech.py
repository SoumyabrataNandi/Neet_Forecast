"""The words on each textbook page, in reading order, so a browser can read the page aloud and mark the line it is on.

python -m neet.speech      write public/ncert/<chapter>/text.json from the DIKSHA files (run python -m neet.pages first)

Each page is a list of [sentence, [[x, y, width, height], ...]] with places in percent of the page. The words are NCERT's,
unchanged, under the same licence as the page pictures. Labels in figures, table cells and lone formulas are left out:
they make no sense when heard. A formula on a line of its own is announced instead.
"""
from __future__ import annotations
import collections, json, re
from concurrent.futures import ProcessPoolExecutor

from . import pages

EQUATION = "See the equation on the page."
SHORT = r"(?:Fig|Figs|Eq|Eqs|Ex|No|Nos|Sec|Dr|Mr|Mrs|St|vs|viz|cf|ca|approx|e\.g|i\.e|sp|Ref|Prof|[A-Z])"
END = re.compile(r"(?<=[.?!])[”’\")\]]*\s+(?=[A-Z(‘“\"•\d])|\s+(?=• )")


def _words(t: str) -> int: return len(re.findall(r"[A-Za-z]{2,}", t))


def _lines(page) -> list[dict]:
    import pymupdf
    out = []
    for b in page.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]:
        for l in b.get("lines", []):
            if abs(l["dir"][0] - 1) > 0.01: continue                # the watermark runs across the page
            t = ""; big = max((s["size"] for s in l["spans"]), default=0)
            for s in l["spans"]:
                x = s["text"]; up = s["flags"] & 1 and s["size"] < big * 0.95 and re.fullmatch(r"\s*[-–−+]?\s*\d{0,3}\s*[-–−+]?\s*", x) and x.strip() and re.search(r"[\w)\]]$", t)
                t += "^" + re.sub(r"\s", "", x).replace("–", "-").replace("−", "-") + " " if up else x
            t = re.sub(r"(?:\b\w ){4,}\w\b", lambda m: re.sub(r"(?<=[a-z])of(?=[A-Z])", " of ", m[0].replace(" ", "")), t)       # letters spread out to fill a line
            t = re.sub(r"[\x00-\x1f\ue000-\uf8ff\ufffd⊳▹►⊲◄]", " ", t.replace("\u00ad", "-")); t = re.sub(r"\s+", " ", t).strip()
            if t: out.append(dict(t=t, x0=l["bbox"][0], y0=l["bbox"][1], x1=l["bbox"][2], y1=l["bbox"][3], size=round(max(s["size"] for s in l["spans"] if s["text"].strip()), 1), bold=any(s["flags"] & 16 or re.search("Bold|Demi", s["font"]) for s in l["spans"]),
                               font=max(l["spans"], key=lambda s: len(s["text"].strip()))["font"], one=len({s["font"] for s in l["spans"] if s["text"].strip()}) == 1))
    # pieces of one printed line that the file keeps apart
    out.sort(key=lambda l: (round(l["y1"]), l["x0"])); joined: list[dict] = []
    for l in out:
        p = next((p for p in joined[-6:] if abs(p["y1"] - l["y1"]) < 2.5 and abs(p["size"] - l["size"]) < 1.6 and -2 <= l["x0"] - p["x1"] < 12), None)
        if p: p["t"] += " " + l["t"]; p["x1"] = l["x1"]; p["y0"] = min(p["y0"], l["y0"])
        else: joined.append(l)
    return joined


def _paragraphs(lines: list[dict]) -> list[list[dict]]:
    out: list[list[dict]] = []
    for l in sorted(lines, key=lambda l: (l["y0"], l["x0"])):
        h = l["y1"] - l["y0"]; best = None
        if not _words(l["t"]) and l["t"][-1] not in ".,;?":             # a lone formula, or a piece of one
            if re.search(r"[=→⇌]", l["t"]):
                for q in out:
                    if 2 < l["y0"] - q[-1]["y0"] < 3 * h and l["x0"] < q[-1]["x1"] and q[-1]["x0"] < l["x1"]: q[-1]["shut"] = True
            out.append([dict(l, shut=True)]); continue
        for q in out:
            p = q[-1]
            if abs(p["size"] - l["size"]) < 0.8 and 2 < l["y0"] - p["y0"] < 2.1 * h and l["x0"] < p["x1"] and p["x0"] < l["x1"] and p["bold"] == l["bold"] and not (len(q) < 3 and p["font"] != l["font"] and p["one"] and p["x1"] < l["x1"] - 15) and not p.get("shut"):
                if best is None or abs(p["x0"] - l["x0"]) < abs(best[-1]["x0"] - l["x0"]): best = q
        if best: best.append(l)
        else: out.append([l])
    return out


def _order(ps: list[list[dict]]) -> list[list[dict]]:
    """Reading order for any mix of columns and side boxes: what is above comes first, and so does what is to the left,
    unless something that spans both stands between them."""
    B = [(min(l["x0"] for l in p), p[0]["y0"], max(l["x1"] for l in p), p[-1]["y1"]) for p in ps]; n = len(ps); before = [set() for _ in ps]
    over = lambda a, b: min(a[2], b[2]) - max(a[0], b[0]) > 3
    for i, a in enumerate(B):
        for j, b in enumerate(B):
            if i == j: continue
            if over(a, b): first = (a[1], a[0]) < (b[1], b[0])
            else: first = a[2] <= b[0] + 3 and a[0] < b[0] and not any(over(c, a) and over(c, b) and min(a[1], b[1]) < (c[1] + c[3]) / 2 < max(a[3], b[3]) and not (c[1] < a[3] and a[1] < c[3]) and (b[3] <= c[1] + 3 < a[3] or a[3] <= c[1] + 3 < b[3]) for c in B)
            if first: before[j].add(i)
    out, left = [], set(range(n))
    while left:
        free = [j for j in left if not before[j] & left] or list(left)
        last = B[out[-1]] if out else None                               # stay in the same column where there is a choice
        j = min(free, key=lambda j: (0 if last and over(last, B[j]) and B[j][1] >= last[1] else 1, B[j][1], B[j][0])); out.append(j); left.remove(j)
    return [ps[j] for j in out]


def _worth(p: list[dict], body: float) -> bool:
    t = " ".join(l["t"] for l in p); n = _words(t); letters = sum(c.isalpha() for c in t)
    if letters < 0.55 * len(t.replace(" ", "")): return False
    if p[0]["size"] >= body * 1.05 or (p[0]["bold"] and p[0]["size"] >= body * 0.95): return n >= 1 and letters >= 4       # a heading
    return n >= 5 and n / len(p) >= 3 or (n >= 2 and p[0]["size"] >= body * 0.95 and t[-1] in ".?!:")


def _short(text: str, cuts: list[int]):
    """Browsers stop in the middle of long sentences, so those are read in two or more parts, split at a comma or similar."""
    for a, b in zip(cuts, cuts[1:]):
        while b - a > 260:
            m = [m.end() for m in re.finditer(r"[;:,)] ", text[a:a + 230]) if m.end() > 90] or [m.end() for m in re.finditer(r" ", text[a:a + 230]) if m.end() > 90]
            if not m: break
            yield a, a + m[-1]; a += m[-1]
        yield a, b


def _sentences(ps: list[list[dict]], w: float, h: float) -> list:
    out = []; k = 0
    while k < len(ps):
        rows = list(ps[k]); k += 1; done = lambda: re.search(r"[.?!:][”’\")]*$", rows[-1]["t"])
        while k < len(ps) and not done() and abs(ps[k][0]["size"] - rows[-1]["size"]) < 0.8 and ps[k][0]["t"][0].islower(): rows += ps[k]; k += 1      # runs on in the next column
        text, at = "", []
        for r in rows:
            t = r["t"]
            if text.endswith("-") and re.search(r"[a-z]-$", text) and t[0].islower(): text = text[:-1]
            elif text: text += " "
            at.append((len(text), len(text) + len(t), r)); text += t
        cuts = [0] + [m.end() for m in END.finditer(text) if not re.search(rf"(?:^|[\s(\[]){SHORT}\.\W*$", text[:m.start() + 1])] + [len(text)]
        for a, b in _short(text, cuts):
            s = text[a:b].strip(" •")
            if not re.search(r"[A-Za-z]{2}", s): continue
            boxes = []
            for x, y, r in at:
                lo, hi = max(a, x), min(b, y)
                if hi - lo < 1: continue
                wide = r["x1"] - r["x0"]; n = max(1, y - x); x0, x1 = r["x0"] + wide * (lo - x) / n, r["x0"] + wide * (hi - x) / n
                boxes.append([round(100 * x0 / w, 1), round(100 * r["y0"] / h, 1), round(100 * (x1 - x0) / w, 1), round(100 * (r["y1"] - r["y0"]) / h, 1)])
            out.append([s, boxes])
    return out


def chapter(f: str) -> tuple[str, list]:
    import pymupdf
    with pymupdf.open(pages.SAVED / f"{f}.pdf") as doc:
        P = [(p.rect.width, p.rect.height, _lines(p)) for p in list(doc)[:len(pages.index()[f]["pages"])]]
    size = collections.Counter()
    for *_, ls in P:
        for l in ls: size[l["size"]] += len(l["t"])
    body = size.most_common(1)[0][0]; plain = lambda t: re.sub(r"[\d\W]+", "", t).lower()
    edge = lambda l, h: l["y1"] < 0.125 * h or l["y0"] > 0.92 * h
    often = collections.Counter(plain(l["t"]) for _, h, ls in P for l in ls if edge(l, h)); out = []
    for w, h, ls in P:
        ls = [l for l in ls if not (edge(l, h) and (often[plain(l["t"])] >= 3 or not plain(l["t"]))) and not re.search(r"^(Reprint|Rationalised) ?20\d\d|not to be republished|^© ?NCERT", l["t"]) and not re.fullmatch(r"[\d\s]+|\(\d+\.\d+ ?\(?\w?\)?\)", l["t"])
              and not (l["y1"] < 0.1 * h and l["size"] <= body * 0.92)]
        keep, gap = [], False
        for p in _order(_paragraphs(ls)):
            t = " ".join(l["t"] for l in p)
            if _worth(p, body):
                if gap and keep: keep.append([dict(p[0], t=EQUATION, **gap)])
                keep.append(p); gap = False
            elif not gap and re.search(r"[=→⇌]", t): gap = dict(x0=p[0]["x0"], x1=max(l["x1"] for l in p), y0=min(l["y0"] for l in p), y1=max(l["y1"] for l in p))
        out.append(_sentences(keep, w, h))
    return f, out


def build():
    fs = list(pages.index()); total = 0; n = 0
    with ProcessPoolExecutor(6) as ex:
        for f, P in ex.map(chapter, fs):
            path = pages.OUT / f / "text.json"; path.write_text(json.dumps(P, ensure_ascii=False, separators=(",", ":")), encoding="utf8"); total += path.stat().st_size; n += sum(map(len, P))
    print(f"{len(fs)} chapters, {n} sentences, {total / 1e6:.1f} MB")


if __name__ == "__main__": build()
