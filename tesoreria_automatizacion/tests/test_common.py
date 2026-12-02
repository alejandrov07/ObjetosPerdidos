import pytest

from tesoreria.common.numbers import AmountParseError, parse_amount_to_units
from tesoreria.common.text import normalize_text


@pytest.mark.parametrize("raw, expected", [
    ("1,080.88", 108088),
    ("0.00", 0),
    ("(15.00)", -1500),
    ("15.00-", -1500),
    ("-3", -300),
    ("$ 2,000", 200000),
    ("", None),
    ("  ", None),
])
def test_parse_amount(raw, expected):
    assert parse_amount_to_units(raw) == expected


def test_parse_amount_decimal_comma():
    assert parse_amount_to_units("1.080,88", decimal_sep=",", thousands_sep=".") == 108088


@pytest.mark.parametrize("raw", ["abc", "1.234", "12a"])
def test_parse_amount_rejects_invalid(raw):
    with pytest.raises(AmountParseError):
        parse_amount_to_units(raw)


def test_normalize_text():
    assert normalize_text("  Transacción ") == "transaccion"
    assert normalize_text("DISTRIBUCION   de pago") == "distribucion de pago"
    assert normalize_text(None) == ""
