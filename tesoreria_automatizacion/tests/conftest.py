"""Fixtures compartidas. El archivo de ejemplo es SINTÉTICO: no contiene datos reales."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

SAMPLE_REPORT = """Proyecto EVO,
Resumen Contable por Cuentas,
Fecha de Cierre:,2026-11-30,
Entidad:,001,
Fecha de Proceso:,2026-12-01,
Moneda:,USD,
,
Cuenta Operativa,Cuenta Contable,Centro de costo,Cantidad,Monto Débito,Monto Crédito,Código Trans,Origen Trans,Evento,Journal ID,
1001,410101,CC01,1,"1,080.88",0.00,0101,POS,Transaccion,J001,
1001,410101,CC01,1,0.00,"1,080.88",0101,POS,Transaccion,J002,
1002,410101,CC01,1,250.00,0.00,0102,ATM,Transaccion,J003,
1002,410101,CC01,1,250.00,0.00,0102,ATM,Transaccion,J004,
1002,410101,CC01,1,0.00,250.00,0102,ATM,Transaccion,J005,
1003,410102,CC02,1,500.00,0.00,0201,PAG,Distribucion de Pago,J006,
1004,410103,CC03,2,75.50,0.00,0301,POS,Transacción,J007,
1005,410104,CC04,1,0.00,30.00,0401,POS,Ajuste,J008,
Total (840),,,9,"2,156.38","1,360.88",,,,,
"""


def write_sample(folder: Path, content: str = SAMPLE_REPORT, encoding: str = "cp1252") -> Path:
    path = folder / "P4CMSBD131R2.csv"
    path.write_bytes(content.encode(encoding))
    return path


@pytest.fixture
def sample_report_path(tmp_path: Path) -> Path:
    return write_sample(tmp_path)
