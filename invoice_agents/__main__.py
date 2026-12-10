"""Command line entry point."""

import argparse

from .evals import CHECKERS, run_eval
from .samples import SAMPLES, make_samples


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="invoice_agents",
        description="Read invoices and receipts, match them to orders, flag anything odd.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("samples", help="make the fake invoices, receipts and orders")
    evaluate = commands.add_parser("eval", help="score a checker against the answer key")
    evaluate.add_argument("checker", choices=CHECKERS, help="which checker to score")
    args = parser.parse_args(argv)

    if args.command == "samples":
        print(f"Made {len(make_samples())} documents in {SAMPLES}")
    else:
        print(run_eval(args.checker))


if __name__ == "__main__":
    main()
