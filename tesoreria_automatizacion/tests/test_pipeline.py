import openpyxl
import pandas as pd

from tesoreria.config import CompensationConfig, PagosFacturacionConfig
from tesoreria.pipelines.pagos_facturacion import run, to_presentation
from tesoreria.quality.reconciliation import compare_multisets


def test_end_to_end(sample_report_path, tmp_path):
    result = run(sample_report_path, output_dir=tmp_path)

    # Distribucion de Pago (J006) y Ajuste (J008) excluidos; "Transacción" con acento sí entra.
    assert sorted(result.excluidos["journal_id"]) == ["J006", "J008"]
    # J001/J002 y J003/J005 se compensan; J004 queda (2 cargos vs 1 abono).
    assert sorted(result.compensados["journal_id"]) == ["J001", "J002", "J003", "J005"]
    assert sorted(result.resultado["journal_id"]) == ["J004", "J007"]
    assert result.resultado["saldo"].sum() == 325.50

    codes = {i.code for i in result.validation.issues}
    assert "CONSERVACION_OK" in codes
    assert not result.validation.has_errors

    workbook = openpyxl.load_workbook(result.output_path)
    assert workbook.sheetnames == ["Resultado", "Compensados", "Excluidos", "Resumen", "Validaciones", "Metadatos"]
    assert workbook["Resultado"]["H1"].value == "Código Trans"
    assert workbook["Resultado"]["H2"].value == "0102"


def test_legacy_mode_reproduces_excel(sample_report_path, tmp_path):
    config = PagosFacturacionConfig(compensation=CompensationConfig(strategy="legacy_excel"))
    result = run(sample_report_path, config, write_output=False)
    assert sorted(result.resultado["journal_id"]) == ["J007"]


def test_reconciliation_detects_difference(sample_report_path):
    python = run(sample_report_path, write_output=False).resultado
    manual = pd.DataFrame({"codigo_trans": ["0301"], "evento": ["Transaccion"], "saldo": [75.50]})
    diff = compare_multisets(python, manual, ["codigo_trans", "evento"])
    assert list(diff["estado"]) == ["solo_en_python"]
    assert list(diff["codigo_trans"]) == ["0102"]
    assert to_presentation(python).columns[0] == "Línea Origen"
