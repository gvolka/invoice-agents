# invoice-agents

Reads invoices and expense receipts, matches them to orders, and flags anything odd for a person to decide.

```
document -> reader -> rules -> nothing odd -> approved
                            -> odd -> investigator -> a person approves or rejects
```

| Step | Done by | What it does |
|---|---|---|
| Reader | Claude | Copies the details from a PDF or photo into a form |
| Rules | Plain code | Matches the order and checks prices, sums, duplicates, bank account and expense limits |
| Investigator | Claude | Looks up related records and writes a note for the reviewer. It can't approve or change anything |
| Review | A person | Approves or rejects, with a reason |

Every step is saved in a log that the app can't edit or delete from.

**Status:** the Claude steps are written and tested against a fake network, but have not been run against the real API. How well Claude reads the documents has not been measured.

## Setup

Needs Python 3.11 or newer.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Try it without a key

```powershell
.venv\Scripts\python -m invoice_agents page --demo
```

This opens the review page with 34 fake documents. Reading is simulated and there are no investigator notes.

## Use it with Claude

Copy `.env.example` to `.env` and replace `your-key-here` with your key from https://platform.claude.com. `.env` is in `.gitignore`. Then:

```powershell
.venv\Scripts\python -m invoice_agents page
```

Documents you add are sent to Anthropic. The orders, vendors and expense policy come from the fake records in `samples/`. The database and uploads are kept in `data/`, unencrypted and out of git.

## What gets flagged

| Flag | Meaning |
|---|---|
| `amount_mismatch` | The claim and the receipt don't agree, or there is no claim |
| `bad_total` | The sums are wrong or can't be checked |
| `bank_changed` | The bank account isn't the one on file |
| `duplicate` | Seen before |
| `missing_order` | No order number, no such order, or it belongs to another vendor |
| `not_allowed` | Alcohol on an expense receipt |
| `over_limit` | Above the policy limit |
| `price_mismatch` | Costs more than ordered |
| `quantity_mismatch` | More than ordered, counting earlier invoices, or not on the order |
| `unknown_vendor` | Not on the vendor list. Lookalike names are pointed out |
| `unreadable` | Something important couldn't be read |

## Fake documents

`samples/` holds 20 invoices, 14 expense receipts, and the records to check them against: orders, vendors, expense claims and the expense policy. Everything in it is invented.

The right answers are in `evals/labels.json`, outside `samples/`, so the agents never see them.

To change the documents, edit `invoice_agents/samples.py` and run:

```powershell
.venv\Scripts\python -m invoice_agents samples
```

## Eval

Scores a checker against the answer key: odd documents caught, false alarms, money wrongly approved, each kind of flag, how well the documents were read, and cost.

```powershell
.venv\Scripts\python -m invoice_agents eval approve-all
```

| Checker | Odd documents caught | False alarms | Wrongly approved |
|---|---|---|---|
| `approve-all` | 0 of 17 | 0 of 17 | 8,043.75 |
| `review-all` | 17 of 17 | 17 of 17 | 0.00 |
| `agents` | not run yet | not run yet | not run yet |

The first two do no real checking. They are the scores to beat. `agents` runs the real workflow. It needs a key, costs money, and only starts with `--yes`:

```powershell
.venv\Scripts\python -m invoice_agents eval agents --yes
```

The rules were written with these same documents in mind, so the score will mostly show how well Claude reads them. The documents are also cleaner than real ones.

## Tests

```powershell
.venv\Scripts\python -m pytest
```

No key needed, and nothing is sent to Claude.

## Limits

- Reviewers type their own name. There is no login, so keep the page on your own computer.
- All amounts are treated as the same currency.
- Approving only records a decision. Nothing is paid.
