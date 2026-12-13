"""Command line entry point."""

import argparse
import os
import subprocess
import sys

from .claude import ClaudeError
from .evals import CHECKERS, COSTS_MONEY, run_eval
from .samples import SAMPLES, make_samples
from .settings import ROOT


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="invoice_agents",
        description="Read invoices and receipts, match them to orders, flag anything odd.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("samples", help="make the fake invoices, receipts and orders")
    page = commands.add_parser("page", help="open the review page")
    page.add_argument("--demo", action="store_true", help="use the fake documents, without Claude")
    evaluate = commands.add_parser("eval", help="score a checker against the answer key")
    evaluate.add_argument("checker", choices=CHECKERS, help="which checker to score")
    evaluate.add_argument("--yes", action="store_true", help="agree to paid requests to Claude")
    args = parser.parse_args(argv)

    if args.command == "samples":
        print(f"Made {len(make_samples())} documents in {SAMPLES}")
    elif args.command == "page":
        env = os.environ | {"INVOICE_AGENTS_DEMO": "1" if args.demo else "0"}
        try:
            return subprocess.call([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py")], cwd=ROOT, env=env)
        except KeyboardInterrupt:
            return 0
    else:
        if args.checker in COSTS_MONEY and not args.yes:
            print("This sends all 34 fake documents to Claude, which costs money. Add --yes to go ahead.")
            return 1
        try:
            print(run_eval(args.checker))
        except ClaudeError as error:
            print(error)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
