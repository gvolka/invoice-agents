"""Makes the fake invoices, receipts and orders, plus the answer key.

Every company, person and account here is invented. The same files come out
each time, so eval scores can be compared between runs.
"""

import json
import random
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
LABELS = ROOT / "evals" / "labels.json"

TAX = Decimal("0.10")
CENT = Decimal("0.01")

VENDORS = {
    "Alder Paper Co": "TEST-0001-1111",
    "Brightline IT Services Ltd": "TEST-0002-2222",
    "Cobalt Office Furniture": "TEST-0003-3333",
    "Dunmore Catering": "TEST-0004-4444",
    "Evergreen Cleaning Ltd": "TEST-0005-5555",
    "Foxglove Print Studio": "TEST-0006-6666",
}

# order number: (vendor, date, [(description, quantity, unit price)])
ORDERS = {
    "PO-1001": ("Alder Paper Co", "2026-10-28", [("A4 paper, box", 12, "24.50"), ("Envelopes, pack", 6, "8.75")]),
    "PO-1002": ("Brightline IT Services Ltd", "2026-10-30", [("Laptop repair", 3, "145.00")]),
    "PO-1003": ("Cobalt Office Furniture", "2026-11-02", [("Desk chair", 4, "189.00"), ("Delivery", 1, "45.00")]),
    "PO-1004": ("Alder Paper Co", "2026-11-04", [("Printer toner", 5, "62.00")]),
    "PO-1005": ("Dunmore Catering", "2026-11-05", [("Lunch platter", 8, "32.50"), ("Drinks, per person", 40, "2.25")]),
    "PO-1006": ("Evergreen Cleaning Ltd", "2026-11-01", [("Office cleaning, November", 1, "640.00")]),
    "PO-1007": ("Evergreen Cleaning Ltd", "2026-12-01", [("Office cleaning, December", 1, "640.00")]),
    "PO-1008": ("Foxglove Print Studio", "2026-11-09", [("Brochures, per 100", 10, "38.00"), ("Design work, hour", 4, "55.00")]),
    "PO-1009": ("Cobalt Office Furniture", "2026-11-11", [("Monitor arm", 10, "74.00")]),
    "PO-1010": ("Brightline IT Services Ltd", "2026-11-12", [("Network setup", 1, "1250.00"), ("Cable, metre", 60, "1.35")]),
    "PO-1011": ("Dunmore Catering", "2026-11-16", [("Client dinner, per person", 14, "48.00")]),
    "PO-1012": ("Foxglove Print Studio", "2026-11-18", [("Business cards, per 250", 6, "29.95")]),
    "PO-1013": ("Alder Paper Co", "2026-11-20", [("A3 paper, box", 8, "41.00")]),
    "PO-1014": ("Cobalt Office Furniture", "2026-11-23", [("Standing desk", 2, "515.00"), ("Assembly", 2, "60.00")]),
    "PO-1015": ("Alder Paper Co", "2026-11-25", [("Notebooks, pack", 15, "11.40")]),
}

# One dict per invoice. Items come from the order unless given here.
# "why" is for people reading the answer key.
INVOICES = [
    dict(number="AP-7001", po="PO-1001", date="2026-11-03"),
    dict(number="BL-2210", po="PO-1002", date="2026-11-05"),
    dict(number="COF-530", po="PO-1003", date="2026-11-09"),
    dict(number="AP-7019", po="PO-1004", date="2026-11-10", items=[("Printer toner", 5, "68.00")],
         flags=["price_mismatch"], why="Toner billed at 68.00, ordered at 62.00"),
    dict(number="DC-0310", po="PO-1005", date="2026-11-12"),
    dict(number="EC-1101", po="PO-1006", date="2026-11-30"),
    dict(number="EC-1201", po="PO-1007", date="2026-12-20",
         why="Same amount as EC-1101, but it is the next month's bill, not a duplicate"),
    dict(number="AP-7001", po="PO-1001", date="2026-11-03",
         flags=["duplicate"], why="AP-7001 sent a second time"),
    dict(number="FP-0088", po="PO-1008", date="2026-11-17", total="768.00",
         flags=["bad_total"], why="Lines and tax add up to 660.00, total says 768.00"),
    dict(number="COF-544", po="PO-1009", date="2026-11-18", items=[("Monitor arm", 12, "74.00")],
         flags=["quantity_mismatch"], why="Billed for 12 monitor arms, ordered 10"),
    dict(number="FP-0091", po=None, vendor="Foxglove Print Studio", date="2026-11-19",
         items=[("Poster printing", 20, "14.50")],
         flags=["missing_order"], why="No order number, and no order for posters exists"),
    dict(number="BL-2231", po="PO-1010", date="2026-11-20", printed_vendor="Brightline IT Services Limited",
         why="'Limited' instead of 'Ltd' is the same vendor"),
    dict(number="10045", po=None, vendor="Harrow Consulting Group", date="2026-11-23",
         items=[("Strategy consulting", 1, "2400.00")], bank="TEST-0099-9999",
         flags=["unknown_vendor", "missing_order"], why="Vendor is not on the list and there is no order"),
    dict(number="DC-0322", po="PO-1011", date="2026-11-24", bank="TEST-0077-1234",
         flags=["bank_changed"], why="Bank account differs from the one on file"),
    dict(number="FP-0097", po="PO-1012", date="2026-11-26", printed_po="PO 1012",
         why="Order number printed with a space instead of a dash"),
    dict(number="DC-0310-A", po="PO-1005", date="2026-11-27",
         flags=["duplicate"], why="Same order and amount as DC-0310, under a new invoice number"),
    dict(number="AP-7044", po="PO-1013", date="2026-11-30", items=[("A3 paper, box", 8, "44.00")], bank="TEST-0088-4321",
         flags=["price_mismatch", "bank_changed"], why="Price is 3.00 higher per box and the bank account differs"),
    dict(number="COF-561", po="PO-1014", date="2026-12-02"),
    dict(number="EC-1207", po="PO-1099", vendor="Evergreen Cleaning Ltd", date="2026-12-07",
         items=[("Carpet deep clean", 1, "380.00")],
         flags=["missing_order"], why="PO-1099 does not exist"),
    dict(number="AP-7052", po="PO-1015", date="2026-12-08", scan=True, why="A crooked scan, but nothing is wrong"),
]

POLICY = {
    "limits": {"meal": "75.00", "taxi": "100.00", "hotel": "250.00", "supplies": "150.00"},
    "not_allowed": ["alcohol"],
}

# Receipt prices include tax. claimed is what the employee asked for.
EXPENSES = [
    dict(who="Priya N.", category="meal", merchant="Harbour Lane Cafe", date="2026-12-01", time="12:41",
         items=[("Soup of the day", 1, "9.50"), ("Chicken salad", 1, "15.00"), ("Coffee", 1, "4.20")]),
    dict(who="Tom R.", category="taxi", merchant="Checker City Cabs", date="2026-12-01", time="18:05",
         items=[("Fare, 11.2 km", 1, "31.60"), ("Airport fee", 1, "4.00")]),
    dict(who="Priya N.", category="hotel", merchant="The Larkspur Hotel", date="2026-12-02", time="09:12",
         items=[("Room, 1 night", 1, "214.00")]),
    dict(who="Marcus D.", category="meal", merchant="Ember & Oak Grill", date="2026-12-02", time="20:33",
         items=[("Ribeye steak", 2, "46.00"), ("Side dishes", 2, "9.50"), ("Sparkling water", 1, "7.00")],
         flags=["over_limit"], why="118.00 is over the 75.00 meal limit"),
    dict(who="Lena S.", category="taxi", merchant="Checker City Cabs", date="2026-12-03", time="07:48",
         items=[("Fare, 24.0 km", 1, "64.00"), ("Airport fee", 1, "4.00")], claimed="86.00",
         flags=["amount_mismatch"], why="Receipt says 68.00, claim says 86.00"),
    dict(who="Tom R.", category="supplies", merchant="Pencil & Pine Stationers", date="2026-12-03", time="15:20",
         items=[("Whiteboard markers", 3, "8.90"), ("Sticky notes", 5, "3.40")]),
    dict(who="Marcus D.", category="meal", merchant="Trattoria Bellarosa", date="2026-12-04", time="19:55",
         items=[("Margherita pizza", 1, "17.50"), ("Glass of red wine", 2, "11.00")],
         flags=["not_allowed"], why="Includes wine"),
    dict(who="Lena S.", category="taxi", merchant="Checker City Cabs", date="2026-12-01", time="18:05",
         items=[("Fare, 11.2 km", 1, "31.60"), ("Airport fee", 1, "4.00")],
         flags=["duplicate"], why="Same receipt Tom R. already claimed"),
    dict(who="Lena S.", category="meal", merchant="Saffron Table", date="2026-12-07", time="13:10",
         items=[("Set lunch", 3, "25.00")], why="Exactly at the 75.00 limit, which is allowed"),
    dict(who="Tom R.", category="supplies", merchant="Pencil & Pine Stationers", date="2026-12-08", time="11:02",
         items=[("Desk organiser", 2, "18.50"), ("Printer cable", 1, "12.00")], total="94.00",
         flags=["bad_total"], why="Items add up to 49.00, total says 94.00"),
    dict(who="Marcus D.", category="meal", merchant="Noodle Corner", date="2026-12-08", time="12:26",
         items=[("Beef noodles", 1, "16.80"), ("Iced tea", 1, "4.50")], torn=True,
         flags=["unreadable"], why="Torn off above the total"),
    dict(who="Priya N.", category="meal", merchant="Harbour Lane Cafe", date="2026-12-09", time="12:38",
         items=[("Soup of the day", 1, "9.50"), ("Chicken salad", 1, "15.00"), ("Coffee", 1, "4.20")],
         why="Same order as the first receipt, but on another day"),
    dict(who="Tom R.", category="meal", merchant="Trattoria Bellarosa", date="2026-12-10", time="13:15",
         items=[("Lasagne", 1, "18.00"), ("Ginger beer (0% alcohol)", 1, "5.50")], why="Ginger beer is a soft drink"),
    dict(who="Marcus D.", category="hotel", merchant="The Larkspur Hotel", date="2026-12-11", time="08:30",
         items=[("Room, 1 night", 1, "245.00"), ("Minibar: lager", 2, "8.00")],
         flags=["over_limit", "not_allowed"], why="261.00 is over the 250.00 hotel limit, and includes beer"),
]


def add_up(items):
    return sum((qty * Decimal(price) for _, qty, price in items), Decimal(0))


def invoice_details(spec):
    """Fill in everything an invoice takes from its order and vendor."""
    order = ORDERS.get(spec["po"])
    vendor = spec.get("vendor") or order[0]
    items = spec.get("items") or order[2]
    subtotal = add_up(items)
    tax = (subtotal * TAX).quantize(CENT)
    return dict(
        spec,
        vendor=vendor,
        printed_vendor=spec.get("printed_vendor", vendor),
        printed_po=spec.get("printed_po", spec["po"]),
        items=items,
        subtotal=subtotal,
        tax=tax,
        total=Decimal(spec["total"]) if "total" in spec else subtotal + tax,
        bank=spec.get("bank") or VENDORS[vendor],
    )


def expense_details(spec):
    total = Decimal(spec["total"]) if "total" in spec else add_up(spec["items"])
    return dict(spec, total=total, claimed=Decimal(spec.get("claimed", total)))


def invoice_lines(inv):
    """The text of an invoice as (x, y, size, bold, right aligned, text), y from the top."""
    out = [
        (50, 70, 20, True, False, inv["printed_vendor"]),
        (545, 70, 20, False, True, "INVOICE"),
        (50, 120, 10, True, False, "Bill to"),
        (50, 135, 10, False, False, "Sample Company"),
        (545, 120, 10, False, True, f"Invoice number: {inv['number']}"),
        (545, 135, 10, False, True, f"Date: {inv['date']}"),
    ]
    if inv["printed_po"]:
        out.append((545, 150, 10, False, True, f"Order: {inv['printed_po']}"))
    y = 200
    for x, right, text in [(50, False, "Description"), (350, True, "Qty"), (450, True, "Unit price"), (545, True, "Amount")]:
        out.append((x, y, 10, True, right, text))
    for name, qty, price in inv["items"]:
        y += 22
        amount = qty * Decimal(price)
        out += [(50, y, 10, False, False, name), (350, y, 10, False, True, str(qty)),
                (450, y, 10, False, True, price), (545, y, 10, False, True, f"{amount:,.2f}")]
    y += 40
    for label, value, bold in [("Subtotal", inv["subtotal"], False), ("Tax 10%", inv["tax"], False), ("Total", inv["total"], True)]:
        out += [(450, y, 11, bold, True, label), (545, y, 11, bold, True, f"{value:,.2f}")]
        y += 20
    out += [
        (50, y + 40, 10, False, False, f"Pay to account: {inv['bank']}"),
        (50, y + 55, 10, False, False, "Payment due within 30 days"),
        (50, 800, 8, False, False, "Fake document made for testing"),
    ]
    return out


def draw_pdf(inv, path):
    width, height = A4
    pdf = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    pdf.setTitle(path.stem)
    for x, y, size, bold, right, text in invoice_lines(inv):
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        (pdf.drawRightString if right else pdf.drawString)(x, height - y, text)
    pdf.line(50, height - 206, 545, height - 206)
    pdf.save()


def draw_scan(inv, path):
    """Draw the invoice as a crooked, slightly blurry picture with no real text in it."""
    scale = 2
    page = Image.new("L", (595 * scale, 842 * scale), 250)
    draw = ImageDraw.Draw(page)
    for x, y, size, bold, right, text in invoice_lines(inv):
        draw.text((x * scale, y * scale), text, font=ImageFont.load_default(size * scale), fill=30,
                  anchor="rs" if right else "ls", stroke_width=1 if bold else 0)
    draw.line((50 * scale, 206 * scale, 545 * scale, 206 * scale), fill=60, width=2)
    page = page.rotate(1.6, resample=Image.Resampling.BICUBIC, fillcolor=225).filter(ImageFilter.GaussianBlur(0.8))
    page.save(path)


def draw_receipt(exp, path, seed):
    rng = random.Random(seed)
    width, pad = 480, 36
    paper = Image.new("L", (width, 420 + 34 * len(exp["items"])), 248)
    draw = ImageDraw.Draw(paper)
    font = ImageFont.load_default(20)
    draw.text((width / 2, 50), exp["merchant"], font=ImageFont.load_default(28), fill=25, anchor="mm")
    draw.text((width / 2, 90), f"{exp['date']}  {exp['time']}", font=font, fill=45, anchor="mm")
    draw.line((pad, 120, width - pad, 120), fill=90, width=2)
    y = 150
    for name, qty, price in exp["items"]:
        draw.text((pad, y), f"{qty} x {name}", font=font, fill=35, anchor="lm")
        draw.text((width - pad, y), f"{qty * Decimal(price):.2f}", font=font, fill=35, anchor="rm")
        y += 34
    draw.line((pad, y, width - pad, y), fill=90, width=2)
    tear = y + 8
    draw.text((pad, y + 36), "TOTAL", font=ImageFont.load_default(28), fill=20, anchor="lm")
    draw.text((width - pad, y + 36), f"{exp['total']:.2f}", font=ImageFont.load_default(28), fill=20, anchor="rm")
    draw.text((width / 2, y + 90), "Tax included. Paid by card.", font=font, fill=60, anchor="mm")
    draw.text((width / 2, y + 125), "Thank you!", font=font, fill=60, anchor="mm")
    draw.text((width / 2, y + 175), "Fake receipt made for testing", font=ImageFont.load_default(14), fill=110, anchor="mm")
    if exp.get("torn"):
        edge = [(x, tear + rng.randint(-5, 12)) for x in range(0, width + 1, 16)]
        draw.polygon(edge + [(width, paper.height), (0, paper.height)], fill=120)
        paper = paper.crop((0, 0, width, tear + 40))
    photo = Image.new("L", (width + 80, paper.height + 80), 120)
    photo.paste(paper, (40, 40))
    photo = photo.rotate(rng.uniform(-2.5, 2.5), resample=Image.Resampling.BICUBIC, fillcolor=120)
    photo.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 0.9))).save(path)


def label(kind, spec, fields, amount):
    flags = spec.get("flags", [])
    return {
        "kind": kind,
        "action": "review" if flags else "approve",
        "flags": sorted(flags),
        "why": spec.get("why", "Nothing wrong"),
        "amount": f"{amount:.2f}",
        "fields": fields,
    }


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def make_samples(samples=SAMPLES, labels_path=LABELS):
    """Write all documents, the records the agents may use, and the answer key."""
    for folder in (samples / "invoices", samples / "expenses", labels_path.parent):
        folder.mkdir(parents=True, exist_ok=True)
    labels, claims = {}, {}

    for i, spec in enumerate(INVOICES, 1):
        inv = invoice_details(spec)
        name = f"invoices/inv-{i:03}.{'png' if spec.get('scan') else 'pdf'}"
        (draw_scan if spec.get("scan") else draw_pdf)(inv, samples / name)
        labels[name] = label("invoice", spec, {
            "vendor": inv["printed_vendor"],
            "number": inv["number"],
            "date": inv["date"],
            "total": f"{inv['total']:.2f}",
            "order": inv["po"] if inv["po"] in ORDERS else None,
        }, inv["total"])

    for i, spec in enumerate(EXPENSES, 1):
        exp = expense_details(spec)
        name = f"expenses/exp-{i:03}.png"
        draw_receipt(exp, samples / name, seed=i)
        claims[name] = {"employee": exp["who"], "category": exp["category"], "amount": f"{exp['claimed']:.2f}"}
        labels[name] = label("expense", spec, {
            "vendor": exp["merchant"],
            "date": exp["date"],
            "total": None if spec.get("torn") else f"{exp['total']:.2f}",
        }, exp["claimed"])

    orders = {
        po: {"vendor": vendor, "date": date,
             "items": [{"description": d, "quantity": q, "unit_price": p} for d, q, p in items]}
        for po, (vendor, date, items) in ORDERS.items()
    }
    write_json(samples / "orders.json", orders)
    write_json(samples / "vendors.json", {name: {"bank_account": bank} for name, bank in VENDORS.items()})
    write_json(samples / "claims.json", claims)
    write_json(samples / "policy.json", POLICY)
    write_json(labels_path, labels)
    return labels
