from __future__ import annotations

from app.multiagente.agente_base import Agente
from app.multiagente.estado import EstadoCompartido


# El buscador trae productos un poco por encima del presupuesto para que el
# recomendador decida con sus reglas si conviene estirarlo.
MARGEN_PRESUPUESTO = 1.15


class Buscador(Agente):
    nombre = "buscador"

    def buscar_productos(self, estado: EstadoCompartido) -> bool:
        req = estado.requisitos
        filtros = {
            "categoria": req.categoria,
            "precio_min": req.presupuesto_min,
            "precio_max": (
                req.presupuesto_max * (1 if req.presupuesto_estricto else MARGEN_PRESUPUESTO)
                if req.presupuesto_max else None
            ),
            "marcas": req.marcas,
            "conexion": req.conexion,
            "caracteristicas": req.caracteristicas,
        }
        # Para comparar hacen falta al menos dos productos.
        minimo = 2 if estado.intencion == "comparar" else 1
        # Si no hay suficientes resultados se relajan los filtros menos importantes, uno por uno.
        # La conexion no se relaja aqui: es una restriccion de compatibilidad del recomendador.
        for relajar in (None, "marcas", "caracteristicas"):
            if relajar:
                if not filtros[relajar]:
                    continue
                filtros[relajar] = []
                estado.avisos.append(
                    f"No hubo suficientes resultados con todos los filtros; se omitio el filtro de {relajar}."
                )
            salida = estado.llamar_tool(self.nombre, "buscar_productos", filtros)
            if len(salida["productos"]) >= minimo:
                estado.productos = salida["productos"]
                return True
        estado.productos = salida["productos"]
        if not estado.productos:
            estado.avisos.append("No encontre productos de esa categoria dentro del presupuesto.")
        return False
