"""Validate e-commerce order CSV data and detect duplicate records."""

__version__ = "0.1.0"

from .core import Issue, Schema, ValidationReport, validate_csv, validate_orders

__all__ = ["Issue", "Schema", "ValidationReport", "validate_csv", "validate_orders"]
