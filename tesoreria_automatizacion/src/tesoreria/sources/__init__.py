"""Lectores de fuentes. Un módulo por reporte operativo; cada uno entrega un DataFrame tipado."""
from tesoreria.sources.p4cmsbd131r2 import ParsedReport, ReportMetadata, TotalRow, read_report

__all__ = ["ParsedReport", "ReportMetadata", "TotalRow", "read_report"]
