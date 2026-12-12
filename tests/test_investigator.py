from invoice_agents import investigator
from invoice_agents.demo import sample_document
from invoice_agents.records import load_records

R = load_records()


def test_tools_can_only_look():
    names = {t.name for t in investigator.make_tools(R, [])}
    assert names == {"look_up_order", "find_orders_by_vendor", "look_up_vendor", "find_earlier_documents"}


def test_earlier_documents():
    past = {"name": "inv-001.pdf", "document": sample_document("invoices/inv-001.pdf"), "order_id": "PO-1001",
            "status": "approved", "claim": None}
    find = investigator.make_tools(R, [past])[3]
    assert "AP-7001" in find.call({"vendor": "Alder Paper"})
    assert "Nothing earlier" in find.call({"vendor": "Dunmore Catering"})
