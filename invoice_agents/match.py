"""Matches what a document says to the company's own records."""

import re

from rapidfuzz import fuzz

COMPANY_WORDS = {"ltd", "limited", "co", "company", "inc", "incorporated", "llc", "corp", "corporation", "the"}


def compact(text):
    """Letters and digits only, so 'PO 1012' and 'PO-1012' are the same."""
    return re.sub(r"[^a-z0-9]", "", (text or "").casefold())


def company_name(name):
    """A company name without punctuation or endings such as Ltd."""
    words = re.findall(r"\w+", (name or "").casefold())
    return " ".join(w for w in words if w not in COMPANY_WORDS)


def find_vendor(name, vendors):
    """Returns (vendor on file or None, a similar name or None).

    A near miss is not a match: a name one letter off is a common trick.
    """
    wanted = company_name(name)
    if not wanted:
        return None, None
    for vendor in vendors:
        if company_name(vendor) == wanted:
            return vendor, None
    closest = max(vendors, key=lambda v: fuzz.ratio(company_name(v), wanted), default=None)
    if closest and fuzz.ratio(company_name(closest), wanted) >= 80:
        return None, closest
    return None, None


def find_order(number, vendor, orders):
    """Returns (order number or None, why there is no match)."""
    if not compact(number):
        return None, "No order number on the invoice"
    for order in orders:
        if compact(order) == compact(number):
            if orders[order]["vendor"] != vendor:
                return None, f"{order} was placed with {orders[order]['vendor']}, not this vendor"
            return order, None
    return None, f"Order {number} does not exist"


def find_line(description, order_items):
    """Returns the position of the order line that fits best, or None."""
    scores = [fuzz.token_sort_ratio(description.casefold(), item["description"].casefold()) for item in order_items]
    best = max(range(len(scores)), key=scores.__getitem__, default=None)
    return best if best is not None and scores[best] >= 85 else None
