"""Orquestación del proceso Pagos y Facturación.

Flujo:
  1. Lectura y validación estructural      (sources.p4cmsbd131r2)   ~ Text To Columns
  2. Saldo = Débito - Crédito               (rules.balances)         Regla 4
  3. Filtro de eventos                      (rules.filters)          Reglas 2 y 3 ~ Filtrar Evento
  4. Eliminación de compensaciones          (rules.compensation)     Regla 5 ~ VLOOKUP + #N/A
  5. Enriquecimientos (vacío por ahora)     (rules.enrichment)       ~ XLOOKUP (futuro)
  6. Control de conservación de importes
  7. Escritura de salida                    (outputs.excel)          ~ Copiar / Pegar

El orquestador no contiene reglas; solo decide el orden y arma la salida.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Sequence

import pandas as pd

from tesoreria.common.validation import ValidationReport
from tesoreria.config import (
    OUTPUT_COLUMN_LABELS,
    P4CMSBD131R2_COLUMNS,
    PagosFacturacionConfig,
    ProjectPaths,
)
from tesoreria.outputs.excel import write_workbook
from tesoreria.rules.balances import add_saldo, totals
from tesoreria.rules.compensation import CompensationResult, find_compensations
from tesoreria.rules.enrichment import Enricher
from tesoreria.rules.filters import StepResult, filter_events
from tesoreria.sources.p4cmsbd131r2 import ReportMetadata, read_report

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    metadata: ReportMetadata
    resultado: pd.DataFrame      # columnas internas (para análisis en notebooks)
    excluidos: pd.DataFrame
    compensados: pd.DataFrame
    resumen: pd.DataFrame
    validation: ValidationReport
    output_path: Path | None

    @property
    def validaciones(self) -> pd.DataFrame:
        return self.validation.to_frame()

    def presentable(self, frame: pd.DataFrame) -> pd.DataFrame:
        return to_presentation(frame)


def run(input_path: str | Path, config: PagosFacturacionConfig | None = None, *,
        output_dir: str | Path | None = None, write_output: bool = True,
        enrichers: Sequence[Enricher] = ()) -> PipelineResult:
    config = config or PagosFacturacionConfig()
    report = ValidationReport(stage="pipeline")
    decimals = config.source.amount_decimals

    # 1. Lectura
    parsed = read_report(input_path, config.source)
    report.extend(parsed.validation)
    if config.stop_on_errors:
        report.raise_if_errors()

    # 2. Saldo
    data = add_saldo(parsed.data, decimals).reset_index(drop=True)

    # 3 y 4. Eventos y compensaciones (orden configurable, ver config)
    if config.compensate_before_event_filter:
        compensation = _compensate(data, config, report)
        events = filter_events(compensation.kept, config.eventos_incluidos, config.eventos_excluidos, report)
        resultado = events.kept
    else:
        events = filter_events(data, config.eventos_incluidos, config.eventos_excluidos, report)
        compensation = _compensate(events.kept, config, report)
        resultado = compensation.kept

    # 5. Enriquecimientos (Tipo Operación, Tipo Facturación... cuando se definan)
    for enricher in enrichers:
        rows_before = len(resultado)
        resultado = enricher.apply(resultado, report)
        if len(resultado) != rows_before:
            report.error("ENRIQUECIMIENTO_ALTERA_FILAS",
                         f"El paso {enricher.name} cambió el número de filas.", stage="pipeline")

    # 6. Conservación: lo leído = resultado + excluidos + compensados
    _check_conservation(data, resultado, events, compensation, report, decimals)
    resumen = _build_summary(data, events, compensation, resultado, decimals)

    # 7. Salida
    output_path = None
    if write_output:
        target_dir = Path(output_dir) if output_dir else ProjectPaths().ensure().output
        output_path = target_dir / _output_name(config.output_prefix, parsed.metadata)
        write_workbook(output_path, {
            "Resultado": to_presentation(resultado),
            "Compensados": to_presentation(compensation.compensated),
            "Excluidos": to_presentation(events.removed),
            "Resumen": resumen,
            "Validaciones": report.to_frame(),
            "Metadatos": parsed.metadata.to_frame(),
        })
        logger.info("Salida escrita en %s", output_path)

    return PipelineResult(metadata=parsed.metadata, resultado=resultado, excluidos=events.removed,
                          compensados=compensation.compensated, resumen=resumen,
                          validation=report, output_path=output_path)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------
def _compensate(frame: pd.DataFrame, config: PagosFacturacionConfig,
                report: ValidationReport) -> CompensationResult:
    if config.compensation.enabled:
        return find_compensations(frame, config.compensation, report)
    report.info("COMPENSACION_DESACTIVADA", "La Regla 5 está desactivada en la configuración.",
                stage="compensacion")
    empty = frame.iloc[0:0].assign(par_compensacion=pd.Series(dtype=object))
    return CompensationResult(kept=frame.copy(), compensated=empty, groups=pd.DataFrame(), stats={})


def _check_conservation(data: pd.DataFrame, resultado: pd.DataFrame, events: StepResult,
                        compensation: CompensationResult, report: ValidationReport, decimals: int) -> None:
    parts = (resultado, events.removed, compensation.compensated)
    rows_ok = len(data) == sum(len(p) for p in parts)
    amount_ok = int(data["_saldo_units"].sum()) == sum(int(p["_saldo_units"].sum()) for p in parts if len(p))
    if rows_ok and amount_ok:
        report.info("CONSERVACION_OK", "Filas e importes cuadran: leído = resultado + excluidos + compensados.",
                    stage="control")
    else:
        report.error("CONSERVACION_FALLIDA",
                     "Se perdieron o duplicaron filas o importes entre etapas. No usar el resultado.",
                     stage="control")


def _build_summary(data: pd.DataFrame, events: StepResult, compensation: CompensationResult,
                   resultado: pd.DataFrame, decimals: int) -> pd.DataFrame:
    rows = [
        ("1. Registros leídos (sin fila de total)", totals(data, decimals)),
        ("2. Excluidos por evento (Reglas 2 y 3)", totals(events.removed, decimals)),
        ("3. Eliminados por compensación (Regla 5)", totals(compensation.compensated, decimals)),
        ("4. Resultado final", totals(resultado, decimals)),
    ]
    frame = pd.DataFrame([{"Etapa": name, **values} for name, values in rows])
    return frame.rename(columns={"filas": "Filas", "debito": "Monto Débito",
                                 "credito": "Monto Crédito", "saldo": "Saldo"})


def to_presentation(frame: pd.DataFrame) -> pd.DataFrame:
    """Columnas de negocio en orden estable y con sus nombres originales."""
    base = ["linea_origen", *P4CMSBD131R2_COLUMNS.values(), "saldo"]
    extras = [c for c in frame.columns if c not in base and not c.startswith("_")]
    ordered = [c for c in base if c in frame.columns] + extras
    return frame[ordered].rename(columns=OUTPUT_COLUMN_LABELS).reset_index(drop=True)


def _output_name(prefix: str, metadata: ReportMetadata) -> str:
    raw_date = metadata.get("Fecha de Cierre") or metadata.get("Fecha de Proceso") or ""
    date_tag = re.sub(r"\D", "", raw_date)[:8] or "sin_fecha"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{prefix}_{date_tag}_{stamp}.xlsx"
