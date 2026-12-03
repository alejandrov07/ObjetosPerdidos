"""
Pasos del proceso Pagos y Facturación.

Cada función reemplaza un paso del proceso manual en Excel.
"""
from datetime import datetime
from io import StringIO

import pandas as pd

import config


# -----------------------------------------------------------------------------
# Paso 1: leer el reporte (reemplaza "Text To Columns")
# -----------------------------------------------------------------------------
def reparar_texto(texto):
    """Corrige acentos dañados por codificación: 'Monto DÃ©bito' -> 'Monto Débito'.

    Pasa cuando un texto guardado en UTF-8 se lee como Latin-1: cada letra con
    acento se convierte en dos caracteres raros. Aquí se deshace esa confusión.
    Si el texto ya está bien, se devuelve sin cambios.
    """
    for codificacion in ("cp1252", "latin-1"):
        try:
            return texto.encode(codificacion).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
    return texto


def leer_reporte(ruta):
    """Lee el CSV ignorando los metadatos del inicio y la fila de Total del final."""

    # Leer el archivo como texto. Se prueba primero UTF-8 y, si falla, Latin-1
    # (la codificación típica de archivos exportados desde Windows).
    try:
        lineas = ruta.read_text(encoding="utf-8-sig").splitlines()
    except UnicodeDecodeError:
        lineas = ruta.read_text(encoding="latin-1").splitlines()

    # Buscar en qué línea empieza la tabla: la que contiene los encabezados.
    # Así no dependemos de un número de línea fijo.
    inicio_tabla = None
    for numero, linea in enumerate(lineas):
        if "Cuenta Operativa" in linea and "Journal ID" in linea:
            inicio_tabla = numero
            break
    if inicio_tabla is None:
        raise ValueError("No se encontró la fila de encabezados en el archivo.")

    # Detectar si el separador es coma o punto y coma.
    encabezado = lineas[inicio_tabla]
    separador = ";" if encabezado.count(";") > encabezado.count(",") else ","

    # Pasar a pandas solo el texto desde el encabezado hacia abajo.
    # dtype=str: todo se lee como texto para no perder ceros a la izquierda (ej. "0101").
    texto_tabla = "\n".join(lineas[inicio_tabla:])
    df = pd.read_csv(StringIO(texto_tabla), sep=separador, dtype=str, keep_default_na=False)

    # Quitar la columna vacía que genera el delimitador extra al final de cada fila.
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]

    # Reparar acentos "glitcheados" y quitar espacios sobrantes en encabezados y celdas.
    df.columns = [reparar_texto(c).strip() for c in df.columns]
    df = df.apply(lambda columna: columna.map(reparar_texto).str.strip())

    # Usar los nombres oficiales de las columnas aunque el archivo los traiga
    # con o sin acento, o con otras mayúsculas ("Monto Debito" -> "Monto Débito").
    nombre_oficial = dict(zip(normalizar(config.COLUMNAS_ESPERADAS), config.COLUMNAS_ESPERADAS))
    df.columns = [nombre_oficial.get(n, c) for n, c in zip(normalizar(list(df.columns)), df.columns)]

    # Verificar que vengan todas las columnas esperadas.
    faltantes = [c for c in config.COLUMNAS_ESPERADAS if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas en el archivo: {faltantes}")

    # Regla 1: quitar la fila de Total y las filas vacías.
    primera_columna = df[df.columns[0]]
    df = df[~primera_columna.str.lower().str.startswith("total")]
    df = df[(df != "").any(axis=1)]

    # Convertir a número las columnas de importes y cantidad ("1,080.88" -> 1080.88).
    for columna in config.COLUMNAS_NUMERICAS:
        valores = pd.to_numeric(df[columna].str.replace(",", ""), errors="coerce")
        invalidos = valores.isna() & (df[columna] != "")
        if invalidos.any():
            raise ValueError(f"Hay valores no numéricos en '{columna}': "
                             f"{df.loc[invalidos, columna].head().tolist()}")
        df[columna] = valores.fillna(0)

    return df.reset_index(drop=True)


# -----------------------------------------------------------------------------
# Paso 2: calcular el saldo (Regla 4)
# -----------------------------------------------------------------------------
def calcular_saldo(df):
    """Saldo = Monto Débito - Monto Crédito."""
    df = df.copy()
    df["Saldo"] = (df["Monto Débito"] - df["Monto Crédito"]).round(2)
    return df


# -----------------------------------------------------------------------------
# Paso 3: filtrar por evento (Reglas 2 y 3, reemplaza "Filtrar Evento")
# -----------------------------------------------------------------------------
def normalizar(textos):
    """Quita acentos, espacios y mayúsculas: 'Transacción ' -> 'transaccion'."""
    return (pd.Series(textos, dtype=str)
            .str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii")
            .str.strip().str.lower())


def filtrar_eventos(df):
    """Devuelve (filas que se conservan, filas excluidas con su motivo)."""
    evento = normalizar(df["Evento"]).values
    conservar = normalizar(config.EVENTOS_A_CONSERVAR).tolist()
    excluir = normalizar(config.EVENTOS_A_EXCLUIR).tolist()

    se_queda = pd.Series(evento).isin(conservar) & ~pd.Series(evento).isin(excluir)
    se_queda.index = df.index

    excluidos = df[~se_queda].copy()
    excluidos["Motivo"] = "Evento no considerado: " + excluidos["Evento"]
    return df[se_queda].copy(), excluidos


# -----------------------------------------------------------------------------
# Paso 4: eliminar movimientos compensatorios (Regla 5, reemplaza VLOOKUP + #N/A)
# -----------------------------------------------------------------------------
def eliminar_compensaciones(df):
    """Empareja cada cargo con UN abono del mismo importe y la misma llave.

    Ejemplo: si hay 2 cargos de 250 y 1 abono de 250, se elimina un solo par
    y el otro cargo se conserva (el VLOOKUP de Excel eliminaba los tres).
    Devuelve (resultado, compensados).
    """
    df = df.copy()
    df["id_fila"] = range(len(df))
    # El importe se compara en centavos enteros para evitar errores de decimales.
    df["importe_centavos"] = (df["Saldo"].abs() * 100).round().astype(int)
    df["tipo"] = "cero"
    df.loc[df["Saldo"] > 0, "tipo"] = "cargo"
    df.loc[df["Saldo"] < 0, "tipo"] = "abono"

    # Numerar cargos y abonos dentro de cada grupo (misma llave + mismo importe).
    grupo = config.LLAVE_COMPENSACION + ["importe_centavos"]
    df["orden"] = df.groupby(grupo + ["tipo"]).cumcount()

    # El 1er cargo se empareja con el 1er abono, el 2do con el 2do, etc.
    cargos = df[df["tipo"] == "cargo"]
    abonos = df[df["tipo"] == "abono"]
    pares = cargos.merge(abonos, on=grupo + ["orden"], suffixes=("_cargo", "_abono"))
    pares["Par"] = range(1, len(pares) + 1)

    # Identificar qué filas quedaron emparejadas y con qué número de par.
    par_de_cada_fila = pd.concat([
        pares.set_index("id_fila_cargo")["Par"],
        pares.set_index("id_fila_abono")["Par"],
    ])
    emparejada = df["id_fila"].isin(par_de_cada_fila.index)

    compensados = df[emparejada].copy()
    compensados["Par"] = compensados["id_fila"].map(par_de_cada_fila)
    resultado = df[~emparejada]

    auxiliares = ["id_fila", "importe_centavos", "tipo", "orden"]
    return (resultado.drop(columns=auxiliares),
            compensados.drop(columns=auxiliares).sort_values("Par"))


# -----------------------------------------------------------------------------
# Paso 5: resumen y guardado (reemplaza "Copiar / Pegar")
# -----------------------------------------------------------------------------
def armar_resumen(leidos, excluidos, compensados, resultado):
    """Tabla con registros e importes de cada etapa, para cuadrar el proceso."""
    etapas = [
        ("Registros leídos", leidos),
        ("Excluidos por evento", excluidos),
        ("Eliminados por compensación", compensados),
        ("Resultado final", resultado),
    ]
    filas = []
    for nombre, tabla in etapas:
        filas.append({
            "Etapa": nombre,
            "Registros": len(tabla),
            "Monto Débito": round(tabla["Monto Débito"].sum(), 2),
            "Monto Crédito": round(tabla["Monto Crédito"].sum(), 2),
            "Saldo": round(tabla["Saldo"].sum(), 2),
        })
    return pd.DataFrame(filas)


def guardar_excel(hojas):
    """Guarda cada tabla en una hoja de un Excel nuevo (con fecha y hora en el nombre)."""
    config.CARPETA_SALIDA.mkdir(parents=True, exist_ok=True)
    nombre = f"pagos_facturacion_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    ruta = config.CARPETA_SALIDA / nombre
    with pd.ExcelWriter(ruta, engine="openpyxl") as excel:
        for nombre_hoja, tabla in hojas.items():
            tabla.to_excel(excel, sheet_name=nombre_hoja, index=False)
    return ruta


# -----------------------------------------------------------------------------
# Proceso completo
# -----------------------------------------------------------------------------
def ejecutar_proceso(ruta_entrada=None):
    """Ejecuta todos los pasos en orden y guarda el Excel de salida."""
    ruta_entrada = ruta_entrada or config.ARCHIVO_ENTRADA

    leidos = calcular_saldo(leer_reporte(ruta_entrada))
    transacciones, excluidos = filtrar_eventos(leidos)
    resultado, compensados = eliminar_compensaciones(transacciones)
    resumen = armar_resumen(leidos, excluidos, compensados, resultado)

    # Control: ninguna fila debe perderse entre etapas.
    if len(leidos) != len(excluidos) + len(compensados) + len(resultado):
        raise RuntimeError("El número de registros no cuadra entre etapas.")

    ruta_salida = guardar_excel({
        "Resultado": resultado,
        "Compensados": compensados,
        "Excluidos": excluidos,
        "Resumen": resumen,
    })
    print(f"Proceso terminado. Archivo generado: {ruta_salida}")
    return resultado, compensados, excluidos, resumen
