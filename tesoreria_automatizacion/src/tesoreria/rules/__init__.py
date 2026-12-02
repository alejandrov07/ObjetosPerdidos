"""Reglas de negocio. Funciones puras: reciben un DataFrame y devuelven DataFrames + hallazgos."""
from tesoreria.rules.balances import add_saldo, totals
from tesoreria.rules.compensation import (
    PAIR_COLUMN,
    CompensationResult,
    evaluate_candidate_keys,
    find_compensations,
    pair_attribute_agreement,
)
from tesoreria.rules.enrichment import CatalogLookup, Enricher
from tesoreria.rules.filters import EXCLUSION_REASON_COLUMN, StepResult, filter_events

__all__ = [
    "EXCLUSION_REASON_COLUMN",
    "PAIR_COLUMN",
    "CatalogLookup",
    "CompensationResult",
    "Enricher",
    "StepResult",
    "add_saldo",
    "evaluate_candidate_keys",
    "filter_events",
    "find_compensations",
    "pair_attribute_agreement",
    "totals",
]
