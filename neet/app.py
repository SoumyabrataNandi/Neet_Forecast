"""Web portal: python -m uvicorn neet.app:app --port 8000"""
from __future__ import annotations
import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers

from .forecast import CHAPS, LAST_TRAIN_YEAR, ROOT, SUBJ, T2C, TOPICS, allocate, corpus, counts, expected, p_at_least, scaled
from . import admin, auth, db, study
from .paper import FIRST_YEAR, LAST_YEAR, build_paper
from .syllabus import SLOTS, load, topics

app = FastAPI(title="NEET Forecast", docs_url=None if db.HOSTED else "/api/docs", redoc_url=None, openapi_url=None if db.HOSTED else "/api/openapi.json")
app.include_router(auth.router); app.include_router(admin.router)
app.add_middleware(GZipMiddleware, minimum_size=1000)
members = [Depends(auth.member)]          # needs a signed-in user wherever accounts are switched on


def _headers() -> dict:
    """The security headers live in vercel.json, which Vercel applies itself. Send the same ones when running locally."""
    try: rules = json.loads((ROOT / "vercel.json").read_text(encoding="utf8"))["headers"]
    except (OSError, KeyError): return {}
    return {h["key"]: h["value"] for r in rules if r["source"] == "/(.*)" for h in r["headers"] if h["key"] != "Strict-Transport-Security"}


HEADERS = {} if db.HOSTED else _headers()
BUILD = hashlib.sha256((ROOT / "web/app.html").read_bytes()).hexdigest()[:12]      # lets an open tab notice that the site was updated


@app.middleware("http")
async def headers(request: Request, call_next):
    try: r = await call_next(request)
    except Exception: await run_in_threadpool(admin.failed, request); raise
    if r.status_code in (500, 502, 504): await run_in_threadpool(admin.failed, request)
    docs = request.url.path == "/api/docs"
    for k, v in HEADERS.items():
        if not docs: r.headers.setdefault(k, v)
    if request.url.path.startswith("/api/"): r.headers["X-Build"] = BUILD; r.headers.setdefault("Cache-Control", "private, no-store")
    return r


@app.exception_handler(RequestValidationError)
async def bad_input(_, e):
    """The default reply repeats what was sent, which could be a password."""
    return JSONResponse(dict(detail=dict(message="Check the values and try again.", field=str(e.errors()[0]["loc"][-1]))), 422)


def _down(_, e):
    print("Database problem:", type(e).__name__)      # the message can hold the server address, so it is not logged
    return JSONResponse(dict(detail=dict(message="Accounts are not available right now. Try again in a minute.", field="")), 503)


try: import psycopg
except ImportError: pass       # a personal copy can do without the database driver
else: app.add_exception_handler(psycopg.Error, _down)    # includes a full or unreachable connection pool


def check(year: int):
    if not FIRST_YEAR <= year <= LAST_YEAR:
        raise HTTPException(422, f"Choose a year from {FIRST_YEAR} to {LAST_YEAR}.")


@app.get("/api/meta")
def meta():
    ys, _ = counts()
    return dict(first=FIRST_YEAR, last=LAST_YEAR, default=2027, trained_through=LAST_TRAIN_YEAR, history_from=min(ys), slots=SLOTS,
                history_questions=len(corpus()["history"]), bank=len(corpus()["bank"]), ncert=study.ready(), viewer=study.source(),
                pages=study.source() == "image", edition=study.EDITION)      # `pages` is for tabs opened before `viewer` existed


@app.get("/api/paper/{year}", dependencies=members)
def paper(year: int, variant: int = Query(0, ge=0, le=9)):
    check(year)
    hide = ("answer", "explanation", "id")
    return dict(year=year, variant=variant, trained_through=min(year - 1, LAST_TRAIN_YEAR),
                questions=[dict({k: v for k, v in q.items() if k not in hide}, ref=study.ref(q["id"], q["topic_id"])) for q in build_paper(year, variant)])


def explain(t: str) -> str:
    """Drop sentences that cite option letters: option order differs between paper codes."""
    parts = re.split(r"(?<=[.!?])\s*(?=[A-Z(])", t)
    return " ".join(p for p in parts if not re.search(r"\boptions?\s*\(?[a-dA-D1-4]\)?(?![a-z])|\bcorrect (?:answer|option)\b", p)).strip()


@app.get("/api/paper/{year}/answers", dependencies=members)
def answers(year: int, variant: int = Query(0, ge=0, le=9)):
    check(year)
    return {q["n"]: dict(answer=q["answer"], explanation=explain(q["explanation"])) for q in build_paper(year, variant)}


@app.get("/api/forecast/{year}", dependencies=members)
@lru_cache(32)
def forecast(year: int):
    check(year)
    lam = expected(year); n = allocate(lam); p1 = p_at_least(lam, 1); ys, M = counts()
    use = [i for i, y in enumerate(ys) if y < year]
    S = np.array([scaled(M[i]) for i in use])
    out = []
    for c, cid in enumerate(CHAPS):
        idx = np.where(T2C == c)[0]
        if lam[idx].sum() == 0: continue
        ch = load()[cid]
        out.append(dict(id=cid, name=ch.name, subject=ch.subject, klass=ch.klass, expected=round(float(lam[idx].sum()), 2), slots=int(n[idx].sum()),
                        history=[round(float(S[r, idx].sum()), 1) for r in range(len(use))],
                        topics=sorted((dict(name=topics()[TOPICS[i]][1].name, expected=round(float(lam[i]), 2), chance=round(float(p1[i]), 2),
                                            seen=int((S[:, i] > 0).sum())) for i in idx), key=lambda t: -t["expected"])))
    return dict(year=year, years=[ys[i] for i in use], chapters=sorted(out, key=lambda c: -c["expected"]))


@app.get("/api/preview")
def preview(response: Response):
    """Chapter totals for the landing page. Public, so nothing finer than chapters."""
    response.headers["Cache-Control"] = "public, max-age=3600, s-maxage=86400"
    return dict(year=2027, chapters=[{k: c[k] for k in ("id", "name", "subject", "expected", "slots")} for c in forecast(2027)["chapters"]])


@app.get("/api/ncert/{year}", dependencies=members)
def ncert(year: int):
    """Every textbook chapter with its focus sections and page heat."""
    check(year)
    if not study.ready(): raise HTTPException(503, "The NCERT books are not set up. Run: python -m neet.ncert fetch, then python -m neet.ncert")
    return study.focus(year)


@app.get("/api/ncert/{year}/{file}", dependencies=members)
def ncert_chapter(year: int, file: str):
    check(year)
    if not study.has_page(file, 0): raise HTTPException(404, "No such chapter.")
    return study.chapter(year, file)


@app.get("/api/ncert-page/{file}/{page}.jpg", dependencies=members)
def ncert_page(file: str, page: int):
    """For tabs opened before the pictures had an address of their own."""
    if study.source() != "image" or not study.has_page(file, page): raise HTTPException(404, "No such page.")
    return RedirectResponse(f"/ncert/{file}/{page}.webp")


@app.get("/api/ncert-file/{file}")
def ncert_file(file: str, start: int = Query(0, alias="from", ge=0), end: int = Query(1, alias="to", ge=1), u: dict | None = Depends(auth.member)):
    """The page viewer reads NCERT's file through here, a piece at a time."""
    if study.source() != "file" or not study.has_page(file, 0) or end <= start: raise HTTPException(404, "No such chapter.")
    if u: auth.limit("book", u["id"], 2000, 60)
    try: data, size, same = study.official(file, start, end)
    except ConnectionError as e:
        why = str(e)[:40] or "unknown"; print("NCERT did not send a chapter:", why)      # a status or an error name, for the owner's log
        raise HTTPException(502, "NCERT's website did not answer. Try again in a moment.", headers={"X-Why": why}) from e
    return Response(data, media_type="application/octet-stream", headers={"Cache-Control": "private, max-age=604800", "X-Size": str(size), "X-Same-Edition": str(int(same))})


@app.get("/api/revise/{year}", dependencies=members)
def revise(year: int):
    check(year)
    return study.revise(year)


@app.get("/api/backtest")
@lru_cache
def backtest():
    return json.loads((ROOT / "data/backtest.json").read_text(encoding="utf8"))


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
def nothing(rest: str): raise HTTPException(404, "Not found.")


PAGES = {"/": "index", "/app": "app", "/signin": "signin", "/signup": "signup", "/account": "account", "/verify": "verify", "/reset": "reset", "/admin": "admin", "/privacy": "privacy", "/terms": "terms"}


@lru_cache(512)
def _tag(path: str, changed: int, size: int) -> str:
    return '"' + hashlib.sha256(Path(path).read_bytes()).hexdigest()[:32] + '"'


def send(path, asked: Headers, status: int = 200) -> Response:
    """A file with a version tag made from its content. The usual tag uses date and size, but Vercel gives every file
    the same date, so a new page of the same size looked unchanged and browsers kept running the old one."""
    s = os.stat(path); tag = _tag(str(path), s.st_mtime_ns, s.st_size)
    # built files carry a fingerprint in their name, so a copy never goes stale; everything else is checked each time
    keep = {"ETag": tag, "Cache-Control": "public, max-age=31536000, immutable" if Path(path).parent.name == "assets" else "no-cache"}
    if status == 200 and tag in [t.strip().removeprefix("W/") for t in asked.get("if-none-match", "").split(",")]: return Response(status_code=304, headers=keep)
    r = FileResponse(path, status, headers=keep, stat_result=s); del r.headers["last-modified"]
    return r


def _page(name: str):
    def page(request: Request): return send(ROOT / "web" / f"{name}.html", request.headers)
    return page


for _path, _name in PAGES.items(): app.get(_path, include_in_schema=False)(_page(_name))


class Fresh(StaticFiles):
    def file_response(self, full_path, stat_result, scope, status_code=200): return send(full_path, Headers(scope=scope), status_code)


@app.exception_handler(404)
async def missing(request: Request, e):
    if request.url.path.startswith("/api/"): return JSONResponse(dict(detail=e.detail), 404)
    return send(ROOT / "web/404.html", request.headers, 404)


if not db.HOSTED and study.shelf.OUT.exists(): app.mount("/ncert", Fresh(directory=study.shelf.OUT), name="pages")      # on Vercel, its own network sends everything in public/
app.mount("/", Fresh(directory=ROOT / "web"), name="web")
