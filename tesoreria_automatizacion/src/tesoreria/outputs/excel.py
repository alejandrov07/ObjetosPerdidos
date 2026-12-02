"""Escritura del libro Excel de salida (reemplaza Copiar / Pegar).

Cada ejecución genera un archivo nuevo con fecha y hora; nunca se sobrescribe
un resultado anterior, para conservar evidencia de cada corrida.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from tesoreria.config import AMOUNT_OUTPUT_LABELS

_HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
_HEADER_FONT = Font(bold=True, color="FFFFFF")
_AMOUNT_FORMAT = "#,##0.00"
_MAX_WIDTH = 60


def write_workbook(path: str | Path, sheets: dict[str, pd.DataFrame],
                   amount_columns: tuple[str, ...] = AMOUNT_OUTPUT_LABELS) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            sheet_name = name[:31]  # límite de Excel
            frame.to_excel(writer, sheet_name=sheet_name, index=False)
            _format_sheet(writer.sheets[sheet_name], frame, amount_columns)
    return path


def _format_sheet(sheet: Worksheet, frame: pd.DataFrame, amount_columns: tuple[str, ...]) -> None:
    for cell in sheet[1]:
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
    sheet.freeze_panes = "A2"
    if len(frame.columns):
        sheet.auto_filter.ref = sheet.dimensions

    for position, column in enumerate(frame.columns, start=1):
        letter = get_column_letter(position)
        values = frame[column].head(500).map(lambda v: "" if pd.isna(v) else str(v))
        width = max([len(str(column))] + [len(v) for v in values]) + 2
        sheet.column_dimensions[letter].width = min(width, _MAX_WIDTH)
        if column in amount_columns:
            for row in range(2, len(frame) + 2):
                sheet[f"{letter}{row}"].number_format = _AMOUNT_FORMAT
