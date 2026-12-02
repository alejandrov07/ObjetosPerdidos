"""Procesos de Tesorería. Un módulo por proceso; cada uno expone run()."""
from tesoreria.pipelines import pagos_facturacion

__all__ = ["pagos_facturacion"]
