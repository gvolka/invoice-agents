"""A stand-in for Claude that already knows what the fake documents say.

Used by the tests and the demo page. It says nothing about how well Claude
reads real documents.
"""

import json
from decimal import Decimal
from pathlib import Path

from .claude import ReadError
from .models import Document, Line
from .samples import EXPENSES, INVOICES, SAMPLES, expense_details, invoice_details

ALCOHOL = {"Glass of red wine", "Minibar: lager"}


def lines(items):
    return [Line(description=d, quantity=str(q), unit_price=p, amount=str(q * Decimal(p)), alcohol=d in ALCOHOL)
            for d, q, p in items]


def sample_document(name):
    """name is like invoices/inv-001.pdf"""
    kind, number = Path(name).stem.split("-")
    blank = dict.fromkeys(Document.model_fields)
    if kind == "inv":
        inv = invoice_details(INVOICES[int(number) - 1])
        return Document(**blank | {
            "vendor": inv["printed_vendor"], "number": inv["number"], "date": inv["date"],
            "order_number": inv["printed_po"], "bank_account": inv["bank"], "items": lines(inv["items"]),
            "subtotal": str(inv["subtotal"]), "tax": str(inv["tax"]), "total": str(inv["total"]),
        })
    exp = expense_details(EXPENSES[int(number) - 1])
    return Document(**blank | {
        "vendor": exp["merchant"], "date": exp["date"], "time": exp["time"], "items": lines(exp["items"]),
        "total": None if exp.get("torn") else str(exp["total"]),
    })


def demo_reader(samples=SAMPLES):
    """A reader for the fake documents. It recognises them by their contents."""
    known = {}
    for path in sorted(Path(samples).glob("*/*-*.*")):
        known.setdefault(path.read_bytes(), path.name)

    def read(path, kind):
        name = known.get(Path(path).read_bytes())
        if not name:
            raise ReadError("The demo can only read the fake documents.")
        return sample_document(name), {"model": None, "input_tokens": 0, "output_tokens": 0}

    return read


def load_samples(workflow, samples=SAMPLES):
    """Put every fake document through the workflow. Returns {name: result}."""
    claims = json.loads((Path(samples) / "claims.json").read_text(encoding="utf-8"))
    results = {}
    for path in sorted(Path(samples).glob("invoices/*")) + sorted(Path(samples).glob("expenses/*")):
        name = f"{path.parent.name}/{path.name}"
        claim = claims.get(name)
        who = claim["employee"] if claim else "mailbox"
        results[name] = workflow.submit(path, "expense" if claim else "invoice", claim, who, name)
    return results
