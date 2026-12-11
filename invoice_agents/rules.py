"""Decides what is odd about a document. Plain code, no AI.

If any flag is raised, a person has to decide.
"""

from collections import defaultdict
from decimal import Decimal

from .match import company_name, compact, find_line, find_order, find_vendor

ROUNDING = Decimal("0.02")


def flag(code, message):
    return {"code": code, "message": message}


def close(a, b):
    return abs(a - b) <= ROUNDING


def line_amount(line):
    if line.amount is not None:
        return Decimal(line.amount)
    if line.unit_price is not None:
        return Decimal(line.quantity) * Decimal(line.unit_price)
    return None


def check_total(doc):
    """Returns what is wrong with the sums, or None."""
    total = Decimal(doc.total)
    if total <= 0:
        return f"Total is {doc.total}"
    if not doc.items:
        return "There are no lines to check the total against"
    amounts = [line_amount(line) for line in doc.items]
    if None in amounts:
        return "A line has no price"
    for line, amount in zip(doc.items, amounts):
        if line.unit_price is not None and not close(Decimal(line.quantity) * Decimal(line.unit_price), amount):
            return f"{line.description}: {line.quantity} x {line.unit_price} is not {amount}"
    added = sum(amounts)
    with_tax = added + Decimal(doc.tax or 0)
    # Receipts often show tax that is already in the prices
    if not close(with_tax, total) and not (doc.subtotal is None and close(added, total)):
        return f"Lines and tax add up to {with_tax:.2f}, total says {total:.2f}"
    if doc.subtotal is not None and not close(added, Decimal(doc.subtotal)):
        return f"Lines add up to {added:.2f}, subtotal says {doc.subtotal}"
    return None


def missing_details(doc, needed):
    return [name for name in needed if not getattr(doc, name)]


def per_order_line(doc, order_items):
    """Add up the quantity billed for each order line. Returns (totals, lines not on the order)."""
    billed, extra = defaultdict(Decimal), []
    for line in doc.items:
        position = find_line(line.description, order_items)
        if position is None:
            extra.append(line)
        else:
            billed[position] += Decimal(line.quantity)
    return billed, extra


def check_against_order(doc, order_id, order_items, history):
    """Compare prices and quantities, counting earlier invoices for the same order."""
    flags = []
    billed, extra = per_order_line(doc, order_items)
    for line in extra:
        flags.append(flag("quantity_mismatch", f"{line.description} is not on the order"))

    for line in doc.items:
        position = find_line(line.description, order_items)
        amount, quantity = line_amount(line), Decimal(line.quantity)
        if position is None or amount is None or quantity <= 0:
            continue
        price = Decimal(line.unit_price) if line.unit_price is not None else amount / quantity
        agreed = Decimal(order_items[position]["unit_price"])
        if price > agreed + Decimal("0.005"):
            flags.append(flag("price_mismatch", f"{line.description} billed at {price:.2f}, ordered at {agreed:.2f}"))

    before = defaultdict(Decimal)
    for past in history:
        if past["order_id"] == order_id:
            for position, quantity in per_order_line(past["document"], order_items)[0].items():
                before[position] += quantity
    too_many = []
    for position, quantity in billed.items():
        item = order_items[position]
        if quantity + before[position] > item["quantity"]:
            earlier = f", plus {before[position]} billed before" if before[position] else ""
            too_many.append(f"{item['description']}: billed for {quantity}{earlier}, ordered {item['quantity']}")
    return flags, too_many


def check_invoice(doc, records, history):
    """Returns (matched order or None, flags). history is earlier invoices that weren't rejected."""
    missing = missing_details(doc, ["vendor", "number", "date", "total"])
    if missing:
        return None, [flag("unreadable", f"Could not read: {', '.join(missing)}")]

    flags = []
    vendor, lookalike = find_vendor(doc.vendor, records.vendors)
    if not vendor:
        hint = f". Careful: the name is close to {lookalike}" if lookalike else ""
        flags.append(flag("unknown_vendor", f"{doc.vendor} is not on the vendor list{hint}"))
    elif doc.bank_account and compact(doc.bank_account) != compact(records.vendors[vendor]["bank_account"]):
        flags.append(flag("bank_changed", f"Asks to be paid into {doc.bank_account}, "
                                          f"but {records.vendors[vendor]['bank_account']} is on file"))

    problem = check_total(doc)
    if problem:
        flags.append(flag("bad_total", problem))

    order_id, reason = find_order(doc.order_number, vendor, records.orders)
    too_many = []
    if order_id:
        more, too_many = check_against_order(doc, order_id, records.orders[order_id]["items"], history)
        flags += more
    else:
        flags.append(flag("missing_order", reason))

    copy = None
    for past in history:
        other = past["document"]
        same_number = company_name(other.vendor) == company_name(doc.vendor) and compact(other.number) == compact(doc.number)
        # Two equal part deliveries are fine, as long as the order isn't billed twice
        same_bill = order_id and past["order_id"] == order_id and too_many and Decimal(other.total) == Decimal(doc.total)
        if same_number or same_bill:
            copy = past
            break
    if copy:
        flags.append(flag("duplicate", f"Looks the same as {copy['name']} (invoice {copy['document'].number})"))
    else:
        flags += [flag("quantity_mismatch", text) for text in too_many]
    return order_id, flags


def check_expense(doc, claim, records, history):
    """claim is {"employee", "category", "amount"}, or None if nobody claimed it."""
    missing = missing_details(doc, ["vendor", "date", "total"])
    if missing:
        return [flag("unreadable", f"Could not read: {', '.join(missing)}")]

    flags = []
    total = Decimal(doc.total)
    problem = check_total(doc)
    if problem:
        flags.append(flag("bad_total", problem))

    if not claim:
        flags.append(flag("amount_mismatch", "There is no expense claim for this receipt"))
    else:
        claimed = Decimal(claim["amount"])
        if claimed != total:
            flags.append(flag("amount_mismatch", f"Receipt says {total:.2f}, claim says {claimed:.2f}"))
        limit = records.policy["limits"].get(claim["category"])
        if limit is None:
            flags.append(flag("over_limit", f"The policy has no limit for {claim['category']}"))
        elif max(total, claimed) > Decimal(limit):
            flags.append(flag("over_limit", f"{max(total, claimed):.2f} is over the {limit} limit for {claim['category']}"))

    drinks = [line.description for line in doc.items if line.alcohol]
    if drinks and "alcohol" in records.policy["not_allowed"]:
        flags.append(flag("not_allowed", f"Alcohol: {', '.join(drinks)}"))

    for past in history:
        other = past["document"]
        same = (company_name(other.vendor), other.date, Decimal(other.total or 0)) == (company_name(doc.vendor), doc.date, total)
        times_differ = other.time and doc.time and other.time != doc.time
        if same and not times_differ:
            flags.append(flag("duplicate", f"Looks the same as {past['name']}"))
            break
    return flags
