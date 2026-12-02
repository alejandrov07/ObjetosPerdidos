"""Regla 4: Saldo = Monto Débito - Monto Crédito.

Se calcula en centavos enteros (_saldo_units) para que las comparaciones sean
exactas, y se expone en moneda (saldo) solo para presentación.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def add_saldo(frame: pd.DataFrame, decimals: int = 2) -> pd.DataFrame:
    out = frame.copy()
    out["_saldo_units"] = out["_debito_units"] - out["_credito_units"]
    out["saldo"] = out["_saldo_units"].to_numpy(dtype="float64", na_value=np.nan) / (10 ** decimals)
    return out


def totals(frame: pd.DataFrame, decimals: int = 2) -> dict[str, float | int]:
    """Totales de control de un DataFrame en cualquier etapa del proceso."""
    scale = 10 ** decimals
    return {
        "filas": int(len(frame)),
        "debito": int(frame["_debito_units"].sum()) / scale if len(frame) else 0.0,
        "credito": int(frame["_credito_units"].sum()) / scale if len(frame) else 0.0,
        "saldo": int(frame["_saldo_units"].sum()) / scale if len(frame) else 0.0,
    }
