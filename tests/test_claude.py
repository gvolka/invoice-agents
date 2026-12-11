import json

import pytest
from conftest import reply

from invoice_agents import claude
from invoice_agents.samples import SAMPLES

PDF = SAMPLES / "invoices" / "inv-001.pdf"
PNG = SAMPLES / "expenses" / "exp-001.png"
FORM = {
    "vendor": "Alder Paper Co", "number": "AP-7001", "date": "2026-11-03", "time": None,
    "order_number": "PO-1001", "bank_account": "TEST-0001-1111",
    "items": [{"description": "A4 paper, box", "quantity": "12", "unit_price": "24.50", "amount": "294.00", "alcohol": False}],
    "subtotal": "294.00", "tax": "29.40", "total": "323.40",
}


def test_reads_a_pdf(fake_claude):
    client = fake_claude((200, reply(json.dumps(FORM))))
    document, usage = claude.read_document(client, PDF, "invoice")
    assert document.total == "323.40" and document.items[0].quantity == "12"
    assert usage == {"model": "claude-opus-5-6", "input_tokens": 100, "output_tokens": 20}
    sent = client.sent[0]
    assert sent["messages"][0]["content"][0]["type"] == "document"
    assert sent["output_config"]["effort"] == "medium"
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert sent["fallbacks"] == "default"


def test_sends_a_photo_as_an_image(fake_claude):
    client = fake_claude((200, reply(json.dumps(FORM))))
    claude.read_document(client, PNG, "expense")
    block = client.sent[0]["messages"][0]["content"][0]
    assert (block["type"], block["source"]["media_type"]) == ("image", "image/png")


@pytest.mark.parametrize("change", [{"total": "1.234,50"}, {"total": "NaN"}, {"date": "3 Nov"}])
def test_odd_values_are_rejected(fake_claude, change):
    client = fake_claude((200, reply(json.dumps(FORM | change))))
    with pytest.raises(claude.ReadError):
        claude.read_document(client, PDF, "invoice")


@pytest.mark.parametrize("answer", [reply([], "refusal"), reply('{"vendor": "Al', "max_tokens"), reply([], "schema_enforcement_failed")])
def test_unusable_answers_go_to_a_person(fake_claude, answer):
    with pytest.raises(claude.ReadError):
        claude.read_document(fake_claude((200, answer)), PDF, "invoice")


@pytest.mark.parametrize("status, words", [(401, "API key"), (429, "Too many"), (500, "HTTP 500")])
def test_api_errors_are_explained(fake_claude, status, words):
    client = fake_claude((status, {"type": "error", "error": {"type": "x", "message": "no"}}))
    with pytest.raises(claude.ClaudeError, match=words):
        claude.read_document(client, PDF, "invoice")


def test_placeholder_key_is_no_key():
    with pytest.raises(claude.ClaudeError, match="No API key"):
        claude.make_client()


def test_unsupported_file(tmp_path):
    (tmp_path / "a.docx").write_bytes(b"x")
    with pytest.raises(claude.ReadError, match="not supported"):
        claude.file_block(tmp_path / "a.docx")
