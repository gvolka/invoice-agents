import sqlite3

import pytest

from invoice_agents.demo import sample_document
from invoice_agents.store import Store


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path / "app.db")
    yield store
    store.close()


def add(store, doc_id):
    store.add(doc_id, f"{doc_id}.pdf", "x", "invoice", None, "Ana")
    store.save_reading(doc_id, sample_document("invoices/inv-001.pdf"), {})


def test_document_survives_a_round_trip(store):
    add(store, "a")
    assert store.get("a")["document"] == sample_document("invoices/inv-001.pdf")


def test_history_is_earlier_and_not_rejected(store):
    for doc_id in "abc":
        add(store, doc_id)
    store.move("a", "reading", "rejected", "Ana")
    assert [d["id"] for d in store.history("invoice", "c")] == ["b"]
    assert store.history("expense", "c") == []


def test_only_one_decision_wins(store):
    add(store, "a")
    assert store.move("a", "reading", "approved", "Ana")
    assert not store.move("a", "reading", "rejected", "Ben")
    assert store.get("a")["status"] == "approved"
    assert [e["who"] for e in store.audit("a")] == ["Ana", "reader", "Ana"]


@pytest.mark.parametrize("sql", ["DELETE FROM audit", "UPDATE audit SET who = 'nobody'"])
def test_audit_log_cannot_be_changed(store, sql):
    add(store, "a")
    with pytest.raises(sqlite3.IntegrityError, match="cannot be changed"):
        store.db.execute(sql)
