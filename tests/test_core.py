import json
import os
import random
import pytest
from neet import forecast as F, generate as G, paper as P
from neet import study
from neet.syllabus import SLOTS, load, topics


def test_holdout_never_in_training():
    c = F.corpus()
    assert max(h["year"] for h in c["history"]) <= 2024
    assert all(max(q["years"]) <= 2024 for q in c["bank"])


@pytest.mark.parametrize("year", [2021, 2024, 2025, 2026, 2027, 2028, 2035])
def test_paper_shape_and_no_leakage(year):
    p = P.build_paper(year)
    assert len(p) == 180 and [q["n"] for q in p] == list(range(1, 181))
    for s, n in SLOTS.items():
        assert sum(q["subject"] == s for q in p) == n
    assert len({q["q"] + str(q["options"]) for q in p}) == 180
    for q in p:
        assert len(set(q["options"])) == 4 and 0 <= q["answer"] < 4 and 0 <= q["likelihood"] <= 1
        assert all(y < year for y in q["years"])
        assert (q["source"] == "new") == (not q["years"])


def test_forecast_ignores_the_target_and_later_years():
    assert abs(F.expected(2020) - F.expected(2024)).sum() > 1
    assert abs(F.expected(2025).sum() - 180) < 1e-6
    assert (F.expected(2025)[~F.ACTIVE] == 0).all()


@pytest.mark.parametrize("tid", list(G.REG))
def test_generators(tid):
    for seed in range(60):
        m = G.make(tid, random.Random(seed))
        assert m and len(set(m["options"])) == 4 and "nan" not in str(m)


def test_api_hides_answers_until_asked():
    from fastapi.testclient import TestClient
    from neet.app import app
    c = TestClient(app)
    p = c.get("/api/paper/2027").json()["questions"]; a = c.get("/api/paper/2027/answers").json()
    assert len(p) == len(a) == 180 and not any("answer" in q or "explanation" in q for q in p)
    assert c.get("/api/paper/1999").status_code == 422 and c.get("/api/paper/abc").status_code == 422
    f = c.get("/api/forecast/2027").json()
    assert abs(sum(x["expected"] for x in f["chapters"]) - 180) < 1
    assert set(c.get("/api/backtest").json()["years"]) == {"2025", "2026"}


def test_sealed_scores_still_come_from_the_first_version():
    """The published 2025 and 2026 scores must describe the sealed forecast, not the improved one."""
    import json
    from neet.freeze import LOCK
    sealed = json.loads(LOCK.read_text(encoding="utf8"))["years"]; b = json.loads((F.ROOT / "data/backtest.json").read_text(encoding="utf8"))["years"]
    for y, d in sealed.items():
        assert sum(d["topics"].values()) == 180
        c = {}
        for t, k in d["topics"].items(): c[t.split("/")[0]] = c.get(t.split("/")[0], 0) + k
        assert {x["name"]: x["predicted"] for x in b[y]["chapters"] if x["predicted"]} == {load()[t].name: k for t, k in c.items()}


@pytest.mark.parametrize("year", [2025, 2026, 2027, 2028])
def test_questions_are_self_contained(year):
    import re
    for v in range(3):
        for q in P.build_paper(year, v):
            t = q["q"] + " ".join(q["options"])
            assert not re.search(r"\.png|\\begin|given (?:electrical|compound|circuit|figure)|\bi\.\s*ii\.", t), t


@pytest.mark.parametrize("year", [2027, 2028])
def test_no_known_damage_reaches_a_paper(year):
    from neet.ingest import DAMAGED
    for v in range(3):
        for q in P.build_paper(year, v):
            t = q["q"] + " " + " ".join(q["options"])
            assert not DAMAGED.search(t), t
            assert not q["q"].startswith("Section"), t


def test_verification_papers_are_off_by_default_and_never_used_for_themselves():
    import inspect
    assert not F.SETTINGS_FILE.exists() or "use_verification_years" in F.SETTINGS_FILE.read_text()
    if not F.SETTINGS_FILE.exists(): assert max(F.history(2027)[0]) <= 2024
    for y in (2024, 2025, 2026): assert max(F.history(y)[0]) < min(y, 2025)


def test_exam_hall_instructions_are_not_questions():
    from neet.ingest import RULES
    assert not [h for h in F.corpus()["history"] if RULES.search(h.get("q", ""))]


def test_every_active_topic_has_notes():
    from neet.revision import missing, notes
    assert not missing() and set(notes()) <= set(topics())


needs_books = pytest.mark.skipif(not study.has_images(), reason="NCERT books not indexed")


@needs_books
@pytest.mark.parametrize("year", [2025, 2027, 2028])
def test_every_question_has_a_source_or_says_there_is_none(year):
    from neet.ncert import FILES, topic_sections
    books = study._data()[1]
    for q in P.build_paper(year):
        r = study.ref(q["id"], q["topic_id"])
        if r["level"] == "none": assert topic_sections().get(q["topic_id"], "-") == "-"; continue
        b = books[r["file"]]
        assert 0 <= r["page"] < len(b["pages"]) and r["printed"] == r["page"] + b["first"] and r["boxes"]
        assert all(-1 <= v <= 101 for box in r["boxes"] for v in box)
        if r["level"] == "related": assert FILES[r["file"]] == q["chapter_id"]


@needs_books
def test_focus_adds_up_and_never_looks_ahead():
    f = study.focus(2027)
    assert abs(sum(c["expected"] for c in f["chapters"]) + sum(o["expected"] for o in f["outside"]) - 180) < 1.5
    for y in (2021, 2024): assert all(s["last"] < y for c in study.focus(y)["chapters"] for s in c["sections"])
    assert all(max(q["years"]) < 2022 for p in study.chapter(2022, "kebo116")["pages"] for m in p["marks"] if m["kind"] == "asked" for q in m["qs"])


@needs_books
def test_every_topic_has_a_section_or_is_marked_as_dropped():
    from neet.ncert import FILE_OF, topic_sections
    want = {t for t, (c, _) in topics().items() if c.active and c.id in FILE_OF}
    assert set(topic_sections()) == want
    assert {t for t, s in topic_sections().items() if s != "-"} == set(study._data()[0]["topics"])


@needs_books
def test_ncert_api():
    from fastapi.testclient import TestClient
    from neet.app import app
    c = TestClient(app)
    assert len(c.get("/api/ncert/2027").json()["chapters"]) == 79
    r = c.get("/api/ncert-page/kebo116/2.jpg"); assert r.status_code == 200 and r.content[:4] == b"RIFF"
    for u in ("/api/ncert-page/kebo116/999.jpg", "/api/ncert-page/zzzz999/0.jpg", "/api/ncert/2027/zzzz999", "/api/ncert-page/..%2f..%2fx/0.jpg"): assert c.get(u).status_code == 404
    assert c.get("/api/ncert/1999").status_code == 422
    assert len(c.get("/api/revise/2027").json()["topics"]) == sum(ch.active for ch, _ in topics().values())


def test_public_map_gives_the_same_pages_without_any_textbook_text(monkeypatch, tmp_path):
    """What the website uses: which page, which section and where the highlight goes. Textbook text and images must stay out of the public file."""
    import json
    raw = json.loads(study.MAP.read_text(encoding="utf8"))
    assert set(raw) == {"questions", "topics", "books"} and all(len(r) == len(study.MAP_KEYS) for k in ("questions", "topics") for r in raw[k].values())
    assert not any(isinstance(v, str) and len(v) > 160 for k in ("questions", "topics") for r in raw[k].values() for v in r)
    caches = (study.links, study._data, study.focus, study.chapter, study.revise)
    local = (study.focus(2027), study.chapter(2027, "kebo103")) if study.has_images() else None
    monkeypatch.setattr(study, "DIR", tmp_path)
    for f in caches: f.cache_clear()
    try:
        assert study.ready() and not study.has_images() and len(study.focus(2027)["chapters"]) == 79
        marks = [m for p in study.chapter(2027, "kebo103")["pages"] for m in p["marks"]]
        assert marks and all(m["boxes"] for m in marks)
        if local:
            assert study.focus(2027) == local[0]
            mine = [m for p in local[1]["pages"] for m in p["marks"]]; assert len(mine) == len(marks) and all(abs(x - y) < 0.05 for m, n in zip(mine, marks) for b, d in zip(m["boxes"], n["boxes"]) for x, y in zip(b, d))
        from fastapi.testclient import TestClient
        from neet.app import app
        c = TestClient(app)
        m = c.get("/api/meta").json(); assert m["viewer"] == "image" and m["pages"] is True
        old = c.get("/api/ncert-page/kebo103/3.jpg"); assert old.status_code == 200 and old.headers["content-type"] == "image/webp"       # tabs opened before an update
        assert c.get("/api/ncert-page/kebo103/99.jpg").status_code == c.get("/ncert/kebo103/99.webp").status_code == 404
        monkeypatch.setenv("NCERT_VIEWER", "off"); assert c.get("/api/meta").json()["viewer"] == "" and c.get("/api/ncert-file/kebo103?from=0&to=9").status_code == 404
    finally:
        for f in caches: f.cache_clear()


def test_browsers_get_a_new_page_even_when_date_and_size_are_the_same(tmp_path):
    """Vercel gives every file the same date, and a rebuilt page often has the same size. Browsers then kept the old page."""
    from starlette.datastructures import Headers
    from fastapi.testclient import TestClient
    from neet import app as web
    a, b = tmp_path / "a.html", tmp_path / "b.html"
    for f, text in ((a, "app-OLD.js"), (b, "app-NEW.js")): f.write_text(text); os.utime(f, (1540000000, 1540000000))
    old, new = (web.send(f, Headers({})).headers for f in (a, b))
    assert old["etag"] != new["etag"] and "last-modified" not in new
    c = TestClient(web.app)
    for url in ("/", "/app", "/theme.js"):
        r = c.get(url); assert r.status_code == 200 and "last-modified" not in r.headers and r.headers["cache-control"] == "no-cache"
        assert c.get(url, headers={"If-None-Match": "W/" + r.headers["etag"]}).status_code == 304
        again = c.get(url, headers={"If-None-Match": old["etag"], "If-Modified-Since": "Sat, 20 Oct 2018 01:46:40 GMT"}); assert again.status_code == 200 and again.content == r.content


def test_every_textbook_page_is_stored_with_an_open_licence():
    from neet import pages
    x = pages.index(); books = study._data()[1]
    assert set(x) == set(books) and len(x) == 79
    for f, c in x.items():
        assert c["licence"] in pages.ALLOWED and c["url"].startswith("https://obj.diksha.gov.in/")
        assert {p.name for p in (pages.OUT / f).iterdir()} == {f"{i}.webp" for i in range(len(c["pages"]))} | {"text.json"}
        said = json.loads((pages.OUT / f / "text.json").read_text(encoding="utf8")); assert len(said) == len(c["pages"]) and sum(map(len, said)) > 60
        for text, boxes in (s for p in said for s in p):
            assert text and len(text) < 270 and boxes and all(x >= 0 and y >= 0 and w > 0 and x + w <= 100.5 and y + h <= 100.5 for x, y, w, h in boxes), (f, text)
            assert "reprint 20" not in text.lower() and "republished" not in text
    assert [f for f, c in x.items() if c["licence"] == "CC BY-ND 4.0"] == ["leph204"]        # the page viewer names this licence
    lost = sum(v is None for c in x.values() for v in c["moved"].values()); assert lost < 60
    for f in books:
        for p in study.chapter(2027, f)["pages"]:
            assert all(-1 <= b[0] and -1 <= b[1] and b[0] + b[2] <= 101 and b[1] + b[3] <= 101 for m in p["marks"] for b in m["boxes"])
