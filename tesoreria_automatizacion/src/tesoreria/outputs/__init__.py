"""Salidas del proceso (Excel hoy; mañana CSV, Parquet o S3 sin tocar las reglas)."""
from tesoreria.outputs.excel import write_workbook

__all__ = ["write_workbook"]
