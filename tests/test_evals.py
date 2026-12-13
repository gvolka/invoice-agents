import json
from decimal import Decimal

import pytest

from invoice_agents.__main__ import main
from invoice_agents.demo import demo_reader
from invoice_agents.evals import CHECKERS, Result, agents, cost_line, run_eval, same, score
from invoice_agents.samples import LABELS, SAMPLES
from invoice_agents.workflow import Workflow

KEY = json.loads(LABELS.read_text(encoding="utf-8"))


def perfect():
    return {n: Result(l["action"], list(l["flags"]), dict(l["fields"])) for n, l in KEY.items()}


def test_perfect_answers_get_full_marks():
    r = score(KEY, perfect())
    assert (r["caught"], r["false_alarms"], r["money_missed"]) == (r["odd"], [], 0)
    assert r["exact_flags"] == len(KEY)
    assert all(row["found"] == row["expected"] and not row["wrong"] for row in r["flags"].values())
    assert all(row["right"] == row["of"] for row in r["fields"].values())


def test_approving_everything_catches_nothing():
    r = score(KEY, CHECKERS["approve-all"](SAMPLES, list(KEY)))
    assert r["caught"] == 0 and r["false_alarms"] == []
    assert r["money_missed"] == sum(Decimal(l["amount"]) for l in KEY.values() if l["flags"])
    assert all(row["right"] == 0 for row in r["fields"].values())


def test_reviewing_everything_is_all_false_alarms():
    r = score(KEY, CHECKERS["review-all"](SAMPLES, list(KEY)))
    assert r["caught"] == r["odd"]
    assert len(r["false_alarms"]) == r["fine"]


def test_wrong_flag_is_counted():
    results = perfect()
    results["invoices/inv-004.pdf"].flags = ["duplicate"]
    r = score(KEY, results)
    assert r["exact_flags"] == len(KEY) - 1
    assert r["flags"]["duplicate"]["wrong"] == 1
    assert r["flags"]["price_mismatch"]["found"] == r["flags"]["price_mismatch"]["expected"] - 1


def test_missing_result_is_not_a_pass():
    results = perfect()
    del results["invoices/inv-001.pdf"], results["invoices/inv-004.pdf"]
    r = score(KEY, results)
    assert len(r["no_result"]) == 2
    assert r["missed"] == ["invoices/inv-004.pdf"]
    assert r["exact_flags"] == len(KEY) - 2


def test_bad_results_are_rejected():
    with pytest.raises(ValueError):
        score(KEY, {"invoices/nope.pdf": Result("approve")})
    with pytest.raises(ValueError):
        score(KEY, {"invoices/inv-001.pdf": Result("maybe")})


def test_field_comparison():
    assert same("total", "768.00", "768")
    assert not same("total", "768.00", "about 768")
    assert same("vendor", "Alder Paper Co", " alder  paper co")
    assert same("order", None, None)
    assert not same("order", None, "PO-1099")


def test_eval_command_runs():
    assert "Odd documents caught   0 of 17" in run_eval("approve-all")


def test_agents_can_be_scored():
    """Plumbing only: the fake reader is always right, so this says nothing about Claude."""
    results = agents(SAMPLES, list(KEY), lambda folder, investigate: Workflow(folder, demo_reader()))
    r = score(KEY, results)
    assert r["exact_flags"] == len(KEY) and not r["no_result"]
    assert all(row["right"] == row["of"] for row in r["fields"].values())


def test_agents_need_a_yes_and_a_key(capsys):
    assert main(["eval", "agents"]) == 1
    assert "costs money" in capsys.readouterr().out
    assert main(["eval", "agents", "--yes"]) == 1
    assert "No API key" in capsys.readouterr().out


def test_cost():
    row = {"input_tokens": 1_000_000, "output_tokens": 100_000}
    assert "$6.00, $0.6000 per" in cost_line({"claude-opus-5-6": row}, 10)
    assert "unknown" in cost_line({"other": row}, 10)
