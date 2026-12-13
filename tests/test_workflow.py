import pytest

from invoice_agents.demo import demo_reader
from invoice_agents.samples import SAMPLES
from invoice_agents.workflow import Workflow

GOOD = SAMPLES / "invoices" / "inv-001.pdf"


@pytest.fixture
def open_flow(tmp_path):
    opened = []

    def make(reader=None):
        flow = Workflow(tmp_path, reader or demo_reader())
        opened.append(flow)
        return flow

    yield make
    for flow in opened:
        flow.__exit__()


def steps(flow, doc_id):
    return [(e["who"], e["step"]) for e in flow.store.audit(doc_id)]


def test_good_invoice_is_approved_without_a_person(open_flow):
    flow = open_flow()
    item = flow.submit(GOOD, "invoice")
    assert (item["status"], item["flags"], item["order_id"]) == ("approved", [], "PO-1001")
    assert steps(flow, item["id"])[-1] == ("rules", "approved")
