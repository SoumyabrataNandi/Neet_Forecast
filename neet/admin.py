"""The owner's screen: who uses the site and how fast it is. Visits are counted in totals, without cookies or addresses."""
from __future__ import annotations
import re
from collections import Counter
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from . import auth, db, mail, study
from .paper import build_paper

router = APIRouter(prefix="/api")
PAGES = {"/", "/app", "/signin", "/signup", "/verify", "/reset", "/account", "/privacy", "/terms"}
TABS = {"paper", "weightage", "ncert", "revise", "accuracy"}
CALLS = {"paper", "answers", "forecast", "ncert", "ncert-page", "ncert-file", "revise", "backtest", "progress", "meta", "preview", "auth"}
STEPS = [100, 200, 300, 500, 800, 1200, 1800, 2500, 4000, 8000, 60000]      # upper edges in milliseconds; only these ranges are kept
Ms = int


def step(ms: Ms) -> int: return next((s for s in STEPS if ms <= s), STEPS[-1])


def record(rows: Counter):
    """Add to today's totals. Keys are (kind, name, step)."""
    if not rows: return
    K = sorted(rows)             # always the same order, so two visitors cannot block each other
    db.run("""INSERT INTO {s}.stats AS a (day, kind, name, bucket, n) SELECT current_date, * FROM unnest(%s::text[], %s::text[], %s::int[], %s::int[])
        ON CONFLICT (day, kind, name, bucket) DO UPDATE SET n = a.n + excluded.n""", [k[0] for k in K], [k[1] for k in K], [k[2] for k in K], [rows[k] for k in K])


class Beat(BaseModel):
    page: str = Field(max_length=40)
    load: Ms | None = Field(None, ge=0, le=600000)
    tabs: list[str] = Field([], max_length=5)
    calls: dict[str, list[Ms]] = Field({}, max_length=20)


@router.post("/beat", status_code=204, dependencies=[Depends(auth.same_site)])
def beat(b: Beat, request: Request):
    """One small message as a page closes: which page, how long it took to show, and how long its requests took."""
    if not db.enabled() or b.page not in PAGES: return
    auth.limit("beat", auth.client(request), 300, 60)
    rows = Counter({("view", b.page, 0): 1})
    if b.load is not None: rows["load", b.page, step(b.load)] += 1
    for t in set(b.tabs) & TABS: rows["tab", t, 0] += 1
    for name, times in b.calls.items():
        if name in CALLS:
            for ms in times[:50]: rows["call", name, step(ms)] += 1
    record(rows)


def failed(request: Request):
    """Count a request that broke. The path pattern only, never what was sent."""
    route = getattr(request.scope.get("route"), "path", "unknown")
    try:
        if db.enabled() and route != "/api/beat": record(Counter({("error", route[:60], 0): 1}))
    except Exception: pass       # the count must never get in the way of the answer


# ---------- what the owner sees ----------
owner = [Depends(auth.admin)]


def timing(buckets: dict[int, int]) -> dict:
    """Total, and the time within which three out of four finished (to the nearest step)."""
    n = sum(buckets.values()); seen = 0
    for s in sorted(buckets):
        seen += buckets[s]
        if seen >= 0.75 * n: break
    return dict(n=n, p75=s if n else None)


@router.get("/admin/summary", dependencies=owner)
def summary(days: int = Query(30, ge=7, le=90)):
    one = lambda sql, *a: db.run(sql, *a)[0]
    total, new, before, unconfirmed = one("""SELECT count(*), count(*) FILTER (WHERE created_at::date > current_date - %(d)s),
        count(*) FILTER (WHERE created_at::date <= current_date - %(d)s AND created_at::date > current_date - 2 * %(d)s), count(*) FILTER (WHERE verified_at IS NULL) FROM {s}.users""".replace("%(d)s", str(int(days))))
    today, week, month = one("""SELECT count(DISTINCT user_id) FILTER (WHERE day = current_date), count(DISTINCT user_id) FILTER (WHERE day > current_date - 7),
        count(DISTINCT user_id) FILTER (WHERE day > current_date - 30) FROM {s}.activity""")
    series = db.run("""SELECT d::date, (SELECT count(*) FROM {s}.users WHERE created_at::date = d::date), (SELECT count(*) FROM {s}.activity WHERE day = d::date),
        (SELECT coalesce(sum(n), 0) FROM {s}.stats WHERE day = d::date AND kind = 'view') FROM generate_series(current_date - %s::int + 1, current_date, interval '1 day') d ORDER BY 1""", days)
    kinds: dict = {}
    for kind, name, bucket, n in db.run("SELECT kind, name, bucket, sum(n)::int FROM {s}.stats WHERE day > current_date - %s::int GROUP BY 1, 2, 3", days):
        kinds.setdefault(kind, {}).setdefault(name, {})[bucket] = n
    ranked = lambda kind: sorted((dict(name=k, **timing(v)) for k, v in kinds.get(kind, {}).items()), key=lambda r: -r["n"])
    loads = {r["name"]: r["p75"] for r in ranked("load")}; every = Counter()
    for v in kinds.get("load", {}).values(): every.update(v)
    return dict(days=days, mail=mail.enabled(), viewer=study.source(), users=dict(total=total, new=new, before=before, unconfirmed=unconfirmed),
                active=dict(today=today, week=week, month=month), series=[dict(day=str(d), signups=s, active=a, views=int(v)) for d, s, a, v in series],
                load=timing(every)["p75"] if every else None, pages=[dict(name=r["name"], n=r["n"], p75=loads.get(r["name"])) for r in ranked("view")],
                tabs=[dict(name=r["name"], n=r["n"]) for r in ranked("tab")], calls=ranked("call"), errors=[dict(name=r["name"], n=r["n"]) for r in ranked("error")])


PAPER = r"^neet:\d{4}:\d$"
SORT = {"seen": "u.last_seen DESC NULLS LAST", "joined": "u.created_at DESC", "answers": "answered DESC", "name": "lower(u.name)"}
_when = lambda t: t.isoformat() if t else None


@router.get("/admin/users", dependencies=owner)
def users(q: str = Query("", max_length=100), sort: str = "seen", page: int = Query(0, ge=0, le=10000), size: int = 25):
    size = min(max(size, 1), 100); like = "%" + re.sub(r"([\\%_])", r"\\\1", q.strip().lower()) + "%"
    n = db.run("SELECT count(*) FROM {s}.users WHERE lower(name) LIKE %s OR email LIKE %s", like, like)[0][0]
    rows = db.run("""SELECT u.id, u.name, u.email, u.created_at, u.last_seen, u.verified_at IS NOT NULL, u.is_admin,
          coalesce(sum((SELECT count(*) FROM jsonb_object_keys(p.value))) FILTER (WHERE p.key ~ %s), 0)::int AS answered,
          count(p.key) FILTER (WHERE p.key ~ %s)::int, coalesce(sum((SELECT count(*) FROM jsonb_object_keys(p.value))) FILTER (WHERE p.key = 'neet:rev'), 0)::int
        FROM {s}.users u LEFT JOIN {s}.progress p ON p.user_id = u.id AND jsonb_typeof(p.value) = 'object' WHERE lower(u.name) LIKE %s OR u.email LIKE %s
        GROUP BY u.id ORDER BY """ + SORT.get(sort, SORT["seen"]) + ", u.id LIMIT %s OFFSET %s", PAPER, PAPER, like, like, size, page * size)
    return dict(total=n, page=page, size=size, users=[dict(id=str(i), name=a, email=e, joined=_when(c), seen=_when(s), confirmed=v, admin=ad, answered=k, papers=p, revised=r) for i, a, e, c, s, v, ad, k, p, r in rows])


@router.get("/admin/users/{uid}", dependencies=owner)
def user(uid: UUID):
    if not db.run("SELECT 1 FROM {s}.users WHERE id = %s", uid): raise HTTPException(404, "No such account.")
    days = [str(d) for d, in db.run("SELECT day FROM {s}.activity WHERE user_id = %s ORDER BY day", uid)]; papers = []
    for key, picks, at in db.run("SELECT key, value, updated_at FROM {s}.progress WHERE user_id = %s AND key ~ %s ORDER BY updated_at DESC LIMIT 20", uid, PAPER):
        _, year, variant = key.split(":"); right = {str(x["n"]): x["answer"] for x in build_paper(int(year), int(variant))}
        papers.append(dict(year=int(year), set=int(variant) + 1, answered=len(picks), right=sum(right.get(n) == a for n, a in picks.items()), at=_when(at)))
    return dict(days=days, papers=papers)
