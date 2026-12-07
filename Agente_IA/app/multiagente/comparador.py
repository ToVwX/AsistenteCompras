from __future__ import annotations

import re
from typing import Any

from app.multiagente.agente_base import Agente
from app.multiagente.estado import EstadoCompartido
from app.nlp.extractor import normalizar


MAX_COMPARADOS = 3
CANTIDADES = {"dos": 2, "tres": 3}


class Comparador(Agente):
    nombre = "comparador"

    def obtener_productos_nombrados(self, estado: EstadoCompartido) -> bool:
        encontrados, faltantes = [], []
        for nombre in estado.requisitos.productos_mencionados:
            producto = estado.llamar_tool(self.nombre, "obtener_producto", {"consulta": nombre})["producto"]
            if producto and producto["id"] not in {p["id"] for p in encontrados}:
                encontrados.append(producto)
            elif not producto:
                faltantes.append(nombre)
        if faltantes:
            estado.avisos.append(f"No encontre en el catalogo: {', '.join(faltantes)}.")
        estado.productos = encontrados
        return len(encontrados) >= 2

    def comparar(self, estado: EstadoCompartido) -> bool:
        productos = estado.productos
        # "compara dos teclados" limita la cantidad de productos comparados.
        cantidad = re.search(r"\b(dos|tres)\b", normalizar(estado.peticion))
        limite = CANTIDADES[cantidad.group(1)] if cantidad else MAX_COMPARADOS
        if len(productos) > limite:
            # Si vienen del buscador, se comparan los mejor valorados.
            productos = sorted(productos, key=lambda p: -self._sentimiento(estado, p))[:limite]
        if len(productos) < 2:
            estado.avisos.append("Se necesitan al menos dos productos para comparar.")
            return False

        pedidas = set(estado.requisitos.caracteristicas) | set(estado.requisitos.usos)
        filas = []
        for producto in productos:
            resenas = estado.resenas.get(producto["id"], {})
            filas.append({
                "producto": producto,
                "precio": producto["precio"],
                "sentimiento": resenas.get("puntaje", 0.0),
                "calificacion": resenas.get("calificacion_promedio", 0.0),
                "coincidencias": len(pedidas & set(producto["caracteristicas"] + producto["usos"])),
                "plataforma_ok": (
                    estado.requisitos.plataforma in producto["plataformas"]
                    if estado.requisitos.plataforma else None
                ),
            })

        # Valor a maximizar en cada criterio (el precio se niega porque menor es mejor).
        criterios = {
            "precio": lambda f: -f["precio"],
            "resenas": lambda f: (f["sentimiento"], f["calificacion"]),
            "ajuste a lo que pides": lambda f: f["coincidencias"],
        }
        victorias: dict[str, int] = {f["producto"]["id"]: 0 for f in filas}
        ganador_por_criterio: dict[str, str] = {}
        for criterio, valor in criterios.items():
            mejor = max(valor(f) for f in filas)
            empatados = [f for f in filas if valor(f) == mejor]
            if len(empatados) == 1:
                victorias[empatados[0]["producto"]["id"]] += 1
                ganador_por_criterio[criterio] = empatados[0]["producto"]["nombre"]
            else:
                ganador_por_criterio[criterio] = "empate"
        ganador = max(filas, key=lambda f: (
            f["plataforma_ok"] is not False,
            victorias[f["producto"]["id"]],
            f["sentimiento"],
            f["calificacion"],
        ))

        estado.resultados["comparacion"] = {
            "filas": filas,
            "ganador_por_criterio": ganador_por_criterio,
            "ganador": ganador["producto"],
        }
        return True

    @staticmethod
    def _sentimiento(estado: EstadoCompartido, producto: dict[str, Any]) -> float:
        return estado.resenas.get(producto["id"], {}).get("puntaje", 0.0)
