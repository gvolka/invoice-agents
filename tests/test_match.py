from invoice_agents.match import find_line, find_order, find_vendor
from invoice_agents.records import load_records

R = load_records()


def test_vendor_endings_dont_matter():
    assert find_vendor("Brightline IT Services Limited", R.vendors) == ("Brightline IT Services Ltd", None)
    assert find_vendor("ALDER PAPER CO.", R.vendors) == ("Alder Paper Co", None)


def test_lookalike_vendor_is_not_a_match():
    assert find_vendor("A1der Paper Co", R.vendors) == (None, "Alder Paper Co")
    assert find_vendor("Harrow Consulting Group", R.vendors) == (None, None)
    assert find_vendor(None, R.vendors) == (None, None)


def test_order_number_formats():
    for number in ("PO-1012", "PO 1012", "po1012"):
        assert find_order(number, "Foxglove Print Studio", R.orders) == ("PO-1012", None)


def test_order_problems():
    assert "does not exist" in find_order("PO-1099", "Evergreen Cleaning Ltd", R.orders)[1]
    assert "No order number" in find_order(None, "Evergreen Cleaning Ltd", R.orders)[1]
    assert "placed with Alder" in find_order("PO-1001", "Dunmore Catering", R.orders)[1]


def test_order_lines():
    items = R.orders["PO-1001"]["items"]
    assert find_line("a4 paper box", items) == 0
    assert find_line("Office chairs", items) is None
