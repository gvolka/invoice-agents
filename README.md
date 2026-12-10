# invoice-agents

Reads invoices and receipts, matches them to orders, and flags anything odd for a person to check.

Work in progress, built one stage per commit.

## Setup

Needs Python 3.11 or newer.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m invoice_agents --help
```

## Fake documents

`samples/` holds 20 invoices, 14 expense receipts, and the records to check them against: orders, vendors, expense claims and the expense policy. Everything in it is invented.

The right answers are in `evals/labels.json`, outside `samples/`, so the agents never see them.

To change the documents, edit `invoice_agents/samples.py` and run:

```powershell
.venv\Scripts\python -m invoice_agents samples
```

## Eval

Scores a checker against the answer key:

```powershell
.venv\Scripts\python -m invoice_agents eval approve-all
```

It reports odd documents caught, false alarms, money wrongly approved, each kind of flag, and how well the documents were read.

| Checker | Odd documents caught | False alarms | Wrongly approved |
|---|---|---|---|
| `approve-all` | 0 of 17 | 0 of 17 | 8,043.75 |
| `review-all` | 17 of 17 | 17 of 17 | 0.00 |

These two do no real checking. They are the scores a real checker has to beat.

## Tests

```powershell
.venv\Scripts\python -m pytest
```

No API key is needed for anything so far.
