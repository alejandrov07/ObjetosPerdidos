"""Regla 5: eliminación de movimientos compensatorios.

Reemplaza el VLOOKUP + "Filtrar #N/A" del proceso manual.

Problema del enfoque en Excel
-----------------------------
VLOOKUP solo responde "¿existe al menos una contraparte?". Si hay 2 cargos de
1080.88 y 1 abono de 1080.88 con la misma llave, el Excel elimina LOS TRES,
aunque solo un par se compensa. Se pierde un cargo real de 1080.88 y el
resultado deja de cuadrar.

Enfoque propuesto: emparejamiento uno a uno
-------------------------------------------
1. Llave de emparejamiento = columnas configurables + importe absoluto.
2. Dentro de cada llave, cargos (+) y abonos (-) se ordenan por línea de origen.
3. El i-ésimo cargo se empareja con el i-ésimo abono. Lo que sobra se conserva.
4. Cada par recibe un identificador (par_compensacion) para auditoría.
Por construcción, la suma de lo eliminado es exactamente 0.

Cuando un grupo tiene más de un candidato por lado, QUÉ filas se emparejan es
arbitrario (por orden de línea). El total no cambia, pero el detalle sí; esos
grupos se reportan como "ambiguos" para revisión funcional.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from tesoreria.common.text import normalize_text
from tesoreria.common.validation import ValidationReport
from tesoreria.config import CompensationConfig

PAIR_COLUMN = "par_compensacion"
_KEY_SEPARATOR = "\x1f"
_GROUP_COLUMNS = ["_match_key", "_abs_units"]


@dataclass
class CompensationResult:
    kept: pd.DataFrame
    compensated: pd.DataFrame          # filas eliminadas, con par_compensacion
    groups: pd.DataFrame               # grupos llave+importe con cargos y abonos
    stats: dict[str, int] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------
def build_match_key(frame: pd.DataFrame, key_columns: tuple[str, ...],
                    absolute_value_columns: tuple[str, ...] = ()) -> pd.Series:
    missing = [c for c in key_columns if c not in frame.columns]
    if missing:
        raise KeyError(f"Columnas de llave inexistentes: {missing}")
    if not key_columns:
        return pd.Series("", index=frame.index)
    parts = []
    for column in key_columns:
        values = frame[column]
        if column in absolute_value_columns:
            values = values.abs()
        parts.append(values.map(normalize_text))
    key = parts[0]
    for part in parts[1:]:
        key = key + _KEY_SEPARATOR + part
    return key


def find_compensations(frame: pd.DataFrame, config: CompensationConfig,
                       report: ValidationReport | None = None) -> CompensationResult:
    report = report if report is not None else ValidationReport()
    stage = "compensacion"
    if not frame.index.is_unique:
        raise ValueError("El índice del DataFrame debe ser único para identificar pares.")

    work = frame.copy()
    work["_match_key"] = build_match_key(work, config.key_columns, config.absolute_value_columns)
    work["_abs_units"] = work["_saldo_units"].abs()
    work["_sign"] = np.sign(work["_saldo_units"].astype("float64")).astype(int)

    candidates = work[work["_sign"] != 0]
    groups = _group_summary(candidates, config.key_columns)

    if config.strategy == "one_to_one":
        pair_ids = _pair_one_to_one(candidates)
    else:
        pair_ids = _pair_legacy_excel(candidates)

    compensated_mask = work.index.isin(pair_ids.index)
    compensated = work[compensated_mask].copy()
    compensated[PAIR_COLUMN] = pair_ids.reindex(compensated.index)
    kept = work[~compensated_mask].copy()

    helper = ["_match_key", "_abs_units", "_sign"]
    kept = kept.drop(columns=helper)
    compensated = compensated.drop(columns=helper).sort_values([PAIR_COLUMN, "linea_origen"])

    stats = _stats(work, compensated, groups)
    _report(stats, config, report, stage)
    return CompensationResult(kept=kept, compensated=compensated, groups=groups, stats=stats)


def evaluate_candidate_keys(frame: pd.DataFrame, candidates: dict[str, tuple[str, ...]],
                            absolute_value_columns: tuple[str, ...] = ()) -> pd.DataFrame:
    """Compara llaves candidatas. Herramienta de análisis para el notebook 20.

    Una llave demasiado débil empareja movimientos no relacionados (muchos
    grupos ambiguos). Una demasiado fuerte deja reversos reales sin eliminar.
    La comparación contra la salida manual de Tesorería decide cuál usar.
    """
    rows = []
    for name, key in candidates.items():
        strict = find_compensations(frame, CompensationConfig(key, "one_to_one", absolute_value_columns))
        legacy = find_compensations(frame, CompensationConfig(key, "legacy_excel", absolute_value_columns))
        rows.append({
            "llave": name,
            "columnas": " + ".join(key) if key else "(solo importe)",
            "pares_1a1": strict.stats["pares"],
            "filas_eliminadas_1a1": strict.stats["filas_compensadas"],
            "grupos_ambiguos": strict.stats["grupos_ambiguos"],
            "filas_en_grupos_ambiguos": strict.stats["filas_en_grupos_ambiguos"],
            "filas_eliminadas_legacy": legacy.stats["filas_compensadas"],
            "saldo_neto_eliminado_legacy": legacy.stats["saldo_neto_eliminado_units"] / 100,
        })
    return pd.DataFrame(rows)


def pair_attribute_agreement(result: CompensationResult, columns: list[str]) -> pd.DataFrame:
    """Para pares encontrados, ¿qué atributos coinciden entre cargo y abono?

    Corriendo con una llave débil (solo importe) revela qué columnas son
    estables en los reversos reales y, por tanto, buenas candidatas a llave.
    """
    pairs = result.compensated.groupby(PAIR_COLUMN)
    rows = []
    for column in columns:
        same = pairs[column].nunique(dropna=False).eq(1)
        rows.append({"columna": column, "pares": int(len(same)),
                     "pares_mismo_valor": int(same.sum()),
                     "porcentaje": round(100 * float(same.mean()), 2) if len(same) else None})
    return pd.DataFrame(rows).sort_values("porcentaje", ascending=False, na_position="last")


# ---------------------------------------------------------------------------
# Estrategias
# ---------------------------------------------------------------------------
def _pair_one_to_one(candidates: pd.DataFrame) -> pd.Series:
    """Devuelve un Series índice_fila -> id_par solo para filas emparejadas."""
    if candidates.empty:
        return pd.Series(dtype=object)
    ordered = candidates.sort_values("linea_origen", kind="stable").copy()
    ordered["_rank"] = ordered.groupby(_GROUP_COLUMNS + ["_sign"]).cumcount()
    on = _GROUP_COLUMNS + ["_rank"]

    debits = ordered[ordered["_sign"] > 0][on].rename_axis("_row_debit").reset_index()
    credits = ordered[ordered["_sign"] < 0][on].rename_axis("_row_credit").reset_index()
    pairs = debits.merge(credits, on=on, how="inner")
    if pairs.empty:
        return pd.Series(dtype=object)

    pairs = pairs.sort_values("_row_debit").reset_index(drop=True)
    pairs["_pair_id"] = [f"P{n:06d}" for n in range(1, len(pairs) + 1)]
    return pd.concat([
        pd.Series(pairs["_pair_id"].to_numpy(), index=pairs["_row_debit"].to_numpy()),
        pd.Series(pairs["_pair_id"].to_numpy(), index=pairs["_row_credit"].to_numpy()),
    ])


def _pair_legacy_excel(candidates: pd.DataFrame) -> pd.Series:
    """Réplica del VLOOKUP: elimina toda fila con al menos una contraparte."""
    if candidates.empty:
        return pd.Series(dtype=object)
    present = set(zip(candidates["_match_key"], candidates["_saldo_units"].astype("int64")))
    has_counterpart = [
        (key, -int(saldo)) in present
        for key, saldo in zip(candidates["_match_key"], candidates["_saldo_units"])
    ]
    matched = candidates[has_counterpart]
    group_ids = matched.groupby(_GROUP_COLUMNS).ngroup() + 1
    return group_ids.map(lambda n: f"L{n:06d}")


# ---------------------------------------------------------------------------
# Resumen y reporte
# ---------------------------------------------------------------------------
def _group_summary(candidates: pd.DataFrame, key_columns: tuple[str, ...]) -> pd.DataFrame:
    columns = _GROUP_COLUMNS + list(key_columns) + ["importe", "cargos", "abonos", "pares",
                                                     "residuales", "ambiguo"]
    if candidates.empty:
        return pd.DataFrame(columns=columns)
    counts = (candidates.groupby(_GROUP_COLUMNS + ["_sign"]).size()
              .unstack(fill_value=0).reindex(columns=[1, -1], fill_value=0))
    counts.columns = ["cargos", "abonos"]
    counts = counts[(counts["cargos"] > 0) & (counts["abonos"] > 0)].reset_index()
    counts["pares"] = counts[["cargos", "abonos"]].min(axis=1)
    counts["residuales"] = (counts["cargos"] - counts["abonos"]).abs()
    counts["ambiguo"] = (counts["cargos"] > 1) | (counts["abonos"] > 1)
    counts["importe"] = counts["_abs_units"] / 100

    if key_columns:
        sample = candidates.drop_duplicates(_GROUP_COLUMNS)[_GROUP_COLUMNS + list(key_columns)]
        counts = counts.merge(sample, on=_GROUP_COLUMNS, how="left")
    return counts.reindex(columns=columns)


def _stats(work: pd.DataFrame, compensated: pd.DataFrame, groups: pd.DataFrame) -> dict[str, int]:
    ambiguous = groups[groups["ambiguo"].astype(bool)] if not groups.empty else groups
    return {
        "filas_evaluadas": int(len(work)),
        "filas_saldo_cero": int((work["_sign"] == 0).sum()),
        "filas_compensadas": int(len(compensated)),
        "pares": int(compensated[PAIR_COLUMN].nunique()) if len(compensated) else 0,
        "grupos_con_contraparte": int(len(groups)),
        "grupos_ambiguos": int(len(ambiguous)),
        "filas_en_grupos_ambiguos": int((ambiguous["cargos"] + ambiguous["abonos"]).sum()) if len(ambiguous) else 0,
        "residuales_en_grupos": int(groups["residuales"].sum()) if len(groups) else 0,
        "saldo_neto_eliminado_units": int(compensated["_saldo_units"].sum()) if len(compensated) else 0,
    }


def _report(stats: dict[str, int], config: CompensationConfig, report: ValidationReport, stage: str) -> None:
    key = " + ".join(config.key_columns) or "(solo importe)"
    report.info("COMPENSACION", f"Estrategia {config.strategy}; llave: {key} + importe absoluto. "
                f"Se eliminan {stats['filas_compensadas']} filas en {stats['pares']} pares/grupos.",
                count=stats["filas_compensadas"], stage=stage)
    if stats["filas_saldo_cero"]:
        report.info("SALDO_CERO", "Filas con saldo 0 no participan en la compensación y se conservan.",
                    count=stats["filas_saldo_cero"], stage=stage)
    if stats["grupos_ambiguos"]:
        report.warning("COMPENSACION_AMBIGUA",
                       "Grupos con más de un cargo o abono para la misma llave e importe. El total eliminado es "
                       "correcto, pero la elección de filas es por orden de línea. La llave podría ser insuficiente.",
                       count=stats["grupos_ambiguos"], stage=stage)
    if stats["saldo_neto_eliminado_units"] != 0:
        report.warning("COMPENSACION_NO_NETA",
                       f"Lo eliminado no suma cero ({stats['saldo_neto_eliminado_units'] / 100:,.2f}). "
                       "Esperado en la estrategia legacy_excel: confirma que el método manual elimina de más.",
                       stage=stage)
