"""Composable schema and value-free validation reports."""

import re
from dataclasses import asdict, dataclass, field
from datetime import date

from ._io import read_rows


@dataclass(frozen=True)
class Schema:
    id_column: str = "order_id"
    amount_column: str = "expected_amount"
    phone_column: str = "phone"
    email_column: str = "email"
    date_column: str = "order_date"
    status_column: str = "status"
    decimal_separator: str = "."
    require_phone: bool = False
    statuses: frozenset = field(
        default_factory=lambda: frozenset(
            {"pending", "in_transit", "delivered", "returned", "cancelled", "failed"}
        )
    )

    def __post_init__(self):
        columns = [
            self.id_column,
            self.amount_column,
            self.phone_column,
            self.email_column,
            self.date_column,
            self.status_column,
        ]
        if any(not isinstance(c, str) or not c.strip() for c in columns):
            raise ValueError("column names must be non-empty strings")
        if len(set(columns)) != len(columns):
            raise ValueError("column mappings must be distinct")
        if self.decimal_separator not in (".", ","):
            raise ValueError("decimal separator must be a dot or comma")
        if (
            isinstance(self.statuses, str)
            or not self.statuses
            or any(not isinstance(s, str) or not s.strip() for s in self.statuses)
        ):
            raise ValueError("statuses must be a non-empty collection of non-empty strings")
        object.__setattr__(self, "statuses", frozenset(self.statuses))


@dataclass(frozen=True)
class Issue:
    row: int
    field: str
    code: str
    message: str


@dataclass(frozen=True)
class ValidationReport:
    total_count: int
    issues: tuple

    @property
    def invalid_count(self):
        return len({issue.row for issue in self.issues})

    @property
    def valid_count(self):
        return self.total_count - self.invalid_count

    def to_dict(self):
        return {
            "total_count": self.total_count,
            "valid_count": self.valid_count,
            "invalid_count": self.invalid_count,
            "issues": [asdict(issue) for issue in self.issues],
        }


def _validate(numbered_rows, schema):
    issues, seen, total = [], set(), 0
    money_pattern = rf"[0-9]{{1,28}}(?:{re.escape(schema.decimal_separator)}[0-9]{{1,6}})?"
    for line, row in numbered_rows:
        total += 1

        def issue(column, code, message):
            issues.append(Issue(line, column, code, message))

        def text(column):
            value = row.get(column, "")
            if not isinstance(value, str):
                issue(column, "invalid_type", "Field must be a string")
                return ""
            return value.strip()

        order_id = text(schema.id_column)
        if not order_id:
            issue(schema.id_column, "required", "Order ID is required")
        elif order_id in seen:
            issue(schema.id_column, "duplicate", "Order ID already appeared in an earlier record")
        else:
            seen.add(order_id)
        value = text(schema.amount_column)
        if not re.fullmatch(money_pattern, value):
            issue(schema.amount_column, "invalid_amount", "Expected a non-negative plain decimal")
        phone = text(schema.phone_column)
        if not phone and schema.require_phone:
            issue(schema.phone_column, "required", "Phone is required")
        elif phone:
            digits = re.sub(r"[+ ()\-.]", "", phone)
            if not re.fullmatch(r"\+?[0-9 ()\-.]+", phone) or not re.fullmatch(
                r"[0-9]{8,15}", digits
            ):
                issue(schema.phone_column, "invalid_phone", "Expected 8 to 15 phone digits")
        email = text(schema.email_column)
        if email and not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", email):
            issue(schema.email_column, "invalid_email", "Expected an email with a dotted domain")
        value = text(schema.date_column)
        if value:
            try:
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                    raise ValueError
                date.fromisoformat(value)
            except ValueError:
                issue(schema.date_column, "invalid_date", "Expected a valid YYYY-MM-DD date")
        value = text(schema.status_column)
        if value and value not in schema.statuses:
            issue(schema.status_column, "invalid_status", "Status is not in the configured set")
    return ValidationReport(total, tuple(issues))


def validate_orders(rows, *, schema=None):
    """Validate an iterable of string dictionaries; logical rows start at 2."""
    return _validate(enumerate(rows, 2), schema or Schema())


def validate_csv(path, *, schema=None, delimiter=",", encoding="utf-8-sig"):
    """Validate an export, raising ValueError for structural CSV errors."""
    schema = schema or Schema()
    required = {schema.id_column, schema.amount_column}
    if schema.require_phone:
        required.add(schema.phone_column)
    return _validate(read_rows(path, required, delimiter=delimiter, encoding=encoding), schema)
