import json

import pytest

from invoice_agents.claude import ClaudeError, ReadError
from invoice_agents.demo import demo_reader, load_samples
from invoice_agents.samples import LABELS, SAMPLES
from invoice_agents.workflow import DecisionError, Workflow, open_with_claude, tokens_used

GOOD, ODD = SAMPLES / "invoices" / "inv-001.pdf", SAMPLES / "invoices" / "inv-004.pdf"
CLAIM = {"employee": "Marcus D.", "category": "meal", "amount": "118.00"}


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


def test_odd_invoice_waits_even_after_a_restart(open_flow):
    item = open_flow().submit(ODD, "invoice")
    assert (item["status"], item["investigation"]) == ("waiting", "Ask the vendor.")
    later = open_flow()
    done = later.decide(item["id"], False, "Ana", "Wrong price")
    assert done["status"] == "rejected"
    assert steps(later, item["id"]) == [
        ("unknown", "added"), ("reader", "read"), ("rules", "checked"), ("investigator", "investigated"),
        ("rules", "waiting"), ("Ana", "rejected")]
    with pytest.raises(DecisionError, match="rejected, not waiting"):
        later.decide(item["id"], True, "Ben", "ok")


def test_decisions_need_a_name_and_reason_and_not_your_own_claim(open_flow):
    flow = open_flow()
    item = flow.submit(SAMPLES / "expenses" / "exp-004.png", "expense", CLAIM)
    for who, why, words in [("", "ok", "name"), ("Ana", " ", "reason"), ("marcus d.", "ok", "own")]:
        with pytest.raises(DecisionError, match=words):
            flow.decide(item["id"], True, who, why)
    assert flow.decide(item["id"], True, "Ana", "Client dinner")["status"] == "approved"


def test_rejected_invoice_can_be_sent_again(open_flow):
    flow = open_flow()
    first = flow.submit(ODD, "invoice")
    assert "duplicate" in [f["code"] for f in flow.submit(ODD, "invoice")["flags"]]
    for item in flow.store.list("waiting"):
        flow.decide(item["id"], False, "Ana", "Wrong price")
    assert [f["code"] for f in flow.submit(ODD, "invoice")["flags"]] == ["price_mismatch"], first


def test_unreadable_goes_to_a_person(open_flow):
    def cant(path, kind):
        raise ReadError("Too blurry")

    item = open_flow(cant).submit(GOOD, "invoice")
    assert item["status"] == "waiting"
    assert item["flags"] == [{"code": "unreadable", "message": "Too blurry"}]


def test_failed_reading_can_be_tried_again(open_flow):
    item = open_flow(broken).submit(GOOD, "invoice")
    assert item["status"] == "failed"
    assert open_flow().retry(item["id"], "Ana")["status"] == "approved"


def test_broken_investigator_does_not_block_the_queue(open_flow):
    item = open_flow(investigate=broken).submit(ODD, "invoice")
    assert (item["status"], item["investigation"]) == ("waiting", None)


def test_all_samples_end_up_where_the_answer_key_says(open_flow):
    key = json.loads(LABELS.read_text(encoding="utf-8"))
    flow = open_flow()
    for name, item in load_samples(flow).items():
        assert item["status"] == {"approve": "approved", "review": "waiting"}[key[name]["action"]], name
        assert sorted({f["code"] for f in item["flags"]}) == key[name]["flags"], name
    assert tokens_used(flow.store) == {"claude-opus-5-6": {"input_tokens": 85, "output_tokens": 34}}


def test_real_workflow_needs_a_key(tmp_path):
    with pytest.raises(ClaudeError, match="No API key"):
        open_with_claude(tmp_path)
