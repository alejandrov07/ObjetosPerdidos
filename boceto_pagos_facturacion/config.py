"""
Configuración del proceso Pagos y Facturación.

Aquí se cambian los parámetros del proceso sin tocar el resto del código.
"""
from pathlib import Path

# --- Carpetas y archivo de entrada -------------------------------------------
CARPETA_PROYECTO = Path(__file__).parent
CARPETA_ENTRADA = CARPETA_PROYECTO / "data" / "entrada"
CARPETA_SALIDA = CARPETA_PROYECTO / "data" / "salida"

ARCHIVO_ENTRADA = CARPETA_ENTRADA / "P4CMSBD131R2.csv"

# --- Columnas del reporte (tal como vienen en el archivo) --------------------
COLUMNAS_ESPERADAS = [
    "Cuenta Operativa", "Cuenta Contable", "Centro de costo", "Cantidad",
    "Monto Débito", "Monto Crédito", "Código Trans", "Origen Trans",
    "Evento", "Journal ID",
]
COLUMNAS_NUMERICAS = ["Cantidad", "Monto Débito", "Monto Crédito"]

# --- Reglas de negocio -------------------------------------------------------
# Regla 2: solo se conservan estos eventos
EVENTOS_A_CONSERVAR = ["Transaccion"]

# Regla 3: estos eventos se excluyen
EVENTOS_A_EXCLUIR = ["Distribucion de Pago"]

# Regla 5: columnas que deben coincidir (además del importe) para considerar
# que un cargo y un abono se compensan.
# PENDIENTE: confirmar con Tesorería cuál es la llave correcta.
LLAVE_COMPENSACION = ["Cantidad", "Código Trans", "Origen Trans", "Evento"]
