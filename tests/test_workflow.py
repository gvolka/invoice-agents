import pytest

from invoice_agents.claude import ClaudeError, ReadError
from invoice_agents.demo import demo_reader
from invoice_agents.samples import SAMPLES
from invoice_agents.workflow import Workflow

GOOD, ODD = SAMPLES / "invoices" / "inv-001.pdf", SAMPLES / "invoices" / "inv-004.pdf"


def note(item, records, history):
    return "Ask the vendor.", {"model": "claude-opus-5-6", "input_tokens": 5, "output_tokens": 2}


def broken(*_):
    raise ClaudeError("Could not reach Claude.")


@pytest.fixture
def open_flow(tmp_path):
    opened = []

    def make(reader=None, investigate=note):
        flow = Workflow(tmp_path, reader or demo_reader(), investigate)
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


def test_unreadable_goes_to_a_person(open_flow):
    def cant(path, kind):
        raise ReadError("Too blurry")

    item = open_flow(cant).submit(GOOD, "invoice")
    assert item["status"] == "waiting"
    assert item["flags"] == [{"code": "unreadable", "message": "Too blurry"}]


def test_broken_investigator_does_not_block_the_queue(open_flow):
    item = open_flow(investigate=broken).submit(ODD, "invoice")
    assert (item["status"], item["investigation"]) == ("waiting", None)
