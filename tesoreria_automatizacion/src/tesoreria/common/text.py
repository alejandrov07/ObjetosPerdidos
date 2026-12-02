"""Normalización de texto para comparaciones robustas.

En Excel, "Transacción", "TRANSACCION" y "Transaccion " se comparan de forma
inconsistente según la función usada. Aquí toda comparación de texto de
negocio pasa por normalize_text: sin acentos, sin mayúsculas, espacios
colapsados.
"""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

_WHITESPACE = re.compile(r"\s+")


def normalize_text(value: object) -> str:
    """Devuelve una versión comparable del valor. Nulos -> cadena vacía."""
    if value is None:
        return ""
    if not isinstance(value, str):
        try:
            if pd.isna(value):
                return ""
        except (TypeError, ValueError):
            pass
        value = str(value)
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _WHITESPACE.sub(" ", without_accents).strip().casefold()


def normalize_series(series: pd.Series) -> pd.Series:
    return series.map(normalize_text)
