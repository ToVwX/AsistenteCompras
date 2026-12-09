from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.multiagente.agente_base import Agente
from app.multiagente.estado import EstadoCompartido


# El buscador trae productos un poco por encima del presupuesto para que el
# recomendador decida con sus reglas si conviene estirarlo.
MARGEN_PRESUPUESTO = 1.15
# Con esta cantidad de productos reales (con enlace a la tienda) en la base no se va a internet.
MIN_PRODUCTOS_REALES = 3
# Un precio guardado hace mas de estos dias ya no cuenta: se vuelve a consultar en internet.
DIAS_VIGENCIA_PRECIO = 7


def precio_vigente(producto: dict[str, Any], ahora: datetime | None = None) -> bool:
    """True si el producto es real (tiene `url`) y su precio se actualizo hace poco."""
    if not producto.get("url") or not producto.get("updated_at"):
        return False
    try:
        fecha = datetime.fromisoformat(str(producto["updated_at"]).replace("Z", "+00:00"))
    except ValueError:
        return False
    if fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=timezone.utc)
    ahora = ahora or datetime.now(timezone.utc)
    return ahora - fecha <= timedelta(days=DIAS_VIGENCIA_PRECIO)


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
        if estado.intencion == "buscar" and req.categoria:
            reales = self._productos_reales(estado, filtros)
            if reales:
                estado.productos = reales
                return True
        return self._catalogo_de_ejemplo(estado, filtros)

    def _productos_reales(self, estado: EstadoCompartido, filtros: dict[str, Any]) -> list[dict[str, Any]]:
        """Primero la base (rapido); si no hay suficientes productos reales y vigentes, internet.

        Lo que se trae de internet queda guardado en la base, asi que la siguiente peticion
        parecida ya no sale a buscar.
        """
        req = estado.requisitos
        salida = estado.llamar_tool(self.nombre, "buscar_productos", {**filtros, "solo_con_url": True})
        vigentes = [p for p in salida["productos"] if precio_vigente(p)]
        if len(vigentes) >= MIN_PRODUCTOS_REALES:
            return vigentes

        web = estado.llamar_tool(
            self.nombre,
            "buscar_en_internet",
            {**filtros, "plataforma": req.plataforma, "usos": req.usos, "limite": MIN_PRODUCTOS_REALES},
        )
        # Lo recien traido de internet primero; luego lo que ya habia en la base.
        por_id = {p["id"]: p for p in web["productos"]}
        for producto in vigentes:
            por_id.setdefault(producto["id"], producto)
        if not por_id and web.get("aviso"):
            estado.avisos.append(
                "No pude consultar precios actuales en internet; te muestro productos de ejemplo."
            )
        return list(por_id.values())

    def _catalogo_de_ejemplo(self, estado: EstadoCompartido, filtros: dict[str, Any]) -> bool:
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
