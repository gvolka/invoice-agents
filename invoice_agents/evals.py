"""Scores a checker against the answer key.

A checker is a function that takes the samples folder and a list of document
names, and returns {name: Result}. It gets all documents at once, in order,
because spotting a duplicate means remembering the earlier ones.
"""

import json
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from .samples import LABELS, SAMPLES

# Dollars per million tokens (input, output). Check them against Anthropic's price list.
PRICES = {"claude-opus-5-6": ("4", "20"), "claude-sonnet-5-6": ("2", "10")}


@dataclass
class Result:
    action: str  # "approve" or "review"
    flags: list = field(default_factory=list)
    fields: dict = field(default_factory=dict)  # what was read from the document


def approve_all(samples, names):
    return {name: Result("approve") for name in names}


def review_all(samples, names):
    return {name: Result("review") for name in names}


def cost_line(usage, documents):
    if not usage:
        return "Cost                   no tokens used"
    cost = Decimal(0)
    for model, row in usage.items():
        if model not in PRICES:
            return f"Cost                   unknown, no price for {model}"
        price_in, price_out = map(Decimal, PRICES[model])
        cost += (row["input_tokens"] * price_in + row["output_tokens"] * price_out) / 1_000_000
    return f"Cost                   about ${cost:.2f}, ${cost / documents:.4f} per document"


# The first two are the scores to beat. Real checkers get added here.
CHECKERS = {"approve-all": approve_all, "review-all": review_all}


def same(key, expected, actual):
    """Compare one field, ignoring differences in formatting that don't matter."""
    if expected is None or actual is None:
        return expected is actual
    if key == "total":
        try:
            return Decimal(str(actual)) == Decimal(expected)
        except InvalidOperation:
            return False
    return " ".join(str(actual).split()).casefold() == expected.casefold()


def score(labels, results):
    """Compare results to the answer key. A document with no result counts as wrong everywhere."""
    unknown = set(results) - set(labels)
    if unknown:
        raise ValueError(f"Results for documents that are not in the answer key: {sorted(unknown)}")

    report = {
        "documents": len(labels), "no_result": [],
        "odd": 0, "caught": 0, "missed": [], "money_missed": Decimal(0),
        "fine": 0, "false_alarms": [],
        "exact_flags": 0, "flags": {}, "fields": {},
    }

    def flag_row(flag):
        return report["flags"].setdefault(flag, {"expected": 0, "found": 0, "wrong": 0})

    for name, label in labels.items():
        result = results.get(name)
        if result is None:
            report["no_result"].append(name)
        elif result.action not in ("approve", "review"):
            raise ValueError(f"{name}: action must be approve or review, not {result.action!r}")

        if label["action"] == "review":
            report["odd"] += 1
            if result and result.action == "review":
                report["caught"] += 1
            else:
                report["missed"].append(name)
                if result:  # only an approval pays money out
                    report["money_missed"] += Decimal(label["amount"])
        else:
            report["fine"] += 1
            if result and result.action == "review":
                report["false_alarms"].append(name)

        expected = set(label["flags"])
        found = set(result.flags) if result else set()
        report["exact_flags"] += result is not None and expected == found
        for flag in expected:
            flag_row(flag)["expected"] += 1
            flag_row(flag)["found"] += flag in found
        for flag in found - expected:
            flag_row(flag)["wrong"] += 1

        for key, value in label["fields"].items():
            row = report["fields"].setdefault(key, {"right": 0, "of": 0})
            row["of"] += 1
            # A field that was never reported is wrong, even if the answer is "none"
            row["right"] += bool(result) and key in result.fields and same(key, value, result.fields[key])
    return report


def show(report, labels):
    lines = [
        f"Odd documents caught   {report['caught']} of {report['odd']}",
        f"False alarms           {len(report['false_alarms'])} of {report['fine']} fine documents",
        f"Wrongly approved       {report['money_missed']:,.2f}",
        f"Exactly right flags    {report['exact_flags']} of {report['documents']}",
    ]
    if report["no_result"]:
        lines.append(f"No result              {len(report['no_result'])}: {', '.join(report['no_result'])}")
    lines += ["", f"{'Flag':<20}{'found':>8}{'of':>5}{'wrong':>8}"]
    for flag, row in sorted(report["flags"].items()):
        lines.append(f"{flag:<20}{row['found']:>8}{row['expected']:>5}{row['wrong']:>8}")
    lines += ["", f"{'Read correctly':<20}{'right':>8}{'of':>5}"]
    for key, row in report["fields"].items():
        lines.append(f"{key:<20}{row['right']:>8}{row['of']:>5}")
    for title, names in [("Missed", report["missed"]), ("False alarms", report["false_alarms"])]:
        if names:
            lines += ["", title]
            lines += [f"  {name}  {labels[name]['why']}" for name in names]
    return "\n".join(lines)


def run_eval(checker):
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    results = CHECKERS[checker](SAMPLES, list(labels))
    return show(score(labels, results), labels)
