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
