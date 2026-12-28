"""SQLite store: cached replies, one row per client call, one row per upstream try."""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS responses (
    key TEXT PRIMARY KEY, created_at TEXT, provider TEXT, model TEXT, sample INTEGER,
    request TEXT, response TEXT
);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY, at TEXT, run TEXT, sample INTEGER, provider TEXT, model TEXT,
    source TEXT, status INTEGER, prompt_tokens INTEGER, completion_tokens INTEGER,
    seconds REAL, served_model TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY, at TEXT, day TEXT, run TEXT, provider TEXT, model TEXT,
    status INTEGER, seconds REAL, usd REAL
);
CREATE TABLE IF NOT EXISTS turns (tool_call_id TEXT PRIMARY KEY, blocks TEXT);
CREATE TABLE IF NOT EXISTS batches (id TEXT PRIMARY KEY, at TEXT, provider TEXT, done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS batch_items (batch_id TEXT, key TEXT, item TEXT, PRIMARY KEY (batch_id, key));
CREATE INDEX IF NOT EXISTS batch_items_by_key ON batch_items (key);
CREATE INDEX IF NOT EXISTS attempts_by_day ON attempts (provider, day);
"""


def request_key(provider: str, payload: dict, sample: int) -> str:
    """Hash of everything that can change the reply.

    `sample` separates deliberate repeats of the same request. `user` is only a
    tracing label, so it is left out.
    """
    body = {k: v for k, v in payload.items() if k != "user"}
    text = json.dumps([provider, sample, body], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Store:
    def __init__(self, path: str | Path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)

    def get(self, key: str) -> dict | None:
        row = self.db.execute("SELECT response FROM responses WHERE key = ?", (key,)).fetchone()
        return json.loads(row["response"]) if row else None

    def put(self, key: str, provider: str, model: str, sample: int, request: dict, response: dict) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO responses VALUES (?, ?, ?, ?, ?, ?, ?)",
            (key, _now().isoformat(), provider, model, sample,
             json.dumps(request, ensure_ascii=False), json.dumps(response, ensure_ascii=False)),
        )

    def save_turn(self, blocks: list[dict]) -> None:
        """Keep a Claude reply that calls tools, thinking included, to send back later."""
        text = json.dumps(blocks, ensure_ascii=False)
        self.db.executemany("INSERT OR REPLACE INTO turns VALUES (?, ?)",
                            [(b["id"], text) for b in blocks if b["type"] == "tool_use"])

    def recall_turn(self, tool_call_id: str) -> list[dict] | None:
        row = self.db.execute("SELECT blocks FROM turns WHERE tool_call_id = ?", (tool_call_id,)).fetchone()
        return json.loads(row["blocks"]) if row else None

    def log_call(self, *, run, sample, provider, model, source, status, seconds, response=None, error=None) -> None:
        usage = (response or {}).get("usage") or {}
        self.db.execute(
            "INSERT INTO calls (at, run, sample, provider, model, source, status, prompt_tokens,"
            " completion_tokens, seconds, served_model, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (_now().isoformat(), run, sample, provider, model, source, status, usage.get("prompt_tokens"),
             usage.get("completion_tokens"), seconds, (response or {}).get("model"), error),
        )

    def start_attempt(self, run: str, provider: str, model: str, usd: float | None = None) -> int:
        """Record a try before it is sent, so the daily count is never too low. `usd` is a
        guess that counts as spent until the real cost is known."""
        now = _now()
        return self.db.execute(
            "INSERT INTO attempts (at, day, run, provider, model, usd) VALUES (?, ?, ?, ?, ?, ?)",
            (now.isoformat(), now.date().isoformat(), run, provider, model, usd),
        ).lastrowid

    def finish_attempt(self, attempt_id: int, status: int, seconds: float, usd: float) -> None:
        self.db.execute("UPDATE attempts SET status = ?, seconds = ?, usd = ? WHERE id = ?",
                        (status, seconds, usd, attempt_id))

    def save_batch(self, batch_id: str, provider: str, items: list[dict]) -> None:
        self.db.execute("BEGIN")
        self.db.execute("INSERT INTO batches (id, at, provider) VALUES (?, ?, ?)",
                        (batch_id, _now().isoformat(), provider))
        self.db.executemany("INSERT INTO batch_items VALUES (?, ?, ?)",
                            [(batch_id, i["key"], json.dumps(i, ensure_ascii=False)) for i in items])
        self.db.execute("COMMIT")

    def batch_items(self, batch_id: str) -> list[dict]:
        rows = self.db.execute("SELECT item FROM batch_items WHERE batch_id = ?", (batch_id,)).fetchall()
        return [json.loads(r["item"]) for r in rows]

    def open_batches(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("""
            SELECT b.id, b.at, b.provider, COUNT(*) AS calls FROM batches b JOIN batch_items i ON i.batch_id = b.id
            WHERE NOT b.done GROUP BY b.id ORDER BY b.at""")]

    def open_batch_of(self, key: str) -> dict | None:
        row = self.db.execute("""SELECT b.id, b.provider FROM batches b JOIN batch_items i ON i.batch_id = b.id
                                 WHERE i.key = ? AND NOT b.done""", (key,)).fetchone()
        return dict(row) if row else None

    def close_batch(self, batch_id: str) -> None:
        self.db.execute("UPDATE batches SET done = 1 WHERE id = ?", (batch_id,))

    def spent(self, provider: str) -> float:
        """US dollars spent with a provider so far, by our own price list."""
        return self.db.execute(
            "SELECT COALESCE(SUM(usd), 0) FROM attempts WHERE provider = ?", (provider,)).fetchone()[0]

    def attempts_today(self, provider: str) -> int:
        """Tries sent to a provider since midnight UTC."""
        return self.db.execute(
            "SELECT COUNT(*) FROM attempts WHERE provider = ? AND day = ?", (provider, _now().date().isoformat())
        ).fetchone()[0]

    def last_error(self, run: str, model: str) -> str | None:
        """Why this model's latest call failed, or None if it worked."""
        row = self.db.execute("SELECT error FROM calls WHERE run = ? AND model = ? ORDER BY id DESC LIMIT 1",
                              (run, model)).fetchone()
        return row["error"] if row else None

    def summary(self) -> list[dict]:
        """Cost per run and model. Tokens count fresh replies only, not cache hits."""
        rows = self.db.execute("""
            SELECT c.run, c.model, COUNT(*) AS calls,
                   SUM(c.source != 'fresh' AND c.status = 200) AS from_cache,
                   SUM(c.status != 200) AS failed,
                   COALESCE(SUM(CASE WHEN c.source = 'fresh' THEN c.prompt_tokens END), 0) AS prompt_tokens,
                   COALESCE(SUM(CASE WHEN c.source = 'fresh' THEN c.completion_tokens END), 0) AS completion_tokens,
                   a.tries, a.limited, a.model_seconds, a.usd, MIN(c.at) AS first_at, MAX(c.at) AS last_at
            FROM calls c LEFT JOIN (
                SELECT run, model, COUNT(*) AS tries, SUM(status = 429) AS limited,
                       ROUND(SUM(seconds), 1) AS model_seconds, ROUND(SUM(usd), 4) AS usd
                FROM attempts GROUP BY run, model
            ) a ON a.run = c.run AND a.model = c.model
            GROUP BY c.run, c.model ORDER BY c.run, c.model
        """).fetchall()
        return [{k: (0 if r[k] is None else r[k]) for k in r.keys()} for r in rows]
