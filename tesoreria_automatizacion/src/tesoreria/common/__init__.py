"""Utilidades transversales sin reglas de negocio (texto, números, validación, logging)."""
from tesoreria.common.logging_setup import configure_logging
from tesoreria.common.numbers import AmountParseError, parse_amount_to_units
from tesoreria.common.text import normalize_series, normalize_text
from tesoreria.common.validation import (
    DataValidationError,
    Issue,
    Severity,
    ValidationReport,
)

__all__ = [
    "AmountParseError",
    "DataValidationError",
    "Issue",
    "Severity",
    "ValidationReport",
    "configure_logging",
    "normalize_series",
    "normalize_text",
    "parse_amount_to_units",
]
