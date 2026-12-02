"""Conciliación del resultado Python contra el resultado manual de Excel.

Se usa durante la etapa de paralelo (notebook 90): ambos procesos corren sobre
el mismo archivo y se comparan como multiconjuntos (llave + importe + número
de ocurrencias), porque los registros no traen un identificador único.
"""
from __future__ import annotations

import pandas as pd

from tesoreria.common.text import normalize_text


def compare_multisets(python_result: pd.DataFrame, manual_result: pd.DataFrame,
                      key_columns: list[str], amount_column: str = "saldo") -> pd.DataFrame:
    """Devuelve solo las combinaciones llave+importe donde ambos resultados difieren.

    Ambos DataFrames deben tener las columnas key_columns y amount_column con
    los mismos nombres (renombrar el Excel manual antes de llamar).
    Un DataFrame vacío significa conciliación exitosa.
    """
    def counts(frame: pd.DataFrame, label: str) -> pd.DataFrame:
        work = pd.DataFrame({c: frame[c].map(normalize_text) for c in key_columns})
        work["importe_centavos"] = (pd.to_numeric(frame[amount_column]) * 100).round().astype("int64")
        return work.groupby(key_columns + ["importe_centavos"]).size().rename(label).reset_index()

    merged = counts(python_result, "n_python").merge(
        counts(manual_result, "n_manual"), on=key_columns + ["importe_centavos"], how="outer")
    merged[["n_python", "n_manual"]] = merged[["n_python", "n_manual"]].fillna(0).astype(int)
    merged["diferencia"] = merged["n_python"] - merged["n_manual"]
    merged["estado"] = "diferencia_en_ocurrencias"
    merged.loc[merged["n_manual"] == 0, "estado"] = "solo_en_python"
    merged.loc[merged["n_python"] == 0, "estado"] = "solo_en_manual"
    merged["importe"] = merged["importe_centavos"] / 100
    differences = merged[merged["diferencia"] != 0]
    return differences.drop(columns="importe_centavos").reset_index(drop=True)
