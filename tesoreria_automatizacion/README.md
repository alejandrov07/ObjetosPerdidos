# Automatización de Tesorería

Procesos de Tesorería en Python (pandas + openpyxl), diseñados para AWS SageMaker / Jupyter.
Primer proceso: **Pagos y Facturación** a partir del reporte `P4CMSBD131R2.csv`.

El diseño completo, la crítica a las reglas y los pendientes funcionales están en
[`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md).

## Inicio rápido (SageMaker)

```bash
cd tesoreria_automatizacion
pip install -r requirements.txt
pip install -e .            # opcional
python -m pytest -q tests   # opcional: valida la instalación
```

1. Copiar `P4CMSBD131R2.csv` a `data/input/`.
2. Abrir `notebooks/00_pagos_facturacion.ipynb` y ejecutar todas las celdas.
3. El resultado queda en `data/output/pagos_facturacion_<fecha>_<hora>.xlsx` con las hojas:
   Resultado, Compensados, Excluidos, Resumen, Validaciones y Metadatos.

## Desde código

```python
from tesoreria.pipelines import pagos_facturacion
result = pagos_facturacion.run("data/input/P4CMSBD131R2.csv")
result.resumen
```

## Dónde está cada cosa

| Necesito... | Archivo |
|---|---|
| Cambiar eventos, llave de compensación, estrategia | `src/tesoreria/config.py` |
| Ajustar cómo se lee el CSV | `src/tesoreria/sources/p4cmsbd131r2.py` |
| Modificar una regla de negocio | `src/tesoreria/rules/` |
| Cambiar el formato del Excel de salida | `src/tesoreria/outputs/excel.py` |
| Cambiar el orden del proceso | `src/tesoreria/pipelines/pagos_facturacion.py` |
| Ejecutar el proceso | `notebooks/00_pagos_facturacion.ipynb` |

## Estado de las reglas

| Regla | Estado |
|---|---|
| R1 a R4 | Implementadas |
| R5 Compensaciones | Implementada con llave **pendiente de validación** (notebook 20) |
| Tipo Operación / Tipo Facturación | Diseñadas, no implementadas |
