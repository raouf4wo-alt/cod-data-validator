# COD Data Validator

A local Python library and CLI that validates e-commerce order exports before
reconciliation, analytics or courier import. Detect duplicate IDs, bad monetary
amounts, malformed contact fields, invalid dates and unknown statuses. Reports
contain row numbers and error codes, never raw customer values.

## Quick start

From this repository checkout:

```sh
python -m pip install .
cod-data-validator examples/orders.csv -o validation.json
python -m cod_data_validator examples/orders.csv
```

The synthetic example deliberately contains errors: the command returns **1**
and reports the affected rows. A valid export returns **0**. Bad configuration,
missing required headers, malformed CSV, encoding or I/O errors return **2**.
Without `-o`, JSON is printed to standard output. Errors go to standard error.

## Rules

- Required columns: `order_id` (non-empty, unique after trimming) and
  `expected_amount` (non-negative dot decimal, up to 28 integer/six fractional
  digits; no grouping, exponents, underscores, NaN or infinity).
- Optional `phone`: if supplied and non-empty, 8–15 ASCII digits with optional
  leading `+`, spaces, parentheses, dots or hyphens. This is structural validation,
  not proof a phone exists. `--require-phone` makes it mandatory on every row.
- Optional `email`: a simple non-whitespace local part and dotted domain;
  structural validation only, not full RFC validation or deliverability checks.
- Optional `order_date`: an actual calendar date in exactly `YYYY-MM-DD`.
- Optional `status`: `pending,in_transit,delivered,returned,cancelled,failed`.
  Blank optional fields are accepted; non-blank statuses are case-sensitive.

Header names are exact; duplicate/blank headings and ragged rows are rejected.
UTF-8 with optional BOM is the default. Quoted cells and multiline values are
supported. IDs are case-sensitive strings; leading zeros are preserved. The
second and subsequent occurrence of an ID are invalid, even if the first row
has other errors. The report counts unique invalid rows, not issue count.
No deduplication or silent repair is performed.

Map differing export columns and number conventions:

```sh
cod-data-validator orders.csv --id-column Reference --amount-column Total --delimiter ";" --decimal-separator "," --require-phone -o validation.json
```

`--phone-column`, `--email-column`, `--date-column`, `--status-column`,
`--encoding` and `--statuses delivered,returned,pending` configure the other
rules. Column mappings must be distinct and non-empty. Unknown optional
columns are ignored; required phone/status/date behavior can be extended through
the library or a future schema version.

## Python API

```python
from cod_data_validator import Schema, validate_orders, validate_csv

report = validate_orders(
    [
        {"order_id": "SYN-01", "expected_amount": "200.00", "phone": "+213 555 000 001"},
        {"order_id": "SYN-01", "expected_amount": "-4"},
    ]
)
assert report.invalid_count == 1
print(report.to_dict())
mapped = Schema(id_column="Reference", amount_column="Total")
# validate_csv("orders.csv", schema=mapped)
```

Each issue has `row`, `field`, `code` and a fixed explanatory `message`.
CSV row numbers refer to the ending physical line of each record (header is
line 1); library iterables use logical record numbers starting at 2. Processing
uses memory proportional to unique IDs and issues; reports can be large for
dirty files. Treat source files as private even when reports omit their values.
Reports are written atomically and cannot overwrite the input, including
existing path aliases. A fatal parse error leaves an existing report intact.

## Development

Python 3.10 or newer. No runtime dependencies; all data stays local.

```sh
python -m pip install -e . build ruff
python -m unittest discover -v
ruff check .
ruff format --check .
python -m build
```

CI tests Python 3.10, 3.12 and 3.15 on Windows/Linux, runs lint and format
checks, builds wheel and source distributions and checks the installed wheel
outside the checkout. See [CONTRIBUTING.md](CONTRIBUTING.md),
[ROADMAP.md](ROADMAP.md) and [LICENSE](LICENSE). All examples are synthetic.
This early release has no claimed adoption or registry publication.
