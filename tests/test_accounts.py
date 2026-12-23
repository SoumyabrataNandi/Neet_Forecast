"""Sign-up, sign-in and saved progress, in a temporary schema that is dropped afterwards. Needs DATABASE_URL in .env."""
import os, secrets
import pytest
from fastapi.testclient import TestClient
from neet import admin, auth, db, mail, study
from neet.app import app

TOOLS = ["/api/paper/2027", "/api/paper/2027/answers", "/api/forecast/2027", "/api/ncert/2027", "/api/ncert/2027/kebo103", "/api/ncert-page/kebo103/3.jpg", "/api/revise/2027"]


def _real_url():
    saved = os.environ.pop("DATABASE_URL", None)
    try: return db.url()
    finally: os.environ["DATABASE_URL"] = saved or ""


URL = _real_url()
needs_db = pytest.mark.skipif(not URL, reason="no DATABASE_URL")
GOOD = "correct horse battery"


@pytest.fixture(scope="module")
def on():
    schema = "neet_test_" + secrets.token_hex(4)
    os.environ.update(DATABASE_URL=URL, DB_SCHEMA=schema); db.close(); db.create()
    try: yield
    finally:
        db.run(f"DROP SCHEMA {schema} CASCADE"); db.close()
        os.environ["DATABASE_URL"] = ""; del os.environ["DB_SCHEMA"]


@pytest.fixture(autouse=True)
def post_office(monkeypatch):
    """No test sends email or asks the internet about a domain. Add to this list by switching mail on with `letters`."""
    monkeypatch.setattr(mail, "takes_mail", lambda d: d != "nomail.example"); monkeypatch.setattr(mail, "enabled", lambda: False)


@pytest.fixture
def letters(monkeypatch):
    sent = []
    monkeypatch.setattr(mail, "enabled", lambda: True); monkeypatch.setattr(mail, "send_code", lambda kind, to, code, minutes: sent.append((kind, to, code)))
    return sent


def new(name="Asha"):
    c = TestClient(app); mail = f"{secrets.token_hex(5)}@example.com"
    r = c.post("/api/auth/signup", json=dict(name=name, email=mail, password=GOOD, agree=True))
    assert r.status_code == 201, r.text
    return c, mail


def test_personal_copy_is_open_and_hosted_copy_without_database_is_closed(monkeypatch):
    c = TestClient(app)
    assert c.get("/api/auth/me").json() == dict(accounts=False, user=None, mail=False) and c.get(TOOLS[0]).status_code == 200
    monkeypatch.setattr(db, "HOSTED", True)
    assert all(c.get(u).status_code == 503 for u in TOOLS)


def test_pages_and_security_headers():
    c = TestClient(app)
    for p in ("/", "/app", "/signin", "/signup", "/account", "/verify", "/reset", "/admin", "/privacy", "/terms"):
        r = c.get(p); assert r.status_code == 200 and "script-src 'self'" in r.headers["content-security-policy"], p
        assert "<script>" not in r.text and " onclick=" not in r.text, p      # the policy blocks inline scripts
    assert c.get("/nope").status_code == 404 and "no page here" in c.get("/nope").text
    assert c.get("/api/nope").status_code == 404 and c.get("/../.env").status_code == 404 and c.get("/.env").status_code == 404
    p = c.get("/api/preview").json(); assert sum(x["slots"] for x in p["chapters"]) == 180 and "topics" not in p["chapters"][0]


def test_landing_page_facts_match_the_data():
    import json
    from neet.forecast import ROOT, corpus
    from neet.syllabus import topics
    page = (ROOT / "web/index.html").read_text(encoding="utf8"); b = json.loads((ROOT / "data/backtest.json").read_text(encoding="utf8"))["years"]
    for y in ("2025", "2026"):
        for v in (f"{b[y]['chapter']:.0%}", f"{b[y]['topic']:.0%}", f"{b[y]['literal']['near_identical']} of {b[y]['literal']['checked']}"): assert v in page, v
    assert f"{len(topics())} topics" in page and f"{sum(c.active for c, _ in topics().values())} topics" in page
    q = next(q for q in corpus()["bank"] if "Carrageen" in q["q"]); assert q["years"] == [2021] and q["options"][q["answer"]] == "Red algae"


def test_pages_are_built_from_the_current_sources():
    """web/ is made from frontend/ by `npm run build`. This fails when the sources changed and nobody built them."""
    import hashlib, re
    from neet.forecast import ROOT
    src, web = ROOT / "frontend", ROOT / "web"
    pats = ["src/**/*.*", "partials/*.html", "public/**/*.*", "*.html", "vite.config.ts", "package-lock.json"]
    files = sorted({f.relative_to(src).as_posix() for p in pats for f in src.glob(p) if f.is_file()}); h = hashlib.sha256()
    for f in files: h.update(f"{f}\n".encode("latin1") + (src / f).read_bytes().replace(b"\r\n", b"\n"))
    h.update((ROOT / "neet/weak.json").read_bytes().replace(b"\r\n", b"\n"))
    assert h.hexdigest() == (src / "built.sha256").read_text().strip(), "run: cd frontend && npm install && npm run build"
    for page in web.glob("*.html"):
        for link in re.findall(r'(?:src|href)="(/[^"#?]+\.\w+)"', page.read_text(encoding="utf8")): assert (web / link[1:]).is_file(), (page.name, link)


def test_built_files_are_cached_and_pages_are_not():
    from neet.forecast import ROOT
    c = TestClient(app); js = next((ROOT / "web/assets").glob("*.js")).name
    assert "immutable" in c.get(f"/assets/{js}").headers["cache-control"] and c.get("/theme.js").headers["cache-control"] == c.get("/app").headers["cache-control"] == "no-cache"


def test_hosted_requirements_match():
    import tomllib
    from neet.forecast import ROOT
    assert tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"] == (ROOT / "requirements.txt").read_text().split("\n")[:-1]


@pytest.mark.parametrize("key,value,ok", [
    ("neet:2027:0", {"1": 0, "180": 3}, True), ("neet:flags:2027:9", [1, 180], True), ("neet:rev", {"B-the-living-world/0": {"n": 1, "due": 5, "missed": ["2027:0.12"]}}, True),
    ("neet:2027:0", {"181": 0}, False), ("neet:2027:0", {"1": True}, False), ("neet:2027:0", {"1": 4}, False), ("neet:1999:0", {}, False), ("neet:prefs", {}, False),
    ("neet:flags:2027:0", ["<b>"], False), ("neet:rev", {"<img>": {"n": 1, "due": 5}}, False), ("neet:rev", {"a/0": {"n": 1, "due": 5, "x": 1}}, False), ("neet:2027:0\n", {}, False)])
def test_only_study_progress_can_be_saved(key, value, ok): assert auth.valid(key, value) is ok


@needs_db
def test_tools_need_an_account(on):
    c = TestClient(app)
    assert all(c.get(u).status_code == 401 for u in TOOLS + ["/api/progress"])
    assert c.get("/api/backtest").status_code == c.get("/api/meta").status_code == 200
    c, mail = new(); assert c.get("/api/paper/2027").status_code == 200 and c.get("/api/auth/me").json()["user"]["email"] == mail


@needs_db
def test_password_and_session_are_stored_only_as_hashes(on):
    c, mail = new(); token = c.cookies["neet_session"]
    row = db.run("SELECT u.password, x.token FROM {s}.users u JOIN {s}.sessions x ON x.user_id = u.id WHERE email = %s", mail)[0]
    assert row[0].startswith("scrypt$") and GOOD not in row[0] and token.encode() not in bytes(row[1])
    r = TestClient(app).post("/api/auth/signin", json=dict(email=mail.upper(), password=GOOD)); s = r.headers["set-cookie"].lower()
    assert r.status_code == 200 and "httponly" in s and "samesite=lax" in s and GOOD not in r.text
    s = TestClient(app, base_url="https://testserver").post("/api/auth/signin", json=dict(email=mail, password=GOOD)).headers["set-cookie"]
    assert s.startswith("__Host-neet=") and "Secure" in s


@needs_db
def test_bad_sign_ups_and_sign_ins(on):
    c, mail = new(); base = dict(name="A", email="a@example.com", password=GOOD, agree=True)
    for change, field in ((dict(name=" "), "name"), (dict(email="nope"), "email"), (dict(email="a@nomail.example"), "email"), (dict(email="a@mailinator.com"), "email"), (dict(password="short"), "password"), (dict(password="password123"), "password"), (dict(agree=False), "agree")):
        r = TestClient(app).post("/api/auth/signup", json={**base, **change}); assert r.status_code == 422 and r.json()["detail"]["field"] == field
    assert TestClient(app).post("/api/auth/signup", json={**base, "email": mail}).status_code == 409
    a, b = (TestClient(app).post("/api/auth/signin", json=dict(email=m, password="wrong one")) for m in (mail, "nobody@example.com"))
    assert a.status_code == b.status_code == 401 and a.json() == b.json()
    r = c.post("/api/auth/signin", json=dict(email=mail, password="S3cret" * 60)); assert r.status_code == 422 and "S3cret" not in r.text


@needs_db
def test_requests_from_other_sites_are_refused(on):
    c, _ = new(); body = dict(key="neet:2027:0", value={"1": 2})
    assert c.put("/api/progress", json=body, headers={"Origin": "https://evil.example"}).status_code == 403
    assert c.put("/api/progress", json=body, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert c.put("/api/progress", json=body, headers={"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"}).status_code == 200


@needs_db
def test_progress_belongs_to_one_person_and_goes_with_the_account(on):
    a, mail = new(); b, _ = new()
    assert a.put("/api/progress", json=dict(key="neet:2027:0", value={"1": 2})).status_code == 200
    assert a.get("/api/progress").json()["items"] == {"neet:2027:0": {"1": 2}} and b.get("/api/progress").json()["items"] == {}
    assert a.put("/api/progress", json=dict(key="neet:2027:0", value={"1": 9})).status_code == 422
    a.put("/api/progress", json=dict(key="neet:2027:0", value={})); assert a.get("/api/progress").json()["items"] == {}
    a.put("/api/progress", json=dict(key="neet:rev", value={"x/1": {"n": 1, "due": 1}}))
    assert a.post("/api/auth/delete", json=dict(password="wrong one")).status_code == 403
    assert a.post("/api/auth/delete", json=dict(password=GOOD)).status_code == 200 and a.get("/api/progress").status_code == 401
    assert not db.run("SELECT 1 FROM {s}.users WHERE email = %s", mail) and not db.run("SELECT 1 FROM {s}.progress WHERE key = 'neet:rev'")


@needs_db
def test_changing_the_password_signs_out_other_devices(on):
    a, mail = new(); other = TestClient(app); other.post("/api/auth/signin", json=dict(email=mail, password=GOOD))
    assert a.post("/api/auth/password", json=dict(password=GOOD, new="another long phrase")).status_code == 200
    assert other.get("/api/progress").status_code == 401 and a.get("/api/progress").status_code == 200
    token = a.cookies["neet_session"]; a.post("/api/auth/signout")
    assert TestClient(app, cookies={"neet_session": token}).get("/api/progress").status_code == 401


@needs_db
def test_password_guessing_is_slowed(on):
    _, mail = new(); c = TestClient(app)
    codes = [c.post("/api/auth/signin", json=dict(email=mail, password="wrong one")).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    assert mail not in str(db.run("SELECT key FROM {s}.attempts"))


@needs_db
def test_database_trouble_is_reported_without_details(on, monkeypatch, capsys):
    import psycopg
    def broken(*a, **k): raise psycopg.OperationalError("connection to secret-host failed")
    monkeypatch.setattr(db, "run", broken)
    r = TestClient(app, cookies={"neet_session": "x"}, raise_server_exceptions=False).get("/api/progress")
    assert r.status_code == 503 and "secret-host" not in r.text + capsys.readouterr().out


@pytest.mark.parametrize("pw,ok", [("password123", False), ("Password@2027", False), ("P@ssw0rd123!", False), ("Neet@12345", False), ("Asha@Kumari99", False), ("Rahul@2001", False), ("Tr7!vex", False),
    ("aaaaaaaaaaaaaaaaaaaa", False), ("qwertyuiop1234567890", False), ("mangolamp", False), (GOOD, True), ("Tr7!vexmap2", True), ("mango river candle fog", True)])
def test_easy_passwords_are_refused(pw, ok): assert (auth.password_problem(pw, "Asha Kumari", "asha.k@example.com") is None) is ok


def _sign_up(c, email, password=GOOD): return c.post("/api/auth/signup", json=dict(name="Asha", email=email, password=password, agree=True))


@needs_db
def test_an_account_exists_only_after_its_email_is_confirmed(on, letters):
    c, email = TestClient(app), f"{secrets.token_hex(5)}@example.com"
    r = _sign_up(c, email); ticket = r.json()["verify"]; kind, to, code = letters[-1]
    assert r.status_code == 201 and (kind, to) == ("signup", email) and code not in r.text and not c.cookies
    assert not db.run("SELECT 1 FROM {s}.users WHERE email = %s", email) and code not in str(db.run("SELECT code FROM {s}.codes")) and ticket not in str(db.run("SELECT ticket FROM {s}.codes"))
    # somebody else signing up with the same address gets a ticket of their own; the owner's code does not work with it
    other = _sign_up(TestClient(app), email, "stolen words go here").json()["verify"]; theirs = letters[-1][2]
    if theirs != code: assert TestClient(app).post("/api/auth/verify", json=dict(ticket=other, code=code)).status_code == 422
    assert c.post("/api/auth/verify", json=dict(ticket=ticket, code=f"{code[:3]} {code[3:]}")).status_code == 200 and c.get("/api/progress").status_code == 200
    assert TestClient(app).post("/api/auth/verify", json=dict(ticket=ticket, code=code)).status_code == 410        # used up
    assert TestClient(app).post("/api/auth/verify", json=dict(ticket=other, code=theirs)).status_code == 409
    assert TestClient(app).post("/api/auth/signin", json=dict(email=email, password=GOOD)).json()["user"]["email"] == email


@needs_db
def test_codes_run_out_and_can_be_sent_again(on, letters):
    c, email = TestClient(app), f"{secrets.token_hex(5)}@example.com"; ticket = _sign_up(c, email).json()["verify"]; code = letters[-1][2]
    wrong = "000000" if code != "000000" else "111111"; say = lambda x: c.post("/api/auth/verify", json=dict(ticket=ticket, code=x)).status_code
    assert [say(wrong) for _ in range(5)] == [422] * 5 and say(code) == 410
    assert c.post("/api/auth/resend", json=dict(ticket=ticket)).status_code == 200; code = letters[-1][2]
    db.run("UPDATE {s}.codes SET expires_at = now() - interval '1 minute' WHERE email = %s", email); assert say(code) == 410
    sent = [c.post("/api/auth/resend", json=dict(ticket=ticket)).status_code for _ in range(4)]; assert sent == [200, 200, 200, 429]
    assert say(letters[-1][2]) == 200


@needs_db
def test_older_accounts_are_asked_to_confirm_when_they_sign_in(on, letters):
    _, email = None, f"{secrets.token_hex(5)}@example.com"; db.run("INSERT INTO {s}.users (name, email, password, terms) VALUES ('Old', %s, %s, 'x')", email, auth.hash_password("short"))
    c = TestClient(app); assert c.post("/api/auth/signin", json=dict(email=email, password="nope")).status_code == 401 and not letters
    r = c.post("/api/auth/signin", json=dict(email=email, password="short")).json(); assert "user" not in r and not c.cookies and letters[-1][0] == "verify"
    assert c.post("/api/auth/verify", json=dict(ticket=r["verify"], code=letters[-1][2])).status_code == 200 and c.get("/api/progress").status_code == 200


@needs_db
def test_password_reset_by_email(on, letters):
    a, email = TestClient(app), f"{secrets.token_hex(5)}@example.com"; t = _sign_up(a, email).json()["verify"]; a.post("/api/auth/verify", json=dict(ticket=t, code=letters[-1][2]))
    c = TestClient(app); r = c.post("/api/auth/forgot", json=dict(email=email)); n = len(letters); code = letters[-1][2]
    nobody = c.post("/api/auth/forgot", json=dict(email="nobody@example.com")); assert nobody.status_code == r.status_code == 200 and nobody.json().keys() == r.json().keys() and len(letters) == n
    assert c.post("/api/auth/resend", json=dict(ticket=nobody.json()["verify"])).status_code == 200 and len(letters) == n
    go = lambda **k: c.post("/api/auth/reset", json={**dict(ticket=r.json()["verify"], code=code, new="a brand new long phrase"), **k})
    assert go(new="password123").status_code == 422 and go().status_code == 200                     # a weak password does not use up the code
    assert c.get("/api/progress").status_code == 200 and a.get("/api/progress").status_code == 401   # every other device is signed out
    assert TestClient(app).post("/api/auth/signin", json=dict(email=email, password=GOOD)).status_code == 401


def test_no_reset_without_mail(monkeypatch):
    monkeypatch.setattr(db, "enabled", lambda: True); assert TestClient(app).post("/api/auth/forgot", json=dict(email="a@example.com")).status_code == 503


def test_the_email_itself(monkeypatch):
    out = []
    class Server:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def login(self, *a): pass
        def send_message(self, m): out.append(m)
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", Server)
    for k, v in dict(SMTP_HOST="smtp.example.com", SMTP_USER="u", SMTP_PASSWORD="secret", MAIL_FROM="NEET Forecast <codes@example.com>").items(): monkeypatch.setenv(k, v)
    mail.send_code("signup", "asha@example.com", "012345", 15); m = out[0]
    assert "012345" in m["Subject"] and m["To"] == "asha@example.com" and all("012345" in p.get_content() for p in m.iter_parts())


@needs_db
def test_only_the_owner_sees_the_admin_figures(on):
    urls = ["/api/admin/summary", "/api/admin/users", "/api/admin/users/00000000-0000-0000-0000-000000000000"]
    c, email = new("Owner"); s, student = new("Student 100%")
    assert all(TestClient(app).get(u).status_code == 401 for u in urls) and all(c.get(u).status_code == 403 for u in urls)
    assert "Sign up" in db.main(["admin", "nobody@example.com"]) and "/admin" in db.main(["admin", email]) and c.get("/api/auth/me").json()["user"]["admin"]
    s.put("/api/progress", json=dict(key="neet:2027:0", value={"1": 2, "7": 0})); s.put("/api/progress", json=dict(key="neet:rev", value={"x/1": {"n": 1, "due": 1}}))
    r = c.get("/api/admin/users", params=dict(q="100%")).json(); assert r["total"] == 1; u = r["users"][0]
    assert (u["email"], u["answered"], u["papers"], u["revised"], u["confirmed"]) == (student, 2, 1, 1, False) and "password" not in u and u["seen"]
    d = c.get(f"/api/admin/users/{u['id']}").json(); assert len(d["days"]) == 1 and d["papers"][0]["answered"] == 2 and 0 <= d["papers"][0]["right"] <= 2
    assert [c.get("/api/admin/users", params=dict(sort=x)).status_code for x in ("name", "joined", "answers", "seen", "1;drop")] == [200] * 5
    db.main(["admin", email, "off"]); assert c.get(urls[0]).status_code == 403


@needs_db
def test_visits_are_counted_without_personal_details(on):
    c, email = new("Owner"); db.main(["admin", email]); body = dict(page="/app", load=1300, tabs=["paper", "<b>"], calls={"paper": [90, 700, 700, 9000], "../x": [1]})
    before = c.get("/api/admin/summary?days=7").json(); assert c.post("/api/beat", json=body).status_code == 204
    assert c.post("/api/beat", json=dict(page="/secret?token=1")).status_code == 204 and c.post("/api/beat", json=body, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    admin.failed(type("R", (), dict(scope=dict(route=type("P", (), dict(path="/api/paper/{year}"))))))
    s = c.get("/api/admin/summary?days=7").json(); pages = {p["name"]: p for p in s["pages"]}
    assert pages["/app"]["n"] == 1 + sum(p["n"] for p in before["pages"]) and pages["/app"]["p75"] == 1800 and len(pages) == 1
    assert s["tabs"] == [dict(name="paper", n=1)] and s["calls"] == [dict(name="paper", n=4, p75=800)] and s["errors"] == [dict(name="/api/paper/{year}", n=1)]
    assert len(s["series"]) == 7 and s["series"][-1]["views"] == 1 and s["users"]["total"] >= 1 and s["active"]["today"] >= 1
    columns = {r[0] for r in db.run("SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = 'stats'", db.schema())}; assert columns == {"day", "kind", "name", "bucket", "n"}


@needs_db
def test_older_tables_are_brought_up_to_date_by_themselves(on):
    keep = os.environ["DB_SCHEMA"]; old = "neet_test_old_" + secrets.token_hex(4); first = db.TABLES[:db.TABLES.index("ALTER TABLE")]
    with db.pool().connection() as c: c.execute(first.replace("{s}", old))
    try:
        os.environ["DB_SCHEMA"] = old; db.run("INSERT INTO {s}.users (name, email, password, terms) VALUES ('Old', 'old@example.com', 'x', 'x')"); db.close()
        assert db.run("SELECT email, verified_at, is_admin FROM {s}.users") == [("old@example.com", None, False)] and db.run("SELECT count(*) FROM {s}.stats") == [(0,)]
    finally: db.run(f"DROP SCHEMA {old} CASCADE"); os.environ["DB_SCHEMA"] = keep; db.close()


def test_textbook_pages_are_passed_on_not_stored(monkeypatch):
    monkeypatch.setattr(db, "enabled", lambda: False); c = TestClient(app); url = "/api/ncert-file/kebo103?from=0&to=100"
    monkeypatch.setattr(study, "official", lambda f, a, b: (b"x" * (b - a), 5180471, True)); monkeypatch.setattr(study, "source", lambda: "file")
    r = c.get(url); assert r.status_code == 200 and len(r.content) == 100 and r.headers["x-size"] == "5180471"
    assert [c.get(f"/api/ncert-file/{f}?from=0&to=9").status_code for f in ("zzzz999", "..%2f.env", "kebo103x")] == [404] * 3
    def down(*a): raise ConnectionError("status 403")
    monkeypatch.setattr(study, "official", down); r = c.get(url); assert r.status_code == 502 and r.headers["x-why"] == "status 403"
    monkeypatch.setattr(study, "source", lambda: ""); assert c.get(url).status_code == 404
