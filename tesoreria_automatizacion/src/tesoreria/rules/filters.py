"""Reglas 2 y 3: filtro por Evento.

Reemplaza el paso manual "Filtrar Evento". A diferencia del autofiltro de
Excel, aquí las filas descartadas NO desaparecen: se devuelven con su motivo
para la hoja de auditoría "Excluidos".
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from tesoreria.common.text import normalize_series, normalize_text
from tesoreria.common.validation import ValidationReport

EXCLUSION_REASON_COLUMN = "motivo_exclusion"


@dataclass
class StepResult:
    kept: pd.DataFrame
    removed: pd.DataFrame  # incluye la columna motivo_exclusion


def filter_events(frame: pd.DataFrame, include: tuple[str, ...], exclude: tuple[str, ...],
                  report: ValidationReport, column: str = "evento") -> StepResult:
    stage = "filtro_evento"
    include_n = {normalize_text(e) for e in include}
    exclude_n = {normalize_text(e) for e in exclude}

    contradiction = include_n & exclude_n
    if contradiction:
        report.error("REGLA_CONTRADICTORIA",
                     f"Eventos a la vez incluidos y excluidos: {sorted(contradiction)}", stage=stage)

    normalized = normalize_series(frame[column])

    # Visibilidad de todos los eventos presentes: un evento nuevo en la fuente no debe pasar inadvertido.
    counts = frame[column].replace("", "(vacío)").value_counts()
    report.info("EVENTOS_PRESENTES", "Distribución de eventos en la fuente.",
                detail="; ".join(f"{k}={v}" for k, v in counts.items()), stage=stage)
    known = include_n | exclude_n
    unknown = sorted({raw for raw, norm in zip(frame[column], normalized) if norm not in known})
    if unknown:
        report.warning("EVENTOS_NO_CLASIFICADOS",
                       "Eventos que no están ni en la lista de incluidos ni en la de excluidos. "
                       "Con la Regla 2 activa se descartan; confirmar que sea correcto.",
                       detail=", ".join(repr(u) for u in unknown), stage=stage)
    if include_n and exclude_n and not (exclude_n & include_n):
        report.info("REGLA_3_REDUNDANTE",
                    "La Regla 3 (excluir eventos) es redundante mientras exista la Regla 2 "
                    "(lista de incluidos). Se mantiene como salvaguarda.", stage=stage)

    is_excluded = normalized.isin(exclude_n)
    not_included = ~normalized.isin(include_n) if include_n else pd.Series(False, index=frame.index)
    removed_mask = is_excluded | not_included

    removed = frame[removed_mask].copy()
    removed[EXCLUSION_REASON_COLUMN] = ""
    removed.loc[is_excluded[removed_mask], EXCLUSION_REASON_COLUMN] = "Evento excluido (Regla 3)"
    removed.loc[~is_excluded[removed_mask], EXCLUSION_REASON_COLUMN] = "Evento no incluido (Regla 2)"

    kept = frame[~removed_mask].copy()
    report.info("FILTRO_EVENTO", f"Se conservan {len(kept)} filas y se excluyen {len(removed)} por evento.",
                count=len(removed), stage=stage)
    return StepResult(kept=kept, removed=removed)
