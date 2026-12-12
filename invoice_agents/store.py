"""The database: documents, their status, and a log of everything that happened."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import Document

# reading -> approved, or reading -> waiting -> approved / rejected.
# failed means Claude couldn't be reached. It can be tried again.
SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, path TEXT NOT NULL, kind TEXT NOT NULL,
    claim TEXT, status TEXT NOT NULL, document TEXT, order_id TEXT,
    flags TEXT NOT NULL DEFAULT '[]', investigation TEXT, added TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id),
    time TEXT NOT NULL, who TEXT NOT NULL, step TEXT NOT NULL, detail TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
BEGIN SELECT RAISE(ABORT, 'the audit log cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
BEGIN SELECT RAISE(ABORT, 'the audit log cannot be changed'); END;
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=10, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def _log(self, doc_id, who, step, detail):
        self.db.execute("INSERT INTO audit (document_id, time, who, step, detail) VALUES (?, ?, ?, ?, ?)",
                        (doc_id, now(), who, step, json.dumps(detail)))

    def log(self, doc_id, who, step, detail):
        with self.db:
            self._log(doc_id, who, step, detail)

    def add(self, doc_id, name, path, kind, claim, who):
        with self.db:
            self.db.execute(
                "INSERT INTO documents (id, name, path, kind, claim, status, added) VALUES (?, ?, ?, ?, ?, 'reading', ?)",
                (doc_id, name, str(path), kind, json.dumps(claim) if claim else None, now()))
            self._log(doc_id, who, "added", {"name": name, "kind": kind, "claim": claim})

    def save_reading(self, doc_id, document, detail):
        with self.db:
            self.db.execute("UPDATE documents SET document = ? WHERE id = ?",
                            (document.model_dump_json() if document else None, doc_id))
            self._log(doc_id, "reader", "read", detail)

    def save_check(self, doc_id, order_id, flags):
        with self.db:
            self.db.execute("UPDATE documents SET order_id = ?, flags = ? WHERE id = ?",
                            (order_id, json.dumps(flags), doc_id))
            self._log(doc_id, "rules", "checked", {"order": order_id, "flags": flags})

    def save_investigation(self, doc_id, text, detail):
        with self.db:
            self.db.execute("UPDATE documents SET investigation = ? WHERE id = ?", (text, doc_id))
            self._log(doc_id, "investigator", "investigated", detail)

    def move(self, doc_id, old, new, who, note=""):
        """Change the status, but only from the one expected. Returns False if someone got there first."""
        with self.db:
            changed = self.db.execute("UPDATE documents SET status = ? WHERE id = ? AND status = ?",
                                      (new, doc_id, old)).rowcount
            if changed:
                self._log(doc_id, who, new, {"note": note} if note else {})
        return bool(changed)

    @staticmethod
    def _row(row):
        item = dict(row)
        item["claim"] = json.loads(item["claim"]) if item["claim"] else None
        item["flags"] = json.loads(item["flags"])
        item["document"] = Document.model_validate_json(item["document"]) if item["document"] else None
        return item

    def get(self, doc_id):
        row = self.db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            raise KeyError(doc_id)
        return self._row(row)

    def list(self, status=None):
        rows = self.db.execute("SELECT * FROM documents WHERE ? IS NULL OR status = ? ORDER BY rowid", (status, status))
        return [self._row(r) for r in rows]

    def history(self, kind, before):
        """Earlier documents of the same kind. Rejected ones don't count, so a corrected invoice can be sent again."""
        rows = self.db.execute(
            "SELECT * FROM documents WHERE kind = ? AND status != 'rejected' AND document IS NOT NULL"
            " AND rowid < (SELECT rowid FROM documents WHERE id = ?) ORDER BY rowid", (kind, before))
        return [self._row(r) for r in rows]

    def audit(self, doc_id):
        rows = self.db.execute("SELECT time, who, step, detail FROM audit WHERE document_id = ? ORDER BY id", (doc_id,))
        return [dict(r) | {"detail": json.loads(r["detail"])} for r in rows]
