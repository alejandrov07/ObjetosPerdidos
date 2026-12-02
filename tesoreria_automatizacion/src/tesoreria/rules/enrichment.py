"""Punto de extensión para clasificaciones basadas en catálogos (XLOOKUP).

Estado actual
-------------
* CatalogLookup: mecanismo genérico y validado para cruzar contra un catálogo
  maestro. Sustituye XLOOKUP/VLOOKUP con controles que Excel no tiene:
  llaves duplicadas en el catálogo y llaves sin correspondencia.
* Tipo Operación y Tipo Facturación: NO implementados (regla no definida).
  Solo se deja documentado cómo se conectarán.

Cómo se conectará Tipo Operación (cuando se confirme la regla)
---------------------------------------------------------------
    catalogo = pd.read_excel(paths.reference / "catalogo_tipo_operacion.xlsx", dtype=str)
    tipo_operacion = CatalogLookup(
        name="tipo_operacion", catalog=catalogo,
        source_key="codigo_trans", catalog_key="Código Trans",
        value_column="Tipo Operación", output_column="tipo_operacion",
    )
    run(input_path, enrichers=[tipo_operacion])

Pendientes funcionales antes de hacerlo: ver docs/ARQUITECTURA.md, sección 3.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

import pandas as pd

from tesoreria.common.text import normalize_text
from tesoreria.common.validation import ValidationReport


class Enricher(Protocol):
    """Contrato de cualquier paso que agrega columnas sin eliminar filas."""

    name: str

    def apply(self, frame: pd.DataFrame, report: ValidationReport) -> pd.DataFrame: ...


@dataclass
class CatalogLookup:
    """Equivalente controlado de XLOOKUP contra un catálogo maestro."""

    name: str
    catalog: pd.DataFrame
    source_key: str
    catalog_key: str
    value_column: str
    output_column: str
    default: object = None
    strip_leading_zeros: bool = False

    def _normalize_key(self, series: pd.Series) -> pd.Series:
        keys = series.map(normalize_text)
        if self.strip_leading_zeros:
            keys = keys.map(lambda k: re.sub(r"^0+(?=\d)", "", k))
        return keys

    def apply(self, frame: pd.DataFrame, report: ValidationReport) -> pd.DataFrame:
        stage = f"enriquecimiento:{self.name}"
        catalog = self.catalog[[self.catalog_key, self.value_column]].copy()
        catalog["_key"] = self._normalize_key(catalog[self.catalog_key])

        conflicting = catalog.groupby("_key")[self.value_column].nunique()
        conflicting = conflicting[conflicting > 1]
        if len(conflicting):
            report.error("CATALOGO_AMBIGUO",
                         f"El catálogo asigna más de un valor a la misma llave ({self.catalog_key}).",
                         count=len(conflicting), detail=", ".join(conflicting.index[:20]), stage=stage)
        mapping = catalog.drop_duplicates("_key").set_index("_key")[self.value_column]

        out = frame.copy()
        keys = self._normalize_key(out[self.source_key])
        out[self.output_column] = keys.map(mapping)
        missing = out[self.output_column].isna()
        if missing.any():
            unknown = sorted(set(out.loc[missing, self.source_key]))
            report.warning("LLAVE_SIN_CATALOGO",
                           f"Registros cuyo {self.source_key} no existe en el catálogo (equivale a #N/A).",
                           count=int(missing.sum()), detail=", ".join(map(str, unknown[:20])), stage=stage)
            if self.default is not None:
                out.loc[missing, self.output_column] = self.default
        return out


def tipo_operacion_enricher(*_args, **_kwargs) -> Enricher:
    raise NotImplementedError(
        "Tipo Operación pendiente de levantamiento: confirmar catálogo fuente, unicidad de "
        "Código Trans y tratamiento de códigos sin correspondencia. Usar CatalogLookup cuando se defina."
    )


def tipo_facturacion_enricher(*_args, **_kwargs) -> Enricher:
    raise NotImplementedError(
        "Tipo Facturación pendiente de levantamiento: valores observados 0, 'Facturación-Consumos', "
        "'Facturación-Avance Efectivo'; falta la regla que los asigna."
    )
