import json

import pytest

from invoice_agents.demo import sample_document
from invoice_agents.records import load_records
from invoice_agents.rules import check_expense, check_invoice
from invoice_agents.samples import LABELS, SAMPLES

R = load_records()
KEY = json.loads(LABELS.read_text(encoding="utf-8"))
CLAIMS = json.loads((SAMPLES / "claims.json").read_text(encoding="utf-8"))


def codes(flags):
    return sorted({f["code"] for f in flags})


def past(doc, order_id=None, name="earlier"):
    return {"name": name, "document": doc, "order_id": order_id}


def test_rules_agree_with_the_answer_key():
    """With perfect reading, the rules should get every fake document right."""
    invoices, expenses = [], []
    for name, label in KEY.items():
        doc = sample_document(name)
        if label["kind"] == "invoice":
            order, flags = check_invoice(doc, R, invoices)
            assert order == label["fields"]["order"], name
            invoices.append(past(doc, order, name))
        else:
            flags = check_expense(doc, CLAIMS[name], R, expenses)
            expenses.append(past(doc, None, name))
        assert codes(flags) == label["flags"], name


def invoice(**changes):
    return sample_document("invoices/inv-001.pdf").model_copy(update=changes)


def part(quantity, number):
    """An invoice for some of the 5 toners on PO-1004."""
    doc = sample_document("invoices/inv-004.pdf")
    amount = quantity * 62
    line = doc.items[0].model_copy(update={"quantity": str(quantity), "unit_price": "62.00", "amount": str(amount)})
    return doc.model_copy(update={"items": [line], "number": number, "subtotal": str(amount), "tax": "0", "total": str(amount)})


def test_part_deliveries_are_fine_until_the_order_is_used_up():
    first, second, third = part(2, "A"), part(2, "B"), part(3, "C")
    assert check_invoice(first, R, []) == ("PO-1004", [])
    assert check_invoice(second, R, [past(first, "PO-1004")]) == ("PO-1004", [])
    _, flags = check_invoice(third, R, [past(first, "PO-1004"), past(second, "PO-1004")])
    assert codes(flags) == ["quantity_mismatch"] and "4 billed before" in flags[0]["message"]


def test_same_item_split_over_two_lines_is_added_up():
    doc = part(3, "A")
    doc = doc.model_copy(update={"items": doc.items * 2, "subtotal": "372", "total": "372"})
    assert codes(check_invoice(doc, R, [])[1]) == ["quantity_mismatch"]


def test_extra_item_is_flagged():
    doc = invoice()
    extra = doc.items[0].model_copy(update={"description": "Gift card", "quantity": "1", "unit_price": "0", "amount": "0"})
    assert codes(check_invoice(doc.model_copy(update={"items": doc.items + [extra]}), R, [])[1]) == ["quantity_mismatch"]


def test_lookalike_vendor_is_called_out():
    _, flags = check_invoice(invoice(vendor="A1der Paper Co"), R, [])
    assert codes(flags) == ["missing_order", "unknown_vendor"]
    assert "close to Alder Paper Co" in flags[0]["message"]


@pytest.mark.parametrize("field", ["vendor", "number", "date", "total"])
def test_missing_details_go_to_a_person(field):
    assert codes(check_invoice(invoice(**{field: None}), R, [])[1]) == ["unreadable"]


def test_no_lines_is_not_a_pass():
    assert "bad_total" in codes(check_invoice(invoice(items=[]), R, [])[1])


def test_expense_without_a_claim_or_known_category():
    doc = sample_document("expenses/exp-001.png")
    assert codes(check_expense(doc, None, R, [])) == ["amount_mismatch"]
    claim = {"employee": "A", "category": "yacht", "amount": "28.70"}
    assert codes(check_expense(doc, claim, R, [])) == ["over_limit"]
