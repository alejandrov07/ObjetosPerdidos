"""Configuración central del proyecto de automatización de Tesorería.

Regla de diseño: toda decisión de negocio parametrizable vive aquí y NO dentro
de la lógica. Cambiar una regla (por ejemplo la llave de compensación o los
eventos permitidos) no debe requerir modificar los módulos de reglas.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# src/tesoreria/config.py -> parents[2] = raíz del proyecto
PROJECT_ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ProjectPaths:
    """Rutas estándar del proyecto. Se derivan de una sola raíz."""

    root: Path = PROJECT_ROOT

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def input(self) -> Path:
        return self.data / "input"

    @property
    def reference(self) -> Path:
        """Catálogos maestros (Tipo Operación, DATA MAESTRA, KPI Maestro...)."""
        return self.data / "reference"

    @property
    def output(self) -> Path:
        return self.data / "output"

    def ensure(self) -> "ProjectPaths":
        for folder in (self.input, self.reference, self.output):
            folder.mkdir(parents=True, exist_ok=True)
        return self


# ---------------------------------------------------------------------------
# Formato de la fuente P4CMSBD131R2
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SourceFormat:
    """Cómo leer físicamente el reporte. No contiene reglas de negocio."""

    # Se prueban en orden. utf-8-sig primero; cp1252 es lo típico en exports Windows.
    encodings: tuple[str, ...] = ("utf-8-sig", "cp1252", "latin-1")
    # Delimitadores candidatos. El real se detecta en la fila de encabezado.
    delimiters: tuple[str, ...] = (",", ";", "|", "\t")
    decimal_sep: str = "."
    thousands_sep: str = ","
    amount_decimals: int = 2
    # Columnas que deben aparecer juntas para reconocer la fila de encabezado.
    header_anchors: tuple[str, ...] = ("Cuenta Operativa", "Journal ID")
    # Primera celda no vacía de la fila de total (comparación normalizada).
    total_row_prefix: str = "Total"
    # Si la fila de total trae importes y no cuadran con el detalle: error (True) o advertencia.
    strict_control_totals: bool = True


# Encabezado original -> nombre canónico interno (snake_case, sin acentos).
# La comparación con el archivo se hace normalizada (sin acentos, sin mayúsculas).
P4CMSBD131R2_COLUMNS: dict[str, str] = {
    "Cuenta Operativa": "cuenta_operativa",
    "Cuenta Contable": "cuenta_contable",
    "Centro de costo": "centro_costo",
    "Cantidad": "cantidad",
    "Monto Débito": "monto_debito",
    "Monto Crédito": "monto_credito",
    "Código Trans": "codigo_trans",
    "Origen Trans": "origen_trans",
    "Evento": "evento",
    "Journal ID": "journal_id",
}

# Nombres de negocio para los archivos de salida.
OUTPUT_COLUMN_LABELS: dict[str, str] = {
    "linea_origen": "Línea Origen",
    **{canonical: original for original, canonical in P4CMSBD131R2_COLUMNS.items()},
    "saldo": "Saldo",
    "motivo_exclusion": "Motivo Exclusión",
    "par_compensacion": "Par Compensación",
    "tipo_operacion": "Tipo Operación",
    "tipo_facturacion": "Tipo Facturación",
}

AMOUNT_OUTPUT_LABELS: tuple[str, ...] = ("Monto Débito", "Monto Crédito", "Saldo")


# ---------------------------------------------------------------------------
# Reglas de negocio de Pagos y Facturación
# ---------------------------------------------------------------------------
COMPENSATION_STRATEGIES = ("one_to_one", "legacy_excel")


@dataclass(frozen=True)
class CompensationConfig:
    """Regla 5: eliminación de movimientos compensatorios.

    key_columns:
        Atributos que deben coincidir entre el cargo y el abono, además del
        importe absoluto (que siempre forma parte de la llave).
        PENDIENTE DE VALIDACIÓN FUNCIONAL. Ver notebook 20.
    strategy:
        "one_to_one"   -> cada cargo se empareja con un solo abono (recomendado).
        "legacy_excel" -> replica el VLOOKUP + filtro #N/A: elimina cualquier
                          fila que tenga al menos una contraparte. Solo para
                          conciliar contra el proceso manual.
    absolute_value_columns:
        Columnas de la llave que se comparan en valor absoluto (por ejemplo
        "cantidad" si el reverso viene con cantidad negativa).
    """

    key_columns: tuple[str, ...] = ("cantidad", "codigo_trans", "origen_trans", "evento")
    strategy: str = "one_to_one"
    absolute_value_columns: tuple[str, ...] = ()
    enabled: bool = True

    def __post_init__(self) -> None:
        if self.strategy not in COMPENSATION_STRATEGIES:
            raise ValueError(
                f"Estrategia de compensación desconocida: {self.strategy!r}. "
                f"Opciones: {COMPENSATION_STRATEGIES}"
            )


@dataclass(frozen=True)
class PagosFacturacionConfig:
    """Parámetros del proceso Pagos y Facturación."""

    source: SourceFormat = field(default_factory=SourceFormat)
    # Regla 2: solo se conservan estos eventos (vacío = todos).
    eventos_incluidos: tuple[str, ...] = ("Transaccion",)
    # Regla 3: se excluyen estos eventos (redundante si Regla 2 está activa; se conserva
    # como salvaguarda explícita y se reporta la redundancia en validaciones).
    eventos_excluidos: tuple[str, ...] = ("Distribucion de Pago",)
    compensation: CompensationConfig = field(default_factory=CompensationConfig)
    # False = primero filtra eventos y luego compensa (diseño recomendado).
    # True  = compensa sobre todo el archivo y luego filtra (orden del Excel manual).
    # Ambos órdenes son equivalentes solo si "evento" forma parte de la llave.
    compensate_before_event_filter: bool = False
    # Detener el proceso si la lectura produce errores (recomendado en producción).
    stop_on_errors: bool = True
    output_prefix: str = "pagos_facturacion"


# Llaves candidatas para el análisis de compensación (notebook 20).
# Van de más débil (solo importe) a más fuerte (misma cuenta y mismo journal).
CANDIDATE_COMPENSATION_KEYS: dict[str, tuple[str, ...]] = {
    "K0_solo_importe": (),
    "K1_evento": ("evento",),
    "K2_hipotesis_tesoreria": ("cantidad", "codigo_trans", "origen_trans", "evento"),
    "K3_hipotesis_mas_cuenta_operativa": (
        "cuenta_operativa", "cantidad", "codigo_trans", "origen_trans", "evento",
    ),
    "K4_cuenta_contable_y_centro": (
        "cuenta_operativa", "cuenta_contable", "centro_costo",
        "codigo_trans", "origen_trans", "evento",
    ),
    "K5_mismo_journal": ("journal_id", "cuenta_operativa", "codigo_trans", "evento"),
}
