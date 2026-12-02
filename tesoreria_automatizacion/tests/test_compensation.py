import pandas as pd

from tesoreria.config import CompensationConfig
from tesoreria.rules.balances import add_saldo
from tesoreria.rules.compensation import (
    evaluate_candidate_keys,
    find_compensations,
    pair_attribute_agreement,
)

KEY = ("cantidad", "codigo_trans", "origen_trans", "evento")


def frame(rows):
    """rows: (linea, codigo, debito_centavos, credito_centavos)"""
    df = pd.DataFrame(rows, columns=["linea_origen", "codigo_trans", "_debito_units", "_credito_units"])
    df["_debito_units"] = df["_debito_units"].astype("Int64")
    df["_credito_units"] = df["_credito_units"].astype("Int64")
    df["cantidad"] = pd.array([1] * len(df), dtype="Int64")
    df["origen_trans"] = "POS"
    df["evento"] = "Transaccion"
    return add_saldo(df)


def test_simple_pair_is_removed():
    df = frame([(1, "A", 108088, 0), (2, "A", 0, 108088), (3, "A", 5000, 0)])
    result = find_compensations(df, CompensationConfig(KEY))
    assert sorted(result.compensated["linea_origen"]) == [1, 2]
    assert list(result.kept["linea_origen"]) == [3]
    assert result.stats["saldo_neto_eliminado_units"] == 0


def test_one_to_one_does_not_over_remove():
    # 2 cargos y 1 abono: solo se elimina un par.
    df = frame([(1, "A", 25000, 0), (2, "A", 25000, 0), (3, "A", 0, 25000)])
    result = find_compensations(df, CompensationConfig(KEY))
    assert sorted(result.compensated["linea_origen"]) == [1, 3]
    assert list(result.kept["linea_origen"]) == [2]
    assert result.stats["grupos_ambiguos"] == 1


def test_legacy_excel_over_removes():
    df = frame([(1, "A", 25000, 0), (2, "A", 25000, 0), (3, "A", 0, 25000)])
    result = find_compensations(df, CompensationConfig(KEY, strategy="legacy_excel"))
    assert len(result.compensated) == 3
    assert result.stats["saldo_neto_eliminado_units"] == 25000


def test_different_key_does_not_match():
    df = frame([(1, "A", 1000, 0), (2, "B", 0, 1000)])
    result = find_compensations(df, CompensationConfig(KEY))
    assert result.compensated.empty
    # Con llave solo-importe sí se emparejan.
    weak = find_compensations(df, CompensationConfig(()))
    assert len(weak.compensated) == 2


def test_zero_balance_rows_are_kept():
    df = frame([(1, "A", 0, 0), (2, "A", 500, 500)])
    result = find_compensations(df, CompensationConfig(KEY))
    assert result.compensated.empty
    assert result.stats["filas_saldo_cero"] == 2


def test_candidate_key_evaluation_and_agreement():
    df = frame([(1, "A", 1000, 0), (2, "B", 0, 1000), (3, "C", 700, 0), (4, "C", 0, 700)])
    table = evaluate_candidate_keys(df, {"debil": (), "fuerte": ("codigo_trans",)})
    assert table.set_index("llave").loc["debil", "pares_1a1"] == 2
    assert table.set_index("llave").loc["fuerte", "pares_1a1"] == 1
    weak = find_compensations(df, CompensationConfig(()))
    agreement = pair_attribute_agreement(weak, ["codigo_trans", "origen_trans"]).set_index("columna")
    assert agreement.loc["origen_trans", "porcentaje"] == 100.0
    assert agreement.loc["codigo_trans", "porcentaje"] == 50.0
