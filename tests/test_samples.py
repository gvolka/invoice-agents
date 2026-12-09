"""Checks the answer key against the documents' own numbers, so a wrong label can't slip in."""

from decimal import Decimal

from invoice_agents import samples as s


def expected_invoice_flags(inv, earlier):
    flags = set()
    if inv["vendor"] not in s.VENDORS:
        flags.add("unknown_vendor")
    elif inv["bank"] != s.VENDORS[inv["vendor"]]:
        flags.add("bank_changed")
    if inv["subtotal"] + inv["tax"] != inv["total"]:
        flags.add("bad_total")
    if inv["po"] not in s.ORDERS:
        flags.add("missing_order")
    else:
        if inv["po"] in earlier:
            flags.add("duplicate")
        ordered = {d: (q, p) for d, q, p in s.ORDERS[inv["po"]][2]}
        for name, qty, price in inv["items"]:
            if qty != ordered[name][0]:
                flags.add("quantity_mismatch")
            if price != ordered[name][1]:
                flags.add("price_mismatch")
    return flags


def test_invoice_labels_are_right():
    earlier = set()
    for spec in s.INVOICES:
        inv = s.invoice_details(spec)
        assert set(spec.get("flags", [])) == expected_invoice_flags(inv, earlier), spec["number"]
        earlier.add(inv["po"])


def test_expense_labels_are_right():
    earlier = set()
    for spec in s.EXPENSES:
        exp = s.expense_details(spec)
        flags = set(spec.get("flags", []))
        key = (exp["merchant"], exp["date"], exp["time"])
        assert ("duplicate" in flags) == (key in earlier), key
        assert ("bad_total" in flags) == (s.add_up(exp["items"]) != exp["total"]), key
        assert ("over_limit" in flags) == (exp["total"] > Decimal(s.POLICY["limits"][exp["category"]])), key
        assert ("amount_mismatch" in flags) == (exp["claimed"] != exp["total"]), key
        assert ("unreadable" in flags) == bool(spec.get("torn")), key
        earlier.add(key)


def test_same_files_every_time(tmp_path):
    for run in ("a", "b"):
        s.make_samples(tmp_path / run, tmp_path / run / "labels.json")
    files = [p.relative_to(tmp_path / "a") for p in (tmp_path / "a").rglob("*") if p.is_file()]
    assert len(files) == 34 + 5
    for name in files:
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes(), name


def test_answers_are_not_in_the_samples_folder(tmp_path):
    s.make_samples(tmp_path / "samples", tmp_path / "evals" / "labels.json")
    for path in (tmp_path / "samples").glob("*.json"):
        assert "flags" not in path.read_text(encoding="utf-8")
