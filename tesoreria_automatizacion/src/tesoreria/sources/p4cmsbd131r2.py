"""Lector del reporte P4CMSBD131R2 (Resumen Contable por Cuentas).

Reemplaza el paso manual "Text To Columns". Responsabilidad única: convertir
el archivo físico en un DataFrame tipado y confiable, más sus metadatos y la
fila de total. NO aplica reglas de negocio (eventos, compensaciones).

Particularidades que resuelve sin depender de números de línea fijos:
  * Bloque de metadatos administrativos antes de la tabla.
  * Encabezado localizado por columnas ancla y delimitador autodetectado.
  * Delimitador extra al final de cada fila.
  * Fila "Total (NNN)" que cierra la tabla: se separa y se usa como control.
  * Códigos (Código Trans, cuentas) se conservan como TEXTO para no perder
    ceros a la izquierda, algo que "Text To Columns" de Excel sí destruye.
"""
from __future__ import annotations

import csv
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from tesoreria.common.numbers import AmountParseError, parse_amount_to_units
from tesoreria.common.text import normalize_text
from tesoreria.common.validation import DataValidationError, ValidationReport, sample_lines
from tesoreria.config import P4CMSBD131R2_COLUMNS, SourceFormat

logger = logging.getLogger(__name__)

SOURCE_NAME = "P4CMSBD131R2"
TEXT_COLUMNS = (
    "cuenta_operativa", "cuenta_contable", "centro_costo",
    "codigo_trans", "origen_trans", "evento", "journal_id",
)
_TOTAL_LABEL_NUMBER = re.compile(r"\((\d+)\)")


# ---------------------------------------------------------------------------
# Estructuras de salida
# ---------------------------------------------------------------------------
@dataclass
class ReportMetadata:
    source_file: Path
    encoding: str
    delimiter: str
    header_line: int  # 1-based, como lo vería un usuario en un editor
    fields: dict[str, str] = field(default_factory=dict)
    title_lines: list[str] = field(default_factory=list)

    def get(self, name: str, default: str | None = None) -> str | None:
        """Busca un metadato por nombre, ignorando acentos y mayúsculas."""
        wanted = normalize_text(name)
        for key, value in self.fields.items():
            if normalize_text(key) == wanted:
                return value
        return default

    def to_frame(self) -> pd.DataFrame:
        rows = [("Archivo", self.source_file.name), ("Codificación", self.encoding),
                ("Delimitador", repr(self.delimiter)), ("Línea encabezado", str(self.header_line))]
        rows += [("Título", t) for t in self.title_lines]
        rows += list(self.fields.items())
        return pd.DataFrame(rows, columns=["Campo", "Valor"])


@dataclass
class TotalRow:
    line: int
    label: str
    label_number: int | None
    cantidad: int | None
    debito_units: int | None
    credito_units: int | None


@dataclass
class ParsedReport:
    metadata: ReportMetadata
    data: pd.DataFrame
    total: TotalRow | None
    validation: ValidationReport


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------
def read_report(path: str | Path, fmt: SourceFormat | None = None) -> ParsedReport:
    """Lee el archivo P4CMSBD131R2 y devuelve datos tipados + validaciones.

    Columnas del DataFrame resultante:
      linea_origen            int, línea física del archivo (trazabilidad)
      cuenta_operativa ...    texto (ver TEXT_COLUMNS)
      cantidad                Int64
      monto_debito/credito    float (solo presentación)
      _debito_units/_credito_units  Int64 en centavos (cálculos exactos)
    """
    fmt = fmt or SourceFormat()
    path = Path(path)
    report = ValidationReport(stage="lectura")
    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo de entrada: {path}")

    text, encoding = _decode(path.read_bytes(), fmt.encodings)
    lines = text.splitlines()
    header_idx, delimiter, header_cells = _locate_header(lines, fmt)
    columns = _map_columns(header_cells, report)

    metadata = ReportMetadata(
        source_file=path, encoding=encoding, delimiter=delimiter, header_line=header_idx + 1,
    )
    _parse_metadata(lines[:header_idx], delimiter, metadata)

    records, total_cells, total_line = _split_body(lines, header_idx, delimiter, len(columns), fmt, report)
    data = _build_frame(records, columns)
    data = _convert_types(data, fmt, report)
    _check_rows(data, report)

    total = _parse_total(total_cells, total_line, columns, fmt, report) if total_cells else None
    _check_control_totals(data, total, fmt, report)

    report.info("LECTURA_OK", f"Se leyeron {len(data)} registros de detalle.", count=len(data),
                detail=f"Codificación={encoding}, delimitador={delimiter!r}, encabezado en línea {header_idx + 1}")
    logger.info("%s: %s registros leídos de %s", SOURCE_NAME, len(data), path.name)
    return ParsedReport(metadata=metadata, data=data, total=total, validation=report)


# ---------------------------------------------------------------------------
# Paso 1: decodificación y localización del encabezado
# ---------------------------------------------------------------------------
def _decode(raw: bytes, encodings: tuple[str, ...]) -> tuple[str, str]:
    for encoding in encodings:
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise DataValidationError(f"No se pudo decodificar el archivo con {encodings}")


def _split_cells(line: str, delimiter: str) -> list[str]:
    row = next(csv.reader([line], delimiter=delimiter), [])
    return [cell.strip() for cell in row]


def _trim_trailing_empty(cells: list[str]) -> list[str]:
    cells = list(cells)
    while cells and cells[-1] == "":
        cells.pop()
    return cells


def _locate_header(lines: list[str], fmt: SourceFormat) -> tuple[int, str, list[str]]:
    anchors = {normalize_text(a) for a in fmt.header_anchors}
    for idx, line in enumerate(lines):
        if not line.strip():
            continue
        for delimiter in fmt.delimiters:
            if delimiter not in line:
                continue
            cells = _split_cells(line, delimiter)
            if anchors <= {normalize_text(c) for c in cells}:
                return idx, delimiter, _trim_trailing_empty(cells)
    raise DataValidationError(
        f"No se encontró la fila de encabezado (columnas ancla {fmt.header_anchors}) "
        f"con delimitadores {fmt.delimiters}. ¿Cambió el layout del reporte?"
    )


def _map_columns(header_cells: list[str], report: ValidationReport) -> list[str]:
    expected = {normalize_text(src): canonical for src, canonical in P4CMSBD131R2_COLUMNS.items()}
    names: list[str] = []
    for position, cell in enumerate(header_cells):
        canonical = expected.get(normalize_text(cell))
        if canonical is None:
            canonical = f"extra_{position}"
            report.warning("COLUMNA_NO_ESPERADA",
                           f"Columna no reconocida en el encabezado: {cell!r}. Se conserva como {canonical}.")
        if canonical in names:
            report.error("COLUMNA_DUPLICADA", f"La columna {cell!r} aparece más de una vez.")
            canonical = f"{canonical}_dup_{position}"
        names.append(canonical)

    missing = [src for src, canonical in P4CMSBD131R2_COLUMNS.items() if canonical not in names]
    if missing:
        report.error("COLUMNAS_FALTANTES", f"Faltan columnas obligatorias: {missing}")
        raise DataValidationError(f"Layout inválido, faltan columnas: {missing}", report)
    return names


# ---------------------------------------------------------------------------
# Paso 2: metadatos administrativos
# ---------------------------------------------------------------------------
def _parse_metadata(lines: list[str], delimiter: str, metadata: ReportMetadata) -> None:
    """Interpreta 'Clave: Valor' o 'Clave<delim>Valor'. Lo demás se guarda como título."""
    for line in lines:
        cells = [c for c in _split_cells(line, delimiter) if c]
        if not cells:
            continue
        if len(cells) == 1:
            cell = cells[0]
            if ":" in cell:
                key, value = cell.split(":", 1)
                metadata.fields[key.strip()] = value.strip()
            else:
                metadata.title_lines.append(cell)
        else:
            metadata.fields[cells[0].rstrip(":").strip()] = " ".join(cells[1:]).strip()


# ---------------------------------------------------------------------------
# Paso 3: separar detalle, fila de total y pie
# ---------------------------------------------------------------------------
def _split_body(lines: list[str], header_idx: int, delimiter: str, n_cols: int,
                fmt: SourceFormat, report: ValidationReport
                ) -> tuple[list[tuple[int, list[str]]], list[str] | None, int | None]:
    total_pattern = re.compile(rf"^{re.escape(normalize_text(fmt.total_row_prefix))}\b")
    records: list[tuple[int, list[str]]] = []
    malformed: list[int] = []
    footer: list[int] = []
    total_cells: list[str] | None = None
    total_line: int | None = None

    for idx in range(header_idx + 1, len(lines)):
        line_no = idx + 1
        line = lines[idx]
        if total_cells is not None:
            if line.strip():
                footer.append(line_no)
            continue
        if not line.strip():
            continue
        cells = _split_cells(line, delimiter)
        if not any(cells):
            continue
        first_value = next(c for c in cells if c)
        if total_pattern.match(normalize_text(first_value)):
            total_cells, total_line = _fit(cells, n_cols), line_no
            continue
        # Delimitador extra al final: se eliminan celdas vacías sobrantes,
        # sin recortar columnas legítimamente vacías dentro del rango.
        while len(cells) > n_cols and cells[-1] == "":
            cells.pop()
        if len(cells) != n_cols:
            malformed.append(line_no)
            continue
        records.append((line_no, cells))

    if malformed:
        report.error("FILAS_MAL_FORMADAS",
                     f"{len(malformed)} filas no tienen {n_cols} columnas (¿importe con separador de miles sin comillas?).",
                     count=len(malformed), detail=sample_lines(malformed))
    if total_cells is None:
        report.warning("SIN_FILA_TOTAL", "No se encontró la fila de total; no se pueden validar totales de control.")
    else:
        report.info("FILA_TOTAL_EXCLUIDA", "Fila de total separada del detalle (Regla 1).",
                    detail=f"Línea {total_line}")
    if footer:
        report.warning("LINEAS_DESPUES_DEL_TOTAL", "Hay contenido después de la fila de total; se ignoró.",
                       count=len(footer), detail=sample_lines(footer))
    if not records:
        report.error("SIN_REGISTROS", "El archivo no contiene registros de detalle.")
    return records, total_cells, total_line


def _fit(cells: list[str], n_cols: int) -> list[str]:
    cells = cells[:n_cols]
    return cells + [""] * (n_cols - len(cells))


def _build_frame(records: list[tuple[int, list[str]]], columns: list[str]) -> pd.DataFrame:
    frame = pd.DataFrame([cells for _, cells in records], columns=columns, dtype=object)
    frame.insert(0, "linea_origen", [line_no for line_no, _ in records])
    return frame.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Paso 4: tipado
# ---------------------------------------------------------------------------
def _parse_column(frame: pd.DataFrame, column: str, parser: Callable[[str], int | None],
                  report: ValidationReport, empty_value: int | None = None) -> list[int | None]:
    """Vacío -> empty_value. Inválido -> None (nulo) y se registra como ERROR."""
    values: list[int | None] = []
    invalid: list[int] = []
    for line_no, raw in zip(frame["linea_origen"], frame[column]):
        try:
            value = parser(raw)
            values.append(empty_value if value is None else value)
        except AmountParseError:
            values.append(None)
            invalid.append(line_no)
    if invalid:
        report.error("VALOR_NUMERICO_INVALIDO", f"Valores no interpretables en la columna {column}.",
                     count=len(invalid), detail=sample_lines(invalid))
    return values


def _convert_types(frame: pd.DataFrame, fmt: SourceFormat, report: ValidationReport) -> pd.DataFrame:
    frame = frame.copy()
    scale = 10 ** fmt.amount_decimals

    for column in TEXT_COLUMNS:
        frame[column] = frame[column].fillna("").astype(str).str.strip()

    def amount_parser(raw: str) -> int | None:
        return parse_amount_to_units(raw, decimals=fmt.amount_decimals,
                                     decimal_sep=fmt.decimal_sep, thousands_sep=fmt.thousands_sep)

    def quantity_parser(raw: str) -> int | None:
        return parse_amount_to_units(raw, decimals=0, decimal_sep=fmt.decimal_sep,
                                     thousands_sep=fmt.thousands_sep)

    frame["cantidad"] = pd.array(_parse_column(frame, "cantidad", quantity_parser, report), dtype="Int64")

    for source, target in (("monto_debito", "_debito_units"), ("monto_credito", "_credito_units")):
        empty = int((frame[source].fillna("").astype(str).str.strip() == "").sum())
        if empty:
            report.info("IMPORTE_VACIO", f"{source}: celdas vacías interpretadas como 0.", count=empty)
        parsed = _parse_column(frame, source, amount_parser, report, empty_value=0)
        frame[target] = pd.array(parsed, dtype="Int64")
        frame[source] = frame[target].to_numpy(dtype="float64", na_value=np.nan) / scale
    return frame


def _check_rows(frame: pd.DataFrame, report: ValidationReport) -> None:
    """Hallazgos de calidad que no detienen el proceso pero deben revisarse."""
    if frame.empty:
        return
    debit, credit = frame["_debito_units"], frame["_credito_units"]
    lines = frame["linea_origen"]

    negatives = lines[(debit < 0).fillna(False) | (credit < 0).fillna(False)].tolist()
    if negatives:
        report.warning("IMPORTE_NEGATIVO", "Hay débitos o créditos negativos; el saldo puede invertir su signo.",
                       count=len(negatives), detail=sample_lines(negatives))

    both = lines[((debit != 0) & (credit != 0)).fillna(False)].tolist()
    if both:
        report.warning("DEBITO_Y_CREDITO_EN_MISMA_FILA",
                       "Filas con débito y crédito simultáneos. Confirmar si es válido para el negocio.",
                       count=len(both), detail=sample_lines(both))

    zero = lines[((debit == 0) & (credit == 0)).fillna(False)].tolist()
    if zero:
        report.info("FILA_SIN_IMPORTE", "Filas con débito y crédito en cero.", count=len(zero),
                    detail=sample_lines(zero))

    no_event = lines[frame["evento"] == ""].tolist()
    if no_event:
        report.warning("EVENTO_VACIO", "Filas sin Evento; quedarán excluidas por la Regla 2.",
                       count=len(no_event), detail=sample_lines(no_event))

    business = [c for c in P4CMSBD131R2_COLUMNS.values()]
    duplicated = lines[frame.duplicated(subset=business, keep=False)].tolist()
    if duplicated:
        report.warning("FILAS_IDENTICAS",
                       "Hay filas idénticas en todas sus columnas. No se eliminan; confirmar si son duplicados reales.",
                       count=len(duplicated), detail=sample_lines(duplicated))


# ---------------------------------------------------------------------------
# Paso 5: fila de total y totales de control
# ---------------------------------------------------------------------------
def _parse_total(cells: list[str], line_no: int | None, columns: list[str],
                 fmt: SourceFormat, report: ValidationReport) -> TotalRow:
    by_name = dict(zip(columns, cells))
    label = next((c for c in cells if c), "")
    match = _TOTAL_LABEL_NUMBER.search(label)

    def safe(raw: str, decimals: int) -> int | None:
        try:
            return parse_amount_to_units(raw, decimals=decimals, decimal_sep=fmt.decimal_sep,
                                         thousands_sep=fmt.thousands_sep)
        except AmountParseError:
            report.warning("TOTAL_NO_INTERPRETABLE", f"Valor de la fila de total no interpretable: {raw!r}")
            return None

    cantidad_raw = by_name.get("cantidad", "")
    return TotalRow(
        line=line_no or 0,
        label=label,
        label_number=int(match.group(1)) if match else None,
        cantidad=safe(cantidad_raw, 0) if cantidad_raw != label else None,
        debito_units=safe(by_name.get("monto_debito", ""), fmt.amount_decimals),
        credito_units=safe(by_name.get("monto_credito", ""), fmt.amount_decimals),
    )


def _check_control_totals(frame: pd.DataFrame, total: TotalRow | None, fmt: SourceFormat,
                          report: ValidationReport) -> None:
    if total is None or frame.empty:
        return
    scale = 10 ** fmt.amount_decimals
    for label, expected, column in (("Débito", total.debito_units, "_debito_units"),
                                    ("Crédito", total.credito_units, "_credito_units")):
        if expected is None:
            report.info("TOTAL_SIN_IMPORTE", f"La fila de total no trae {label}; no se valida.")
            continue
        actual = int(frame[column].sum())
        if actual == expected:
            report.info("CONTROL_OK", f"Total {label} cuadra con el detalle: {actual / scale:,.2f}")
        else:
            add = report.error if fmt.strict_control_totals else report.warning
            add("CONTROL_NO_CUADRA",
                f"Total {label} del archivo ({expected / scale:,.2f}) no cuadra con el detalle "
                f"({actual / scale:,.2f}). Posible archivo truncado o error de lectura.")

    n_rows = len(frame)
    qty_sum = int(frame["cantidad"].sum()) if frame["cantidad"].notna().any() else None
    if total.label_number is not None:
        if total.label_number == n_rows:
            meaning = "coincide con el número de registros"
        elif qty_sum is not None and total.label_number == qty_sum:
            meaning = "coincide con la suma de Cantidad"
        else:
            meaning = ("no coincide con registros ni con Cantidad; probablemente es el código "
                       "de moneda ISO 4217 (840 = USD). Confirmar con el área usuaria")
        report.info("ETIQUETA_TOTAL", f"Etiqueta {total.label!r}: {meaning}.",
                    detail=f"registros={n_rows}, suma_cantidad={qty_sum}")
    if total.cantidad is not None and qty_sum is not None and total.cantidad != qty_sum:
        report.warning("CONTROL_CANTIDAD", f"Cantidad del total ({total.cantidad}) distinta a la suma del detalle ({qty_sum}).")
