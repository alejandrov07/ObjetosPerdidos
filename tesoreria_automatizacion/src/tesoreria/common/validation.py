"""Bitácora de validaciones del proceso.

Cada etapa registra hallazgos (INFO / WARNING / ERROR) en un ValidationReport.
El reporte se exporta a la hoja "Validaciones" del Excel de salida, de modo que
quien revisa el resultado sabe exactamente qué se detectó y en qué líneas.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import pandas as pd


class Severity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


@dataclass
class Issue:
    stage: str
    code: str
    severity: Severity
    message: str
    count: int | None = None
    detail: str = ""


class DataValidationError(Exception):
    """Error que impide continuar. Trae el reporte completo para diagnóstico."""

    def __init__(self, message: str, report: "ValidationReport | None" = None):
        super().__init__(message)
        self.report = report


@dataclass
class ValidationReport:
    stage: str = "general"
    issues: list[Issue] = field(default_factory=list)

    # -- registro ----------------------------------------------------------
    def add(self, severity: Severity, code: str, message: str, *,
            count: int | None = None, detail: str = "", stage: str | None = None) -> None:
        self.issues.append(Issue(stage or self.stage, code, severity, message, count, detail))

    def info(self, code: str, message: str, **kwargs) -> None:
        self.add(Severity.INFO, code, message, **kwargs)

    def warning(self, code: str, message: str, **kwargs) -> None:
        self.add(Severity.WARNING, code, message, **kwargs)

    def error(self, code: str, message: str, **kwargs) -> None:
        self.add(Severity.ERROR, code, message, **kwargs)

    def extend(self, other: "ValidationReport") -> None:
        self.issues.extend(other.issues)

    # -- consulta ----------------------------------------------------------
    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity is Severity.ERROR]

    @property
    def has_errors(self) -> bool:
        return bool(self.errors)

    def raise_if_errors(self) -> None:
        if self.has_errors:
            lines = "\n".join(f"  [{i.stage}] {i.code}: {i.message} {i.detail}".rstrip()
                              for i in self.errors)
            raise DataValidationError(f"El proceso se detuvo por errores de validación:\n{lines}", self)

    def to_frame(self) -> pd.DataFrame:
        columns = ["Etapa", "Código", "Severidad", "Mensaje", "Registros", "Detalle"]
        rows = [[i.stage, i.code, i.severity.value, i.message, i.count, i.detail]
                for i in self.issues]
        return pd.DataFrame(rows, columns=columns)


def sample_lines(lines: list[int], limit: int = 20) -> str:
    """Texto corto con las primeras líneas afectadas, para el campo Detalle."""
    shown = ", ".join(str(n) for n in lines[:limit])
    suffix = f" (y {len(lines) - limit} más)" if len(lines) > limit else ""
    return f"Líneas: {shown}{suffix}" if lines else ""
