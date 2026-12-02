import pytest

from conftest import SAMPLE_REPORT, write_sample
from tesoreria.common.validation import DataValidationError
from tesoreria.sources.p4cmsbd131r2 import read_report


def codes(report):
    return {issue.code for issue in report.validation.issues}


def test_reads_detail_without_total(sample_report_path):
    parsed = read_report(sample_report_path)
    assert len(parsed.data) == 8
    assert parsed.metadata.header_line == 8
    assert parsed.metadata.delimiter == ","
    assert parsed.metadata.encoding == "cp1252"
    assert not parsed.validation.has_errors
    assert "FILA_TOTAL_EXCLUIDA" in codes(parsed)


def test_metadata_and_types(sample_report_path):
    parsed = read_report(sample_report_path)
    assert parsed.metadata.get("fecha de cierre") == "2026-11-30"
    assert parsed.metadata.get("Moneda") == "USD"
    assert "Proyecto EVO" in parsed.metadata.title_lines
    first = parsed.data.iloc[0]
    assert first["codigo_trans"] == "0101"          # ceros a la izquierda conservados
    assert first["_debito_units"] == 108088
    assert first["monto_debito"] == pytest.approx(1080.88)
    assert parsed.data["evento"].iloc[6] == "Transacción"


def test_total_row_and_control_totals(sample_report_path):
    parsed = read_report(sample_report_path)
    assert parsed.total.label == "Total (840)"
    assert parsed.total.label_number == 840
    assert parsed.total.debito_units == 215638
    assert "CONTROL_OK" in codes(parsed)
    assert "CONTROL_NO_CUADRA" not in codes(parsed)


def test_control_totals_detect_truncation(tmp_path):
    truncated = SAMPLE_REPORT.replace("1005,410104,CC04,1,0.00,30.00,0401,POS,Ajuste,J008,\n", "")
    parsed = read_report(write_sample(tmp_path, truncated))
    assert "CONTROL_NO_CUADRA" in codes(parsed)
    assert parsed.validation.has_errors


def test_header_found_with_other_delimiter_and_no_fixed_lines(tmp_path):
    content = "\n\nTítulo extra;\n" + SAMPLE_REPORT.replace(",", ";").replace('"1;080.88"', "1080.88") \
        .replace('"2;156.38"', "2156.38").replace('"1;360.88"', "1360.88")
    parsed = read_report(write_sample(tmp_path, content, encoding="utf-8"))
    assert parsed.metadata.delimiter == ";"
    assert len(parsed.data) == 8


def test_malformed_row_is_reported(tmp_path):
    bad = SAMPLE_REPORT.replace('"1,080.88",0.00,0101', "1,080.88,0.00,0101", 1)
    parsed = read_report(write_sample(tmp_path, bad))
    assert "FILAS_MAL_FORMADAS" in codes(parsed)


def test_missing_header_raises(tmp_path):
    with pytest.raises(DataValidationError):
        read_report(write_sample(tmp_path, "sin encabezado\n1,2,3\n"))
