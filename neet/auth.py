"""Sign up, sign in and saved study progress."""
from __future__ import annotations
import base64, hashlib, hmac, json, os, re, secrets, threading, unicodedata
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import db, mail
from .paper import FIRST_YEAR, LAST_YEAR

TERMS = "2026-12-23"            # change when /terms or /privacy changes in a way people must accept again
DAYS = 30
N, R, P = 2 ** 15, 8, 3         # scrypt cost: about 32 MB and a fraction of a second per check
_busy = threading.Semaphore(4)  # so a burst of sign-ins cannot use up the memory

router = APIRouter(prefix="/api")


# ---------- passwords ----------
def _scrypt(pw: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    with _busy:
        return hashlib.scrypt(unicodedata.normalize("NFKC", pw).encode(), salt=salt, n=n, r=r, p=p, maxmem=256 * n * r, dklen=32)


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    return "$".join(["scrypt", str(N), str(R), str(P), base64.b64encode(salt).decode(), base64.b64encode(_scrypt(pw, salt, N, R, P)).decode()])


def check_password(pw: str, stored: str) -> bool:
    _, n, r, p, salt, want = stored.split("$")
    return hmac.compare_digest(_scrypt(pw, base64.b64decode(salt), int(n), int(r), int(p)), base64.b64decode(want))


_dummy = None


def _waste_time(pw: str):
    """An unknown email must take as long as a wrong password."""
    global _dummy
    _dummy = _dummy or hash_password("nobody")
    check_password(pw, _dummy)


WEAK = json.loads((Path(__file__).parent / "weak.json").read_text(encoding="utf8"))
_plain = str.maketrans(WEAK["swaps"])


def _left(s: str, words: list[str]) -> str:
    """What remains once common words, names, years, runs such as 123 or qwe, and repeats are taken out."""
    for w in sorted({w for w in words if len(w) > 2}, key=len, reverse=True): s = s.replace(w, " ")
    s = re.sub(r"(?:19|20)\d\d", " ", s); s = re.sub(r"(.)\1{2,}", " ", s); out, i = "", 0
    while i < len(s):
        n = next((n for n in range(len(s) - i, 2, -1) if any(s[i:i + n] in r for r in WEAK["runs"])), 0)
        if n: i += n; out += " "
        else: out += s[i]; i += 1
    return re.sub(r"[\W_]", "", out)


def password_problem(pw: str, name: str = "", email: str = "") -> str | None:
    """The same rules are in frontend/src/lib/password.ts, which shows them while you type. This is the check that counts."""
    if len(pw) < 10: return "Use at least 10 characters."
    kinds = sum(bool(re.search(p, pw)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    if len(pw) < 16 and kinds < 3: return "Mix in capital letters, numbers and symbols, or use a longer phrase of 16 characters or more."
    low = pw.lower(); mine = [w for w in re.split(r"[\W_\d]+", f"{name} {email.split('@')[0]}".lower()) if w]
    # looked at twice, because P@ssw0rd is only "password" once the look-alike characters are undone
    left = min((_left(low, WEAK["words"] + mine), _left(_left(low, []).translate(_plain), WEAK["words"] + mine), _left(low.translate(_plain), WEAK["words"] + mine)), key=len)
    if len(left) < 7 or len(set(left)) < 5: return "This is too easy to guess. Leave out names, common words and runs like 123, or try four unrelated words."
    return None


# ---------- requests ----------
def error(status: int, message: str, field: str = ""):
    return HTTPException(status, dict(message=message, field=field))


def on():
    if not db.enabled(): raise error(503, "Accounts are not set up on this server.")


def same_site(request: Request):
    """Refuse changes sent from another website."""
    site, origin = request.headers.get("sec-fetch-site"), request.headers.get("origin")
    if site and site not in ("same-origin", "none"): raise error(403, "This request came from another website.")
    if origin and urlsplit(origin).netloc != request.headers.get("host"): raise error(403, "This request came from another website.")


def secure(request: Request) -> bool: return db.HOSTED or request.url.scheme == "https"
def cookie_name(request: Request) -> str: return "__Host-neet" if secure(request) else "neet_session"


def client(request: Request) -> str:
    # Vercel sets x-real-ip itself; anywhere else the header could be faked, so it is ignored.
    return (request.headers.get("x-real-ip") if db.HOSTED else None) or (request.client.host if request.client else "?")


def keyed(purpose: str, text: str) -> str:
    """A hash that cannot be worked out from a copy of the database alone."""
    return hmac.new(hashlib.sha256(purpose.encode() + db.url().encode()).digest(), text.encode(), "sha256").hexdigest()


def limit(kind: str, who: str, most: int, minutes: int):
    """Count an attempt; refuse when there are too many. Only a keyed hash of the address is stored."""
    key = kind + ":" + keyed("attempts", who)[:32]
    n = db.run("""INSERT INTO {s}.attempts AS a (key, n, resets_at) VALUES (%s, 1, now() + %s * interval '1 minute')
        ON CONFLICT (key) DO UPDATE SET n = CASE WHEN a.resets_at < now() THEN 1 ELSE a.n + 1 END,
          resets_at = CASE WHEN a.resets_at < now() THEN excluded.resets_at ELSE a.resets_at END RETURNING n""", key, minutes)[0][0]
    if n > most: raise error(429, f"Too many attempts. Wait {minutes} minutes and try again.")


def _digest(token: str) -> bytes: return hashlib.sha256(token.encode()).digest()


def start_session(request: Request, response: Response, uid, conn=None):
    token = secrets.token_urlsafe(32)      # only its hash is stored, so a copy of the database cannot sign anyone in
    db.run("INSERT INTO {s}.sessions (token, user_id, expires_at) VALUES (%s, %s, now() + %s * interval '1 day')", _digest(token), uid, DAYS, conn=conn)
    response.set_cookie(cookie_name(request), token, max_age=DAYS * 86400, httponly=True, secure=secure(request), samesite="lax", path="/")


def end_cookie(request: Request, response: Response):
    response.delete_cookie(cookie_name(request), path="/", secure=secure(request), httponly=True, samesite="lax")


def current(request: Request) -> dict | None:
    token = request.cookies.get(cookie_name(request))
    if not token or len(token) > 100: return None
    rows = db.run("""SELECT u.id, u.name, u.email, u.is_admin, u.last_seen IS NULL OR u.last_seen < now() - interval '10 minutes' OR u.last_seen::date < current_date
        FROM {s}.sessions x JOIN {s}.users u ON u.id = x.user_id WHERE x.token = %s AND x.expires_at > now()""", _digest(token))
    if not rows: return None
    uid, name, email, admin, stale = rows[0]
    if stale:           # at most one write every ten minutes
        db.run("""WITH u AS (UPDATE {s}.users SET last_seen = now() WHERE id = %s RETURNING id)
            INSERT INTO {s}.activity (day, user_id) SELECT current_date, id FROM u ON CONFLICT DO NOTHING""", uid)
    return dict(id=str(uid), name=name, email=email, admin=admin)


def user(request: Request, _=Depends(on)) -> dict:
    u = current(request)
    if not u: raise error(401, "Sign in to continue.")
    return u


def admin(u: dict = Depends(user)) -> dict:
    if not u["admin"]: raise error(403, "This page is for the site's owner.")
    return u


def member(request: Request) -> dict | None:
    """Guards the study tools. A personal copy without a database is open; a hosted one never is."""
    if not db.enabled() and not db.HOSTED: return None
    on()
    return user(request)


# ---------- accounts ----------
class SignIn(BaseModel):
    email: str = Field(max_length=300)
    password: str = Field(max_length=200)


class SignUp(SignIn):
    name: str = Field(max_length=200)
    agree: bool = False


class Change(BaseModel):
    password: str = Field(max_length=200)
    new: str = Field(max_length=200)


class Ticket(BaseModel):
    ticket: str = Field(max_length=100)


class Code(Ticket):
    code: str = Field(max_length=20)


class Reset(Code):
    new: str = Field(max_length=200)


class Email(BaseModel):
    email: str = Field(max_length=300)


class Confirm(BaseModel):
    password: str = Field(max_length=200)


guard = [Depends(on), Depends(same_site)]
clean_email = lambda s: unicodedata.normalize("NFKC", s).strip().lower()


@router.get("/auth/me")
def me(request: Request):
    """accounts=False means a personal copy that needs no sign-in."""
    return dict(accounts=db.enabled() or db.HOSTED, user=current(request) if db.enabled() else None, mail=mail.enabled())


# ---------- codes sent by email ----------
MINUTES, TRIES = 15, 5


def _new_code() -> str: return f"{secrets.randbelow(10 ** 6):06d}"


def _mail_code(kind: str, email: str, code: str):
    try: mail.send_code(kind, email, code, MINUTES)
    except mail.NotSent as e:
        raise error(422, "This address turned our email away. Check the spelling.", "email") if e.refused else error(503, "The email could not be sent right now. Try again in a few minutes.") from None


def issue(request: Request, kind: str, email: str, uid=None, name=None, password=None) -> dict:
    """Send a code. The ticket goes only to the browser that asked, and a code works only together with its ticket, so
    somebody who signs up with your address cannot get their password onto your account."""
    limit("codes", client(request), 30, 60); limit("code", email, 5, 60)
    ticket, code = secrets.token_urlsafe(32), _new_code(); t = _digest(ticket)
    db.run("DELETE FROM {s}.codes WHERE expires_at < now() - interval '1 hour'")
    db.run("INSERT INTO {s}.codes (ticket, kind, email, user_id, name, password, terms, code, expires_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now() + %s * interval '1 minute')",
           t, kind, email, uid, name, password, TERMS, keyed("code", ticket + code), MINUTES)
    if kind != "reset" or uid:            # nobody to write to: answer the same way, send nothing
        try: _mail_code(kind, email, code)
        except HTTPException: db.run("DELETE FROM {s}.codes WHERE ticket = %s", t); raise
    return dict(verify=ticket, email=email)


def try_code(body: Code, *kinds: str):
    """The guess is counted before it is compared, so guesses cannot be raced."""
    rows = db.run("UPDATE {s}.codes SET tries = tries + 1 WHERE ticket = %s AND kind = ANY(%s) AND expires_at > now() AND tries < %s RETURNING code", _digest(body.ticket), list(kinds), TRIES)
    if not rows: raise error(410, "This code no longer works. Ask for a new one.", "code")
    if not hmac.compare_digest(rows[0][0], keyed("code", body.ticket + re.sub(r"\s", "", body.code))): raise error(422, "That code is not right. Check the newest email from us.", "code")


def use_up(body: Code, conn) -> tuple:
    rows = db.run("DELETE FROM {s}.codes WHERE ticket = %s RETURNING kind, email, user_id, name, password, terms", _digest(body.ticket), conn=conn)
    if not rows: raise error(410, "This code no longer works. Ask for a new one.", "code")
    return rows[0]


@router.post("/auth/verify", dependencies=guard)
def verify(body: Code, request: Request, response: Response):
    """Finish a sign-up, or confirm the email of an account made before codes existed."""
    limit("verify", client(request), 60, 60); try_code(body, "signup", "verify")
    with db.pool().connection() as c:
        kind, email, uid, name, password, terms = use_up(body, c)
        if kind == "signup":
            rows = db.run("INSERT INTO {s}.users (name, email, password, terms, verified_at) VALUES (%s, %s, %s, %s, now()) ON CONFLICT (email) DO NOTHING RETURNING id", name, email, password, terms, conn=c)
            if not rows: raise error(409, "There is already an account with this email. Sign in instead.", "code")
            uid = rows[0][0]
        else: db.run("UPDATE {s}.users SET verified_at = now() WHERE id = %s", uid, conn=c)
        start_session(request, response, uid, conn=c)
    return dict(ok=True)


@router.post("/auth/resend", dependencies=guard)
def resend(body: Ticket, request: Request):
    t = _digest(body.ticket); rows = db.run("SELECT kind, email, user_id FROM {s}.codes WHERE ticket = %s", t)
    limit("codes", client(request), 30, 60)
    if not rows: raise error(410, "This took too long. Start again.", "code")
    limit("code", rows[0][1], 5, 60); code = _new_code()
    db.run("UPDATE {s}.codes SET code = %s, tries = 0, expires_at = now() + %s * interval '1 minute' WHERE ticket = %s", keyed("code", body.ticket + code), MINUTES, t)
    if rows[0][0] != "reset" or rows[0][2]: _mail_code(rows[0][0], rows[0][1], code)
    return dict(ok=True)


@router.post("/auth/forgot", dependencies=guard)
def forgot(body: Email, request: Request):
    """Says the same thing whether or not the account exists."""
    if not mail.enabled(): raise error(503, "Password reset by email is not set up on this server yet.")
    email = clean_email(body.email); rows = db.run("SELECT id FROM {s}.users WHERE email = %s", email)
    return issue(request, "reset", email, uid=rows[0][0] if rows else None)


@router.post("/auth/reset", dependencies=guard)
def reset(body: Reset, request: Request, response: Response):
    """Sets a new password, signs out every device and signs this one in. The code also proves the email."""
    limit("verify", client(request), 60, 60)
    rows = db.run("SELECT u.name, u.email FROM {s}.codes c JOIN {s}.users u ON u.id = c.user_id WHERE c.ticket = %s", _digest(body.ticket))
    if p := password_problem(body.new, *(rows[0] if rows else ())): raise error(422, p, "new")      # before the code is used up
    try_code(body, "reset"); hashed = hash_password(body.new)
    with db.pool().connection() as c:
        uid = use_up(body, c)[2]
        db.run("UPDATE {s}.users SET password = %s, verified_at = coalesce(verified_at, now()) WHERE id = %s", hashed, uid, conn=c)
        db.run("DELETE FROM {s}.sessions WHERE user_id = %s", uid, conn=c)
        start_session(request, response, uid, conn=c)
    return dict(ok=True)


# ---------- signing up, in and out ----------


@router.post("/auth/signup", dependencies=guard, status_code=201)
def signup(body: SignUp, request: Request, response: Response):
    name = " ".join("".join(c for c in body.name if c.isprintable()).split()); email = clean_email(body.email)
    if not 1 <= len(name) <= 60: raise error(422, "Enter your name, up to 60 characters.", "name")
    if len(email) > 254 or not re.fullmatch(r"[^\s@<>\"',;:]+@[^\s@<>\"',;:.]+(\.[^\s@<>\"',;:.]+)+", email): raise error(422, "Enter a full email address, such as name@example.com.", "email")
    if p := password_problem(body.password, name, email): raise error(422, p, "password")
    if not body.agree: raise error(422, "Accept the terms to create an account.", "agree")
    limit("up", client(request), 20, 60)
    if p := mail.problem(email): raise error(422, p, "email")
    if db.run("SELECT 1 FROM {s}.users WHERE email = %s", email): raise error(409, "There is already an account with this email. Sign in instead.", "email")
    hashed = hash_password(body.password)
    if mail.enabled(): return issue(request, "signup", email, name=name, password=hashed)       # no account until the code comes back
    with db.pool().connection() as c:
        rows = db.run("INSERT INTO {s}.users (name, email, password, terms) VALUES (%s, %s, %s, %s) ON CONFLICT (email) DO NOTHING RETURNING id", name, email, hashed, TERMS, conn=c)
        if not rows: raise error(409, "There is already an account with this email. Sign in instead.", "email")
        start_session(request, response, rows[0][0], conn=c)
    return dict(user=dict(id=str(rows[0][0]), name=name, email=email))


@router.post("/auth/signin", dependencies=guard)
def signin(body: SignIn, request: Request, response: Response):
    email, ip = clean_email(body.email), client(request)
    limit("in", ip, 60, 15); limit("pair", f"{ip} {email}", 10, 15); limit("mail", email, 100, 60)
    rows = db.run("SELECT id, name, email, password, verified_at FROM {s}.users WHERE email = %s", email)
    if not rows: _waste_time(body.password)
    if not rows or not check_password(body.password, rows[0][3]): raise error(401, "The email or password is not right.", "password")
    if mail.enabled() and not rows[0][4]: return issue(request, "verify", email, uid=rows[0][0])
    start_session(request, response, rows[0][0])
    db.run("DELETE FROM {s}.sessions WHERE expires_at < now()"); db.run("DELETE FROM {s}.attempts WHERE resets_at < now()")
    db.run("DELETE FROM {s}.activity WHERE day < current_date - 90"); db.run("DELETE FROM {s}.stats WHERE day < current_date - 400")
    return dict(user=dict(id=str(rows[0][0]), name=rows[0][1], email=rows[0][2]))


@router.post("/auth/signout", dependencies=guard)
def signout(request: Request, response: Response):
    token = request.cookies.get(cookie_name(request))
    if token: db.run("DELETE FROM {s}.sessions WHERE token = %s", _digest(token))
    end_cookie(request, response)
    return dict(ok=True)


def _confirm(u: dict, pw: str):
    limit("pair", u["id"], 10, 15)
    rows = db.run("SELECT password FROM {s}.users WHERE id = %s", u["id"])
    if not rows or not check_password(pw, rows[0][0]): raise error(403, "The current password is not right.", "password")


@router.post("/auth/password", dependencies=guard)
def change_password(body: Change, request: Request, response: Response, u: dict = Depends(user)):
    """Also signs out every other device."""
    _confirm(u, body.password)
    if p := password_problem(body.new, u["name"], u["email"]): raise error(422, p, "new")
    hashed = hash_password(body.new)
    with db.pool().connection() as c:
        db.run("UPDATE {s}.users SET password = %s WHERE id = %s", hashed, u["id"], conn=c)
        db.run("DELETE FROM {s}.sessions WHERE user_id = %s", u["id"], conn=c)
        start_session(request, response, u["id"], conn=c)
    return dict(ok=True)


@router.post("/auth/delete", dependencies=guard)
def delete_account(body: Confirm, request: Request, response: Response, u: dict = Depends(user)):
    """Removes the account, its sessions and all saved progress at once."""
    _confirm(u, body.password)
    db.run("DELETE FROM {s}.users WHERE id = %s", u["id"])
    end_cookie(request, response)
    return dict(ok=True)


# ---------- saved progress ----------
KEY = re.compile(r"neet:(?:(rev)|(?:(flags):)?(\d{4}):\d)")
_int = lambda x, lo, hi: type(x) is int and lo <= x <= hi


def valid(key: str, v) -> bool:
    """Only the three things the site saves, in the shape it saves them."""
    m = KEY.fullmatch(key)
    if not m or (m[3] and not FIRST_YEAR <= int(m[3]) <= LAST_YEAR): return False
    if m[2]: return isinstance(v, list) and len(v) <= 180 and all(_int(x, 1, 180) for x in v)
    if not isinstance(v, dict): return False
    if m[1]:
        return len(v) <= 400 and all(re.fullmatch(r"[A-Za-z0-9-]{1,80}/\d{1,2}", t) and isinstance(o, dict) and set(o) <= {"n", "due", "missed"}
            and _int(o.get("n"), 0, 10 ** 6) and _int(o.get("due"), 0, 10 ** 14) and isinstance(o.get("missed", []), list) and len(o.get("missed", [])) <= 2000
            and all(isinstance(q, str) and re.fullmatch(r"\d{4}:\d\.\d{1,3}", q) for q in o.get("missed", [])) for t, o in v.items())
    return all(re.fullmatch(r"\d{1,3}", n) and 1 <= int(n) <= 180 and _int(a, 0, 3) for n, a in v.items())


class Item(BaseModel):
    key: str = Field(max_length=40)
    value: dict | list


@router.get("/progress")
def progress(u: dict = Depends(user)):
    return dict(user=u, items={k: v for k, v in db.run("SELECT key, value FROM {s}.progress WHERE user_id = %s", u["id"])})


@router.put("/progress", dependencies=guard)
def save(body: Item, u: dict = Depends(user)):
    from psycopg.types.json import Jsonb
    if not valid(body.key, body.value): raise error(422, "This cannot be saved.")
    if body.value: db.run("INSERT INTO {s}.progress (user_id, key, value) VALUES (%s, %s, %s) ON CONFLICT (user_id, key) DO UPDATE SET value = excluded.value, updated_at = now()", u["id"], body.key, Jsonb(body.value))
    else: db.run("DELETE FROM {s}.progress WHERE user_id = %s AND key = %s", u["id"], body.key)
    return dict(ok=True)
