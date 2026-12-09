"""Command line entry point."""

import argparse


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="invoice_agents",
        description="Read invoices and receipts, match them to orders, flag anything odd.",
    )
    parser.parse_args(argv)
    parser.print_help()


if __name__ == "__main__":
    main()
