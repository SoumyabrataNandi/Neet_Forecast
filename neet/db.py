"""Accounts database (Postgres). The tables are made the first time the site uses the database.

python -m neet.db                      make or update the tables now, and count the accounts
python -m neet.db admin EMAIL          let this account open /admin (its email then counts as confirmed)
python -m neet.db admin EMAIL off      take that away

The connection address is a secret. It is read from the DATABASE_URL environment variable, or from the
git-ignored .env file on your own computer. Never write it in code, docs, tests, logs or an issue.
"""
from __future__ import annotations
import logging, os, re, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOSTED = bool(os.environ.get("VERCEL"))


def setting(name: str) -> str:
    """Environment first, so an empty variable switches a setting off; then .env."""
    if name in os.environ: return os.environ[name].strip()
    try: lines = (ROOT / ".env").read_text(encoding="utf8").splitlines()
    except OSError: return ""
    for line in lines:
        k, _, v = line.partition("=")
        if k.strip() == name: return v.strip().strip("\"'")
    return ""


def url() -> str: return setting("DATABASE_URL")


def schema() -> str:
    s = setting("DB_SCHEMA") or "neet"
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,40}", s): raise ValueError("DB_SCHEMA may use only a-z, 0-9 and _")
    return s


def enabled() -> bool: return bool(url())


TABLES = """
CREATE SCHEMA IF NOT EXISTS {s};
CREATE TABLE IF NOT EXISTS {s}.users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  email text NOT NULL UNIQUE CHECK (email = lower(email)),
  password text NOT NULL,
  terms text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS {s}.sessions (
  token bytea PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES {s}.users ON DELETE CASCADE,
  expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_user ON {s}.sessions (user_id);
CREATE TABLE IF NOT EXISTS {s}.progress (
  user_id uuid NOT NULL REFERENCES {s}.users ON DELETE CASCADE,
  key text NOT NULL,
  value jsonb NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, key)
);
CREATE TABLE IF NOT EXISTS {s}.attempts (
  key text PRIMARY KEY,
  n int NOT NULL,
  resets_at timestamptz NOT NULL
);
ALTER TABLE {s}.users ADD COLUMN IF NOT EXISTS verified_at timestamptz;
ALTER TABLE {s}.users ADD COLUMN IF NOT EXISTS is_admin boolean NOT NULL DEFAULT false;
ALTER TABLE {s}.users ADD COLUMN IF NOT EXISTS last_seen timestamptz;
CREATE TABLE IF NOT EXISTS {s}.codes (
  ticket bytea PRIMARY KEY,
  kind text NOT NULL,
  email text NOT NULL,
  user_id uuid REFERENCES {s}.users ON DELETE CASCADE,
  name text, password text, terms text,
  code text NOT NULL,
  tries int NOT NULL DEFAULT 0,
  expires_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS {s}.activity (
  day date NOT NULL,
  user_id uuid NOT NULL REFERENCES {s}.users ON DELETE CASCADE,
  PRIMARY KEY (day, user_id)
);
CREATE TABLE IF NOT EXISTS {s}.stats (
  day date NOT NULL,
  kind text NOT NULL,
  name text NOT NULL,
  bucket int NOT NULL,
  n int NOT NULL,
  PRIMARY KEY (day, kind, name, bucket)
);
"""
NEWEST = "stats"       # the last table above: when it is missing, the tables are older than this code

_pool = None
_ready = False
_lock = threading.Lock()


def pool():
    global _pool
    with _lock:
        if _pool is None:
            from psycopg_pool import ConnectionPool
            logging.getLogger("psycopg.pool").setLevel(logging.CRITICAL)      # its warnings name the server
            # Idle connections are dropped quickly so a sleeping server does not hold them.
            # prepare_threshold=None: Neon's pooled address does not keep prepared statements.
            _pool = ConnectionPool(url(), min_size=0, max_size=4, timeout=10, max_idle=60, open=True, name="accounts",
                                   check=ConnectionPool.check_connection, kwargs=dict(prepare_threshold=None, connect_timeout=8))
        return _pool


def close():
    global _pool, _ready
    with _lock:
        if _pool: _pool.close()
        _pool, _ready = None, False


def _prepare(c):
    """Bring the tables up to date once per process, so a new version of the site never meets old tables."""
    global _ready
    if not c.execute("SELECT to_regclass(%s)", (f"{schema()}.{NEWEST}",)).fetchone()[0]:
        c.execute("SELECT pg_advisory_xact_lock(7331)")      # two servers may start together
        c.execute(TABLES.replace("{s}", schema()))
    c.commit(); _ready = True


def run(sql: str, *args, conn=None):
    """Run one statement; {s} is the schema. Returns the rows, if any. Values always go in as parameters."""
    q = sql.replace("{s}", schema())
    if conn is None:
        with pool().connection() as c:
            if not _ready: _prepare(c)
            return run(sql, *args, conn=c)
    cur = conn.execute(q, args)
    return cur.fetchall() if cur.description else []


def create():
    with pool().connection() as c: c.execute(TABLES.replace("{s}", schema()))


def main(args: list[str]) -> str:
    if args[:1] == ["admin"] and len(args) in (2, 3) and args[2:] in ([], ["off"]):
        on = len(args) == 2; email = args[1].strip().lower()
        n = run("UPDATE {s}.users SET is_admin = %s, verified_at = CASE WHEN %s THEN coalesce(verified_at, now()) ELSE verified_at END WHERE email = %s RETURNING 1", on, on, email)
        if not n: return "There is no account with that email. Sign up on the site first, then run this again."
        return "Done. Sign in and open /admin." if on else "Done. That account can no longer open /admin."
    if args: return __doc__.split("\n\n")[1]
    create()
    return f"Tables are ready in schema '{schema()}'. Accounts: {run('SELECT count(*) FROM {s}.users')[0][0]}"


if __name__ == "__main__":
    import sys
    if not enabled(): raise SystemExit("Set DATABASE_URL first (see .env.example).")
    try: print(main(sys.argv[1:]))
    except Exception as e: raise SystemExit(f"The database could not be used ({type(e).__name__}). Check DATABASE_URL in .env.") from None
    finally: close()
