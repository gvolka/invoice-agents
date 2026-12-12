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
