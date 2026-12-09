"""Implementacion local de las tools del contrato, sobre un catalogo JSON de ejemplo.

Sustituye al servidor MCP de Persona B mientras se termina. Expone las mismas tools
(mismo nombre, misma entrada, misma salida) como StructuredTool de LangChain, de modo
que los agentes no cambian cuando se conecte el servidor real: basta con pasarles otro
objeto que tenga el metodo `invocar(nombre, argumentos)`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Protocol

from langchain_core.tools import StructuredTool

from app.multiagente.contratos import (
    CONTRATO_TOOLS,
    BuscarEnInternetSalida,
    BuscarProductosSalida,
    ObtenerProductoSalida,
    ObtenerResenasSalida,
    Producto,
    Resena,
    VerificarCompatibilidadSalida,
)
from app.multiagente.herramientas_comunes import analizar_peticion as _analizar_peticion
from app.multiagente.herramientas_comunes import comparar_productos as _comparar_productos
from app.multiagente.herramientas_comunes import filtrar_presupuesto as _filtrar_presupuesto
from app.nlp.extractor import normalizar


RUTA_CATALOGO = Path(__file__).with_name("catalogo.json")
CONSOLAS = {"xbox", "playstation"}


class ServidorTools(Protocol):
    """Lo unico que los agentes necesitan del servidor MCP."""

    def invocar(self, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]: ...


def _ofrece_conexion(producto: Producto, conexion: str) -> bool:
    if conexion == "inalambrico":
        return bool({"inalambrico", "bluetooth"} & set(producto.conexion))
    if conexion == "cable":
        return bool({"cable", "usb", "3.5mm"} & set(producto.conexion))
    return conexion in producto.conexion


class ServidorToolsLocal:
    def __init__(self, ruta_catalogo: Path = RUTA_CATALOGO) -> None:
        datos = json.loads(ruta_catalogo.read_text(encoding="utf-8"))
        self._productos = {item["id"]: Producto(**item) for item in datos}
        self._resenas = {
            item["id"]: [Resena(**r) for r in item.get("resenas", [])] for item in datos
        }
        implementaciones = {
            "buscar_productos": self._buscar_productos,
            "buscar_en_internet": self._buscar_en_internet,
            "obtener_producto": self._obtener_producto,
            "obtener_resenas": self._obtener_resenas,
            "verificar_compatibilidad": self._verificar_compatibilidad,
            "analizar_peticion": self._tool_analizar_peticion,
            "filtrar_presupuesto": self._tool_filtrar_presupuesto,
            "comparar_productos": self._tool_comparar_productos,
        }
        self.tools = {
            nombre: StructuredTool.from_function(
                func=implementaciones[nombre],
                name=nombre,
                description=descripcion,
                args_schema=entrada,
            )
            for nombre, (entrada, _salida, descripcion) in CONTRATO_TOOLS.items()
        }

    def invocar(self, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        if nombre not in self.tools:
            raise ValueError(f"Tool no definida en el contrato: {nombre}")
        resultado = self.tools[nombre].invoke(argumentos)
        _entrada, salida, _descripcion = CONTRATO_TOOLS[nombre]
        return salida.model_validate(resultado).model_dump()

    # --- tools ----------------------------------------------------------------

    def _buscar_productos(
        self,
        categoria: str | None = None,
        precio_min: float | None = None,
        precio_max: float | None = None,
        marcas: list[str] | None = None,
        conexion: list[str] | None = None,
        caracteristicas: list[str] | None = None,
        consulta_semantica: str | None = None,
        limite: int = 10,
        solo_con_url: bool = False,
    ) -> dict:
        encontrados = []
        for producto in self._productos.values():
            if solo_con_url and not producto.url:
                continue
            if categoria and producto.categoria != categoria:
                continue
            if precio_min is not None and producto.precio < precio_min:
                continue
            if precio_max is not None and producto.precio > precio_max:
                continue
            if marcas and producto.marca not in marcas:
                continue
            if conexion and not all(_ofrece_conexion(producto, c) for c in conexion):
                continue
            if caracteristicas and not set(caracteristicas) <= set(producto.caracteristicas):
                continue
            encontrados.append(producto)
        if consulta_semantica:
            # Este respaldo local no tiene embeddings: aproxima la busqueda semantica con
            # coincidencia de palabras. El servidor MCP real (mcp_server/) usa RAG con pgvector.
            tokens = set(re.findall(r"[a-z0-9]+", normalizar(consulta_semantica)))
            encontrados.sort(
                key=lambda p: (
                    -len(tokens & set(re.findall(r"[a-z0-9]+", normalizar(
                        f"{p.nombre} {p.marca} {' '.join(p.caracteristicas)} {' '.join(p.usos)}"
                    )))),
                    p.precio,
                )
            )
        else:
            encontrados.sort(key=lambda p: p.precio)
        return BuscarProductosSalida(
            productos=encontrados[:limite], total=len(encontrados)
        ).model_dump()

    def _buscar_en_internet(self, categoria: str, **_requisitos: Any) -> dict:
        # Sin servidor MCP no hay busqueda en internet: el catalogo de ejemplo es todo lo que hay.
        return BuscarEnInternetSalida(productos=[], total=0).model_dump()

    def _obtener_producto(self, consulta: str) -> dict:
        if consulta in self._productos:
            return ObtenerProductoSalida(producto=self._productos[consulta]).model_dump()
        tokens = set(re.findall(r"[a-z0-9]+", normalizar(consulta)))
        mejor, mejor_puntaje = None, 0.0
        for producto in self._productos.values():
            nombre = set(re.findall(r"[a-z0-9]+", normalizar(f"{producto.marca} {producto.nombre}")))
            if not (tokens & nombre) - {producto.marca}:
                continue  # Coincidir solo en la marca no identifica el modelo.
            puntaje = len(tokens & nombre) / len(tokens)
            if puntaje > mejor_puntaje:
                mejor, mejor_puntaje = producto, puntaje
        return ObtenerProductoSalida(producto=mejor if mejor_puntaje >= 0.5 else None).model_dump()

    def _obtener_resenas(self, producto_id: str) -> dict:
        return ObtenerResenasSalida(
            producto_id=producto_id, resenas=self._resenas.get(producto_id, [])
        ).model_dump()

    def _verificar_compatibilidad(
        self,
        producto_id: str,
        plataforma: str | None = None,
        conexion: list[str] | None = None,
    ) -> dict:
        producto = self._productos.get(producto_id)
        if producto is None:
            return VerificarCompatibilidadSalida(
                producto_id=producto_id, compatible=False, motivo="Producto no encontrado."
            ).model_dump()

        conexion = conexion or []
        compatible, motivo = True, "Sin restricciones de plataforma o conexion."
        if plataforma and plataforma not in producto.plataformas:
            compatible = False
            motivo = f"El fabricante no indica compatibilidad con {plataforma}."
        elif (faltantes := [c for c in conexion if not _ofrece_conexion(producto, c)]):
            compatible = False
            motivo = f"No ofrece conexion {', '.join(faltantes)}."
        elif (
            plataforma in CONSOLAS
            and producto.categoria == "audifonos"
            and "inalambrico" in conexion
            and "inalambrico" not in producto.conexion
        ):
            compatible = False
            motivo = f"{plataforma} no acepta audio Bluetooth generico; necesita enlace propio."
        elif plataforma:
            motivo = f"Compatible con {plataforma} segun la ficha del fabricante."
        return VerificarCompatibilidadSalida(
            producto_id=producto_id, compatible=compatible, motivo=motivo
        ).model_dump()

    def _tool_analizar_peticion(self, texto: str) -> dict:
        return _analizar_peticion(texto)

    def _tool_filtrar_presupuesto(
        self,
        productos: list[Producto],
        presupuesto_min: float | None = None,
        presupuesto_max: float | None = None,
        estricto: bool = False,
        tolerancia: float = 1.15,
    ) -> dict:
        return _filtrar_presupuesto(productos, presupuesto_min, presupuesto_max, estricto, tolerancia)

    def _tool_comparar_productos(self, producto_ids: list[str]) -> dict:
        productos = [self._productos[pid] for pid in producto_ids if pid in self._productos]
        if len(productos) < 2:
            raise ValueError("Se necesitan al menos dos productos validos del catalogo para comparar.")
        resenas = {
            pid: [r.model_dump() for r in self._resenas.get(pid, [])] for pid in producto_ids
        }
        return _comparar_productos(productos, resenas)
