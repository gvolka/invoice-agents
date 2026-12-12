import json

import pytest
from conftest import reply

from invoice_agents import investigator
from invoice_agents.claude import ClaudeError
from invoice_agents.demo import sample_document
from invoice_agents.records import load_records

R = load_records()
ITEM = {
    "kind": "invoice", "claim": None, "document": sample_document("invoices/inv-004.pdf"),
    "flags": [{"code": "price_mismatch", "message": "Printer toner billed at 68.00, ordered at 62.00"}],
}
ASK = reply([{"type": "tool_use", "id": "toolu_1", "name": "look_up_order", "input": {"order_number": "PO 1004"}}], "tool_use")


def test_looks_things_up_then_answers(fake_claude):
    client = fake_claude((200, ASK), (200, reply("Toner costs 6.00 more than agreed.")))
    note, usage = investigator.investigate(client, ITEM, R, [])
    assert note == "Toner costs 6.00 more than agreed."
    assert usage["input_tokens"] == 200
    result = client.sent[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result" and "62.00" in json.dumps(result)
    assert client.sent[0]["fallbacks"] == "default"


def test_tools_can_only_look():
    names = {t.name for t in investigator.make_tools(R, [])}
    assert names == {"look_up_order", "find_orders_by_vendor", "look_up_vendor", "find_earlier_documents"}


def test_earlier_documents():
    past = {"name": "inv-001.pdf", "document": sample_document("invoices/inv-001.pdf"), "order_id": "PO-1001",
            "status": "approved", "claim": None}
    find = investigator.make_tools(R, [past])[3]
    assert "AP-7001" in find.call({"vendor": "Alder Paper"})
    assert "Nothing earlier" in find.call({"vendor": "Dunmore Catering"})


def test_never_ending_or_refused_investigation(fake_claude):
    with pytest.raises(ClaudeError, match="without an answer"):
        investigator.investigate(fake_claude(*[(200, ASK)] * investigator.MAX_STEPS), ITEM, R, [])
    with pytest.raises(ClaudeError, match="refusal"):
        investigator.investigate(fake_claude((200, reply([], "refusal"))), ITEM, R, [])
