"""Logica pura de las tools nuevas del contrato (analizar_peticion, filtrar_presupuesto,
comparar_productos).

La usan tanto `servidor_local.ServidorToolsLocal` (respaldo sin Supabase, para Persona A y
las pruebas) como `mcp_server.herramientas` (servidor MCP real), para que ambos se comporten
exactamente igual sin duplicar las reglas. No depende de Supabase ni de LangChain.
"""

from __future__ import annotations

from typing import Any

from app.nlp.extractor import extraer_requisitos
from app.nlp.sentimiento import sentimiento_promedio


TOLERANCIA_PRESUPUESTO_DEFECTO = 1.15  # mismo valor que recomendador.py y buscador.py


def analizar_peticion(texto: str) -> dict[str, Any]:
    """PLN con reglas: envuelve app.nlp.extractor.extraer_requisitos para el contrato de tools."""
    return extraer_requisitos(texto).a_dict()


def _a_dict(producto: Any) -> dict[str, Any]:
    return producto.model_dump() if hasattr(producto, "model_dump") else dict(producto)


def filtrar_presupuesto(
    productos: list[Any],
    presupuesto_min: float | None = None,
    presupuesto_max: float | None = None,
    estricto: bool = False,
    tolerancia: float = TOLERANCIA_PRESUPUESTO_DEFECTO,
) -> dict[str, Any]:
    """Separa productos en dentro / con_tolerancia / descartados segun el presupuesto.

    Mismo criterio que `recomendador.regla_presupuesto`: un producto que excede
    `presupuesto_max` todavia se admite si no cuesta mas de `presupuesto_max * tolerancia`,
    salvo que `estricto=True` (por ejemplo "uno mas barato que esos").
    """
    dentro: list[dict[str, Any]] = []
    con_tolerancia: list[dict[str, Any]] = []
    descartados: list[dict[str, Any]] = []
    for item in productos:
        producto = _a_dict(item)
        precio = producto["precio"]
        if presupuesto_min is not None and precio < presupuesto_min:
            descartados.append({
                "producto_id": producto["id"],
                "motivo": f"Cuesta ${precio:,.0f}, por debajo del minimo ${presupuesto_min:,.0f}.",
            })
            continue
        if presupuesto_max is None or precio <= presupuesto_max:
            dentro.append(producto)
        elif not estricto and precio <= presupuesto_max * tolerancia:
            con_tolerancia.append(producto)
        else:
            descartados.append({
                "producto_id": producto["id"],
                "motivo": f"Cuesta ${precio:,.0f}, muy por encima de ${presupuesto_max:,.0f}.",
            })
    return {"dentro": dentro, "con_tolerancia": con_tolerancia, "descartados": descartados}


def comparar_productos(
    productos: list[Any],
    resenas_por_producto: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Compara productos por precio, resenas y caracteristicas (estilo comparador.py).

    `resenas_por_producto` es `producto_id -> [{"texto": ..., "calificacion": ...}, ...]`.
    """
    if len(productos) < 2:
        raise ValueError("Se necesitan al menos dos productos para comparar.")
    resenas_por_producto = resenas_por_producto or {}

    filas: list[dict[str, Any]] = []
    for item in productos:
        producto = _a_dict(item)
        resenas = resenas_por_producto.get(producto["id"], [])
        sentimiento = sentimiento_promedio([r["texto"] for r in resenas])
        calificaciones = [r["calificacion"] for r in resenas]
        filas.append({
            "producto_id": producto["id"],
            "nombre": producto["nombre"],
            "precio": producto["precio"],
            "sentimiento": sentimiento.puntaje,
            "etiqueta_sentimiento": sentimiento.etiqueta,
            "calificacion_promedio": (
                round(sum(calificaciones) / len(calificaciones), 2) if calificaciones else 0.0
            ),
            "caracteristicas": producto.get("caracteristicas", []),
        })

    # Valor a maximizar en cada criterio (el precio se niega porque menor es mejor).
    criterios = {
        "precio": lambda f: -f["precio"],
        "resenas": lambda f: (f["sentimiento"], f["calificacion_promedio"]),
    }
    victorias: dict[str, int] = {f["producto_id"]: 0 for f in filas}
    ganador_por_criterio: dict[str, str] = {}
    for nombre_criterio, valor in criterios.items():
        mejor = max(valor(f) for f in filas)
        empatados = [f for f in filas if valor(f) == mejor]
        if len(empatados) == 1:
            victorias[empatados[0]["producto_id"]] += 1
            ganador_por_criterio[nombre_criterio] = empatados[0]["nombre"]
        else:
            ganador_por_criterio[nombre_criterio] = "empate"

    ganador = max(filas, key=lambda f: (victorias[f["producto_id"]], f["sentimiento"], -f["precio"]))
    ganadores = "; ".join(f"{c}: {n}" for c, n in ganador_por_criterio.items())
    return {
        "filas": filas,
        "ganador_por_criterio": ganador_por_criterio,
        "ganador_id": ganador["producto_id"],
        "resumen": f"Conviene {ganador['nombre']}. Mejor por criterio: {ganadores}.",
    }
