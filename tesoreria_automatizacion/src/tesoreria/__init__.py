"""Automatización de procesos de Tesorería.

Paquetes:
  config      Parámetros y reglas configurables (único lugar con decisiones de negocio).
  common      Utilidades sin reglas de negocio (texto, importes, validaciones, logging).
  sources     Lectores de reportes operativos (uno por fuente).
  rules       Reglas de negocio puras y reutilizables entre procesos.
  outputs     Escritura de resultados.
  quality     Conciliación y controles cruzados.
  pipelines   Orquestación de cada proceso de Tesorería.
"""

__version__ = "0.1.0"
