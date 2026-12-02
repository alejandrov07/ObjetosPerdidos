"""Conversión de importes de texto a enteros exactos (centavos).

Decisión de diseño: los importes se manejan internamente como ENTEROS en la
unidad mínima de la moneda (centavos). Así, 1080.88 - 1080.88 es exactamente 0
y la detección de compensaciones no depende de errores de punto flotante,
que en Excel aparecen como saldos de 1.13687E-13.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_NUMERIC = re.compile(r"^(\d+(\.\d*)?|\.\d+)$")


class AmountParseError(ValueError):
    """El texto no representa un importe válido con el formato configurado."""


def parse_amount_to_units(
    raw: object,
    *,
    decimals: int = 2,
    decimal_sep: str = ".",
    thousands_sep: str = ",",
) -> int | None:
    """Convierte un importe en texto a entero de unidades mínimas.

    Ejemplos con decimals=2: "1,080.88" -> 108088, "(15.00)" -> -1500,
    "15.00-" -> -1500, "" -> None.

    Es estricto: si el valor trae más decimales de los permitidos lanza
    AmountParseError en vez de redondear en silencio.
    """
    if raw is None:
        return None
    text = str(raw).strip()
    if text in ("", "-"):
        return None

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative, text = True, text[1:-1].strip()
    if text.endswith("-"):  # formato mainframe: 1,080.88-
        negative, text = True, text[:-1].strip()
    if text.startswith("-"):
        negative, text = True, text[1:].strip()
    elif text.startswith("+"):
        text = text[1:].strip()

    text = text.replace("$", "").replace(" ", "")
    if thousands_sep:
        text = text.replace(thousands_sep, "")
    if decimal_sep != ".":
        text = text.replace(decimal_sep, ".")

    if not _NUMERIC.match(text):
        raise AmountParseError(f"Importe no numérico: {raw!r}")
    try:
        scaled = Decimal(text) * (Decimal(10) ** decimals)
    except InvalidOperation as exc:  # pragma: no cover (cubierto por la regex)
        raise AmountParseError(f"Importe inválido: {raw!r}") from exc
    if scaled != scaled.to_integral_value():
        raise AmountParseError(f"Importe con más de {decimals} decimales: {raw!r}")

    units = int(scaled)
    return -units if negative else units
