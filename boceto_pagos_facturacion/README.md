# Boceto: Pagos y Facturación

Primera versión de la automatización del proceso manual en Excel.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `config.py` | Parámetros: rutas, columnas, eventos y llave de compensación |
| `procesos.py` | Los pasos del proceso, una función por paso |
| `pagos_facturacion.ipynb` | Notebook para ejecutar y revisar resultados |

## Cómo usarlo en SageMaker

1. Copiar `P4CMSBD131R2.csv` a `data/entrada/`.
2. Abrir `pagos_facturacion.ipynb` y ejecutar todas las celdas.
3. El Excel queda en `data/salida/` con las hojas Resultado, Compensados, Excluidos y Resumen.

## Pendiente

- Confirmar con Tesorería la llave de compensación (`LLAVE_COMPENSACION` en `config.py`).
- Tipo Operación y Tipo Facturación.
