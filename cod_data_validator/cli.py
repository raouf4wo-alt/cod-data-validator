"""Validate order CSVs and emit JSON reports without copying customer values."""

import argparse
import json
import sys
from pathlib import Path

from ._io import atomic_text, protect_outputs
from .core import Schema, validate_csv


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    for flag, default in [
        ("id", "order_id"),
        ("amount", "expected_amount"),
        ("phone", "phone"),
        ("email", "email"),
        ("date", "order_date"),
        ("status", "status"),
    ]:
        parser.add_argument(f"--{flag}-column", default=default)
    parser.add_argument("--delimiter", default=",")
    parser.add_argument("--decimal-separator", choices=[".", ","], default=".")
    parser.add_argument("--encoding", default="utf-8-sig")
    parser.add_argument("--require-phone", action="store_true")
    parser.add_argument("--statuses", help="Comma-separated allowed statuses")
    args = parser.parse_args(argv)
    try:
        if args.output:
            protect_outputs([args.input], [args.output])
        options = {
            f"{key}_column": getattr(args, f"{key}_column")
            for key in ["id", "amount", "phone", "email", "date", "status"]
        }
        if args.statuses is not None:
            options["statuses"] = frozenset(s.strip() for s in args.statuses.split(","))
        schema = Schema(
            **options, decimal_separator=args.decimal_separator, require_phone=args.require_phone
        )
        report = validate_csv(
            args.input, schema=schema, delimiter=args.delimiter, encoding=args.encoding
        )
        output = json.dumps(report.to_dict(), indent=2) + "\n"
        if args.output:
            with atomic_text(args.output) as stream:
                stream.write(output)
        else:
            print(output, end="")
        return 1 if report.invalid_count else 0
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
