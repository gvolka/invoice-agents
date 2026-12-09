"""Command line entry point."""

import argparse


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="invoice_agents",
        description="Read invoices and receipts, match them to orders, flag anything odd.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("samples", help="make the fake invoices, receipts and orders")
    parser.parse_args(argv)

    from .samples import SAMPLES, make_samples

    labels = make_samples()
    print(f"Made {len(labels)} documents in {SAMPLES}")


if __name__ == "__main__":
    main()
