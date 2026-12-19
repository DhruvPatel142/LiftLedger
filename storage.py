"""Small SQL adapter. Both engines use the same business tables."""
import hashlib
import hmac
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXTRA = """
CREATE TABLE IF NOT EXISTS ledger_users(
    username TEXT PRIMARY KEY, salt TEXT NOT NULL, digest TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin','desk')), enabled INTEGER DEFAULT 1 NOT NULL
);
CREATE TABLE IF NOT EXISTS ledger_events(
    happened TIMESTAMP DEFAULT CURRENT_TIMESTAMP, actor TEXT, action TEXT, reference TEXT
);
CREATE INDEX IF NOT EXISTS ledger_member_status ON subscription(memberid,status,enddate);
CREATE INDEX IF NOT EXISTS ledger_visits ON attendance(checkintimestamp);
"""


def source(name):
    return (ROOT / name).read_text(encoding="utf8")


def digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768,
                          r=8, p=2, maxmem=67108864).hex()


class Store:
    def __init__(self, path=":memory:", dsn=None):
        self.pg = dsn is not None
        self.errors = (sqlite3.Error,)
        if self.pg:
            import psycopg
            self.errors = (psycopg.Error,)
            self.db = psycopg.connect(dsn, autocommit=True)
            self.run("SET search_path TO gym")
        else:
            self.db = sqlite3.connect(path, isolation_level=None)
            self.db.create_function("regexp", 2, lambda p, v: v is None or bool(re.fullmatch(p, v)))
            self.run("PRAGMA foreign_keys=ON")

    def run(self, sql, *args):
        if self.pg and args:
            sql = sql.replace("?", "%s")
        return self.db.execute(sql, args or None) if self.pg else self.db.execute(sql, args)

    def rows(self, sql, *args):
        return self.run(sql, *args).fetchall()

    def one(self, sql, *args):
        row = self.run(sql, *args).fetchone()
        if row is None:
            raise ValueError("No matching record. Check the ID and status.")
        return row

    @contextmanager
    def transaction(self):
        # FitZone uses integer keys without sequences. Serialize app writers
        # before allocating keys, including during first-account creation.
        self.run("BEGIN" if self.pg else "BEGIN IMMEDIATE")
        try:
            if self.pg:
                self.run("SELECT pg_advisory_xact_lock(948261)")
            yield
            self.run("COMMIT")
        except BaseException:
            self.run("ROLLBACK")
            raise

    def setup(self):
        with self.transaction():
            if self.pg:
                self.run("CREATE SCHEMA IF NOT EXISTS gym")
                fresh = self.one("SELECT to_regclass('gym.member') IS NULL")[0]
            else:
                fresh = not self.rows("SELECT 1 FROM sqlite_master WHERE lower(name)='member'")
            script = EXTRA
            if fresh:
                ddl = source("schema.sql")
                if not self.pg:
                    ddl = ddl.replace(" ~ ", " REGEXP ").replace(
                        "CURRENT_DATE - INTERVAL '15 YEARS'", "(CAST(substr(CURRENT_DATE,1,4) AS INT)-15)||substr(CURRENT_DATE,5)")
                script = ddl + "\n" + source("catalog.sql") + "\n" + EXTRA
            for stmt in script.split(";"):
                if stmt.strip():
                    self.run(stmt)

    def next_id(self, table, key):
        # Identifiers come exclusively from internal constants.
        return self.one(f"SELECT COALESCE(MAX({key}),0)+1 FROM {table}")[0]

    def create_user(self, name, password, role):
        if not re.fullmatch(r"[a-z0-9_.-]{3,32}", name) or len(password) < 10:
            raise ValueError("Use a 3–32 character lowercase username and a 10+ character password.")
        salt = os.urandom(16).hex()
        self.run("INSERT INTO ledger_users(username,salt,digest,role) VALUES (?,?,?,?)",
                 name, salt, digest(password, salt), role)

    def bootstrap(self, name, password):
        with self.transaction():
            if self.rows("SELECT 1 FROM ledger_users"):
                raise ValueError("Already initialized.")
            self.create_user(name, password, "admin")

    def login(self, name, password):
        row = self.rows("SELECT salt,digest,role FROM ledger_users WHERE username=? AND enabled=1", name)
        salt, expected, role = row[0] if row else ("00"*16, "", None)
        if not hmac.compare_digest(digest(password, salt), expected):
            raise ValueError("Invalid username or password.")
        return role
