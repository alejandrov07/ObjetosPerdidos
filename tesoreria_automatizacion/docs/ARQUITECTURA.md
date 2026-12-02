# Automatización de Tesorería: Pagos y Facturación

Propuesta de arquitectura y diseño, construida desde cero a partir del problema de negocio.

---

## 0. Resumen ejecutivo

* El objetivo no es "Excel en Python", sino un **pipeline auditable**: cada fila leída termina en
  exactamente uno de tres destinos (Resultado, Excluidos o Compensados) con su motivo, y el sistema
  verifica que filas e importes se conserven.
* Las reglas de negocio viven en `config.py` (parámetros) y en `rules/` (lógica pura). Los notebooks
  solo ejecutan y muestran; no contienen lógica.
* La regla de compensación del Excel actual (VLOOKUP + filtrar #N/A) **elimina de más** cuando hay
  varios movimientos del mismo importe. Se propone un emparejamiento **uno a uno** y se conserva un
  modo `legacy_excel` solo para conciliar contra el proceso manual durante el paralelo.
* La llave de compensación, Tipo Operación y Tipo Facturación **no están listas para producción**:
  se dejan parametrizadas y con herramientas de análisis para cerrarlas con Tesorería.

---

## 1. Arquitectura del proyecto

### 1.1 Estructura de carpetas

```
tesoreria_automatizacion/
├── README.md                         Cómo instalar y ejecutar
├── pyproject.toml                    Paquete instalable (pip install -e .)
├── requirements.txt                  Dependencias de ejecución
├── docs/
│   └── ARQUITECTURA.md               Este documento
├── data/                             (no se versiona el contenido, solo la estructura)
│   ├── input/                        P4CMSBD131R2.csv y Excel manual para conciliar
│   ├── reference/                    Catálogos maestros (Tipo Operación, DATA MAESTRA...)
│   └── output/                       Resultados con fecha y hora
├── notebooks/
│   ├── 00_pagos_facturacion.ipynb            PRINCIPAL: ejecución del proceso
│   ├── 10_exploracion_fuente.ipynb           Apoyo: perfilado del archivo fuente
│   ├── 20_analisis_llave_compensacion.ipynb  Apoyo: decidir la llave de la Regla 5
│   └── 90_conciliacion_vs_excel_manual.ipynb Apoyo: paralelo contra el Excel manual
├── src/
│   └── tesoreria/
│       ├── __init__.py
│       ├── config.py                 Rutas, formato de fuente y reglas parametrizables
│       ├── common/                   Sin reglas de negocio
│       │   ├── text.py               normalize_text (acentos, mayúsculas, espacios)
│       │   ├── numbers.py            parse_amount_to_units (importes exactos en centavos)
│       │   ├── validation.py         ValidationReport, Severity, DataValidationError
│       │   └── logging_setup.py      configure_logging
│       ├── sources/
│       │   └── p4cmsbd131r2.py       Lector del reporte (reemplaza Text To Columns)
│       ├── rules/
│       │   ├── balances.py           Regla 4: Saldo
│       │   ├── filters.py            Reglas 2 y 3: Evento
│       │   ├── compensation.py       Regla 5: movimientos compensatorios
│       │   └── enrichment.py         Contrato para XLOOKUP (Tipo Operación, etc.)
│       ├── outputs/
│       │   └── excel.py              Libro de salida con formato
│       ├── quality/
│       │   └── reconciliation.py     Comparación contra el resultado manual
│       └── pipelines/
│           └── pagos_facturacion.py  Orquestación del proceso (run)
└── tests/                            Pruebas automatizadas con datos sintéticos
```

### 1.2 Módulos y responsabilidades

| Capa | Módulo | Responsabilidad | NO hace |
|---|---|---|---|
| Configuración | `config.py` | Parámetros, nombres de columnas, reglas configurables | Lógica |
| Común | `common/*` | Normalizar texto, convertir importes, registrar hallazgos | Conocer reglas de Tesorería |
| Fuentes | `sources/p4cmsbd131r2.py` | Archivo físico -> DataFrame tipado + metadatos + total | Filtrar o calcular negocio |
| Reglas | `rules/*` | Transformaciones de negocio puras (DataFrame -> DataFrame) | Leer o escribir archivos |
| Salidas | `outputs/excel.py` | Escribir el libro de resultados | Decidir qué se escribe |
| Calidad | `quality/reconciliation.py` | Conciliar contra el proceso manual | Modificar resultados |
| Orquestación | `pipelines/pagos_facturacion.py` | Orden de pasos, controles de conservación, armado de salida | Implementar reglas |
| Presentación | `notebooks/*.ipynb` | Parámetros, ejecución, revisión visual | Contener lógica |

### 1.3 Dependencias

Externas: `pandas`, `numpy` (incluido con pandas), `openpyxl`. Estándar: `pathlib`, `csv`, `decimal`,
`dataclasses`, `logging`, `unicodedata`. Pruebas: `pytest` (solo desarrollo).

Dirección permitida de dependencias internas (nunca al revés):

```
notebooks ──> pipelines ──> sources ──┐
                  │                   ├──> common, config
                  ├──> rules ─────────┤
                  ├──> outputs ───────┤
                  └──> quality ───────┘
```

Las reglas no importan lectores ni escritores: por eso pueden reutilizarse con otras fuentes.

---

## 2. Modelo de procesamiento

| # | Etapa | Paso manual equivalente | Implementación | Salida de auditoría |
|---|---|---|---|---|
| 1 | Ingreso | Abrir CSV | Decodificación (utf-8 / cp1252), localización del encabezado por columnas ancla, delimitador autodetectado | Hoja Metadatos |
| 2 | Validación estructural | (ninguno) | Columnas obligatorias, filas mal formadas, importes no numéricos, fila de total, totales de control | Hoja Validaciones |
| 3 | Tipado | Text To Columns | Códigos como texto (conserva ceros), importes en centavos enteros, Cantidad entera | |
| 4 | Regla 4 | Fórmula de saldo | `_saldo_units = débito - crédito` | Columna Saldo |
| 5 | Reglas 2 y 3 | Filtrar Evento | Comparación normalizada (Transacción = Transaccion) | Hoja Excluidos con motivo |
| 6 | Regla 5 | VLOOKUP + Filtrar #N/A | Emparejamiento uno a uno por llave + importe absoluto | Hoja Compensados con id de par |
| 7 | Enriquecimiento | XLOOKUP | `CatalogLookup` (pendiente de reglas) | Columnas nuevas |
| 8 | Control | (ninguno) | leído = resultado + excluidos + compensados (filas e importes) | Validaciones: CONSERVACION_OK |
| 9 | Salida | Copiar / Pegar | Libro Excel nuevo por corrida, nunca sobrescribe | Archivo en data/output |

Principios aplicados:

* **No se pierde ninguna fila en silencio.** Lo que no está en el resultado está en Excluidos o Compensados.
* **Importes exactos.** Se trabaja en centavos enteros; en Excel 1080.88 - 1080.88 puede dar 1.1E-13.
* **Sin números de línea fijos.** El encabezado se encuentra por contenido; el total por patrón `^total\b`.
* **Falla temprano y explica.** Errores de lectura detienen el proceso (`stop_on_errors=True`) mostrando líneas afectadas.
* **Totales de control.** Si la fila de total trae importes y no cuadran con el detalle, el archivo
  probablemente está truncado o mal leído y el proceso se detiene.

---

## 3. Riesgos y madurez de las reglas

### 3.1 Clasificación

| Regla | Estado | Comentario |
|---|---|---|
| R1 Excluir fila de total | **Lista** | Además se usa como control de integridad (ver 3.2, punto 7). |
| R2 Solo Evento = Transaccion | **Lista** | Comparación sin acentos ni mayúsculas. Eventos desconocidos se reportan. |
| R3 Excluir Distribucion de Pago | **Lista, pero redundante** | Con R2 activa, R3 nunca cambia el resultado. Se mantiene como salvaguarda y se reporta. |
| R4 Saldo = Débito - Crédito | **Lista** | Riesgo menor: filas con débito y crédito a la vez, o importes negativos (se reportan). |
| R5 Compensaciones | **Implementada con supuestos; requiere levantamiento** | Llave no confirmada; método Excel elimina de más. |
| Tipo Operación | **Requiere levantamiento** | Solo diseño (`CatalogLookup`). |
| Tipo Facturación | **Requiere levantamiento** | Solo diseño. |

### 3.2 Crítica a las reglas actuales y ambigüedades

1. **El VLOOKUP elimina de más.** VLOOKUP responde "¿existe al menos una contraparte?". Con 2 cargos de
   250.00 y 1 abono de 250.00, el Excel elimina los 3 y pierde 250.00 reales. El modo `one_to_one`
   elimina 1 par y conserva el cargo sobrante. Se demuestra en `tests/test_compensation.py` y en el notebook 20.
2. **"Filtrar #N/A" es ambiguo.** Se asume que #N/A significa "no tiene contraparte" y que esas filas se
   conservan. Si el VLOOKUP buscaba otra cosa (por ejemplo un catálogo), la Regla 5 cambia por completo.
   **Confirmar con Tesorería qué columna busca el VLOOKUP y en qué rango.**
3. **El orden importa.** En Excel la compensación (VLOOKUP) ocurre **antes** del filtro de Evento. Si
   Evento no forma parte de la llave, un cargo "Transaccion" podría compensarse con un abono "Distribucion
   de Pago". El diseño filtra primero (más seguro); `compensate_before_event_filter=True` replica el Excel.
4. **La llave hipotética tiene debilidades concretas:**
   * **Sin Cuenta Operativa**, un cargo de un cliente puede anular el abono de otro cliente por el mismo
     importe. Contablemente es dudoso; probablemente debe incluirse.
   * **Cantidad**: si el reverso viene con cantidad negativa, la llave nunca empareja. Opción
     `absolute_value_columns=("cantidad",)`. Además, si el reporte es un *resumen* (su título lo sugiere),
     Cantidad podría ser el número de transacciones agregadas en la fila, no una cantidad del movimiento.
   * **Código Trans**: muchos sistemas usan un código distinto para el reverso (compra vs reverso de
     compra). Si es así, incluirlo en la llave impide detectar los reversos reales.
   * **Journal ID**: si cargo y abono comparten Journal ID, sería la llave más fuerte y exacta; si no lo
     comparten, debe quedar fuera. El notebook 20 lo mide (`pair_attribute_agreement`).
5. **Grupos ambiguos.** Aun con uno a uno, si hay 3 cargos y 2 abonos iguales, cuáles se eliminan es
   arbitrario (se usa orden de línea). El total es correcto pero el detalle no es único: se reporta
   `COMPENSACION_AMBIGUA`. Si Tesorería necesita el detalle exacto, la llave es insuficiente.
6. **¿Debe eliminarse siempre un par compensado?** Ocultar reversos puede ocultar errores operativos
   recurrentes. El diseño no los descarta: quedan en la hoja Compensados con su identificador de par.
7. **"Total (840)".** 840 es el código ISO 4217 de USD. Puede ser la moneda y no un conteo. El lector
   lo compara contra número de registros y suma de Cantidad e informa qué coincide.
8. **Acentos y mayúsculas.** "Transacción" y "Transaccion" deben considerarse iguales; en Excel depende
   de cómo se escribió el filtro.
9. **Text To Columns destruye ceros a la izquierda.** Código Trans "0101" pasa a 101 en Excel. Si el
   catálogo de Tipo Operación tiene "0101", el XLOOKUP actual podría estar fallando sin que se note.
   `CatalogLookup(strip_leading_zeros=True)` permite cruzar ambos mundos durante la transición.
10. **Tipo Facturación con valor 0.** Mezclar 0 con textos sugiere que el 0 es el resultado de un
    IFERROR/#N/A. Se recomienda una categoría explícita ("Sin clasificación") en lugar de 0.
11. **Filas con débito y crédito simultáneos o importes negativos.** No están contempladas por las reglas;
    se reportan para que negocio decida.

### 3.3 Riesgos técnicos y mitigación

| Riesgo | Mitigación |
|---|---|
| Cambio de layout del reporte | Encabezado por anclas, columnas mapeadas por nombre, error explícito si falta alguna |
| Importes con separador de miles sin comillas | Se detecta como fila mal formada (número de columnas) |
| Archivo truncado | Totales de control contra la fila de total |
| Codificación | Prueba utf-8-sig, cp1252, latin-1 en ese orden |
| Diferencias de versión de pandas | Probado con pandas 2.2 y 3.0 |
| Regla cambia sin control | Las reglas son parámetros en `config.py`; cambios versionados en git |

### 3.4 Preguntas para el levantamiento funcional

1. ¿Qué busca exactamente el VLOOKUP (columna llave, rango) y qué significa #N/A para ustedes?
2. ¿Un reverso conserva Código Trans, Cuenta Operativa y Journal ID del cargo original?
3. ¿El abono de un reverso trae Cantidad positiva o negativa?
4. Si hay 2 cargos y 1 abono iguales, ¿cuántas filas deben quedar? (Respuesta contable: 1.)
5. ¿Puede compensarse un cargo con un abono de otra cuenta operativa?
6. ¿Qué significa el 840 en "Total (840)"?
7. ¿De dónde sale la tabla del XLOOKUP de Tipo Operación, quién la mantiene y qué pasa si falta un código?
8. ¿Qué regla asigna Tipo Facturación y por qué existe el valor 0?

---

## 4. Propuesta técnica de implementación

### 4.1 Funciones y clases principales

| Módulo | Elemento | Tipo | Propósito |
|---|---|---|---|
| `config.py` | `ProjectPaths` | dataclass | Rutas input/reference/output desde una sola raíz |
| | `SourceFormat` | dataclass | Codificaciones, delimitadores, separadores, anclas |
| | `CompensationConfig` | dataclass | Llave, estrategia, columnas en valor absoluto |
| | `PagosFacturacionConfig` | dataclass | Todos los parámetros del proceso |
| | `CANDIDATE_COMPENSATION_KEYS` | dict | Llaves a evaluar en el notebook 20 |
| `common/numbers.py` | `parse_amount_to_units` | función | Texto -> entero en centavos, estricto |
| `common/text.py` | `normalize_text` | función | Comparación sin acentos/mayúsculas |
| `common/validation.py` | `ValidationReport` | clase | Bitácora INFO/WARNING/ERROR exportable |
| `sources/p4cmsbd131r2.py` | `read_report` | función | Lector completo |
| | `ParsedReport`, `ReportMetadata`, `TotalRow` | dataclasses | Resultado de la lectura |
| `rules/balances.py` | `add_saldo`, `totals` | funciones | Regla 4 y totales de control |
| `rules/filters.py` | `filter_events` -> `StepResult` | función | Reglas 2 y 3 con motivo |
| `rules/compensation.py` | `find_compensations` -> `CompensationResult` | función | Regla 5 |
| | `evaluate_candidate_keys`, `pair_attribute_agreement` | funciones | Análisis de llave |
| `rules/enrichment.py` | `Enricher` (Protocol), `CatalogLookup` | contrato y clase | XLOOKUP controlado |
| `outputs/excel.py` | `write_workbook` | función | Libro con formato |
| `quality/reconciliation.py` | `compare_multisets` | función | Paralelo contra Excel manual |
| `pipelines/pagos_facturacion.py` | `run` -> `PipelineResult` | función | Proceso completo |

Se usan clases solo donde aportan: configuración inmutable (dataclasses frozen), resultados con
varias partes y el contrato `Enricher`. Las reglas son funciones puras: fáciles de probar y combinar.

### 4.2 Flujo principal (`pipelines/pagos_facturacion.run`)

```
read_report(path)                    -> ParsedReport (data, metadata, total, validaciones)
  └─ stop_on_errors -> DataValidationError con el detalle
add_saldo(data)
filter_events(data, incluidos, excluidos)        -> kept / removed(motivo)
find_compensations(kept, CompensationConfig)     -> kept / compensated(par_id) / groups
for enricher in enrichers: enricher.apply(...)   (vacío por ahora)
_check_conservation(...)                         -> CONSERVACION_OK / CONSERVACION_FALLIDA
write_workbook(Resultado, Compensados, Excluidos, Resumen, Validaciones, Metadatos)
```

### 4.3 Algoritmo de compensación uno a uno

1. Excluir de la búsqueda las filas con saldo 0 (se conservan).
2. Llave = columnas configuradas normalizadas + importe absoluto en centavos.
3. Dentro de cada llave, numerar cargos y abonos por orden de línea (`cumcount`).
4. Unir cargo n con abono n (`merge` sobre llave + número). Cada unión es un par `P000001`.
5. Por construcción, lo eliminado suma exactamente 0.

Complejidad lineal (agrupaciones y un merge), adecuada para cientos de miles de filas.

---

## 5. Diseño de notebooks

| Notebook | Rol | Cuándo se usa |
|---|---|---|
| `00_pagos_facturacion.ipynb` | **Principal** | Cada corrida del proceso. Parámetros, ejecución, controles, resultado |
| `10_exploracion_fuente.ipynb` | Apoyo | Archivo nuevo, cambio de layout, errores de lectura |
| `20_analisis_llave_compensacion.ipynb` | Apoyo | Levantamiento de la Regla 5; documentar la decisión |
| `90_conciliacion_vs_excel_manual.ipynb` | Apoyo | Etapa de paralelo; criterio de salida a producción |

Convención de numeración: `0x` ejecución, `1x` exploración, `2x` análisis de reglas, `9x` calidad.
Futuros procesos siguen el patrón (`01_presupuestos.ipynb`, `21_analisis_tipo_operacion.ipynb`...).
Regla: si una celda de notebook se copia a otro notebook, ese código pertenece a `src/`.

---

## 6. Diseño para crecimiento futuro

| Necesidad futura | Dónde encaja | Qué se agrega |
|---|---|---|
| **Tipo Operación** | `rules/enrichment.py` | Catálogo en `data/reference/`, instancia de `CatalogLookup` por Código Trans, pasarlo en `enrichers=[...]` |
| **Tipo Facturación** | `rules/` (nuevo módulo `classification.py` si la regla es condicional) | Función pura `asignar_tipo_facturacion(df)` que cumpla el contrato `Enricher` |
| **DATA MAESTRA** | `sources/data_maestra.py` + `data/reference/` | Lector con validación de unicidad; se consume con `CatalogLookup` |
| **KPI Maestro** | `pipelines/kpi_maestro.py` | Nuevo pipeline que consume salidas de otros pipelines (no re-lee el CSV) |
| **Presupuestos** | `sources/presupuesto.py` + `pipelines/presupuestos.py` | Reutiliza `common`, `outputs`, `quality` |
| **Otros procesos de Tesorería** | Un módulo por fuente en `sources/`, uno por proceso en `pipelines/` | Las reglas genéricas (saldo, compensación, lookup) se reutilizan |

Evolución técnica sugerida, en orden:

1. **Ahora:** paquete local + notebooks en SageMaker; pruebas con `pytest`.
2. **Paralelo:** notebook 90 en cada corrida hasta acumular corridas sin diferencias.
3. **Producción:** ejecutar `run()` desde un script o SageMaker Processing Job programado; entradas y
   salidas en S3 (solo cambia `ProjectPaths` y `outputs/`).
4. **Escala:** si el volumen crece mucho, los resultados intermedios pueden guardarse en Parquet y las
   reglas no cambian porque reciben y devuelven DataFrames.
5. **Gobierno:** catálogos versionados con fecha de vigencia; parámetros de negocio en YAML/JSON si
   usuarios no técnicos deben editarlos (hoy en `config.py` para no agregar dependencias).

---

## 7. Uso en AWS SageMaker

```bash
cd tesoreria_automatizacion
pip install -r requirements.txt
pip install -e .            # opcional: permite "import tesoreria" desde cualquier notebook
python -m pytest -q tests   # opcional: valida la instalación
```

1. Copiar `P4CMSBD131R2.csv` a `data/input/`.
2. Abrir `notebooks/00_pagos_facturacion.ipynb` y ejecutar todo.
3. Revisar Resumen y Validaciones; el Excel queda en `data/output/`.
