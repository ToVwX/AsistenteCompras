"""Servidor MCP real (protocolo MCP, transporte streamable-http) con las tools del contrato.

Arranca con `python -m mcp_server.server` (o el Dockerfile de este paquete) y escucha en
`$PORT` (por defecto 8080) en la ruta `/mcp`, la misma que espera `docker-compose.yml` y
que debe usarse como `MCP_SERVER_URL=http://<host>:<puerto>/mcp`.

Cada tool valida su salida contra el modelo de `app/multiagente/contratos.py` antes de
devolverla, para que el servidor nunca mande algo que no cumpla el contrato acordado con
Persona A.
"""

from __future__ import annotations

import logging

from mcp.server.fastmcp import FastMCP

from app.multiagente.contratos import CONTRATO_TOOLS
from mcp_server import herramientas
from mcp_server.config import mcp_settings


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP(
    "CompraTech MCP",
    instructions=(
        "Tools de catalogo de perifericos para el sistema multiagente CompraTech: "
        "busqueda semantica (RAG) y por filtros, busqueda en internet, PLN, presupuesto, resenas, compatibilidad "
        "y comparacion de productos."
    ),
    host="0.0.0.0",
    port=mcp_settings.port,
)


def _validar_salida(nombre: str, salida: dict) -> dict:
    _entrada_modelo, salida_modelo, _descripcion = CONTRATO_TOOLS[nombre]
    return salida_modelo.model_validate(salida).model_dump()


@mcp.tool(description=CONTRATO_TOOLS["buscar_productos"][2])
def buscar_productos(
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
    salida = herramientas.buscar_productos(
        categoria=categoria,
        precio_min=precio_min,
        precio_max=precio_max,
        marcas=marcas,
        conexion=conexion,
        caracteristicas=caracteristicas,
        consulta_semantica=consulta_semantica,
        limite=limite,
        solo_con_url=solo_con_url,
    )
    return _validar_salida("buscar_productos", salida)


@mcp.tool(description=CONTRATO_TOOLS["buscar_en_internet"][2])
def buscar_en_internet(
    categoria: str,
    precio_min: float | None = None,
    precio_max: float | None = None,
    marcas: list[str] | None = None,
    conexion: list[str] | None = None,
    caracteristicas: list[str] | None = None,
    plataforma: str | None = None,
    usos: list[str] | None = None,
    limite: int = 3,
) -> dict:
    salida = herramientas.buscar_en_internet(
        categoria=categoria,
        precio_min=precio_min,
        precio_max=precio_max,
        marcas=marcas,
        conexion=conexion,
        caracteristicas=caracteristicas,
        plataforma=plataforma,
        usos=usos,
        limite=limite,
    )
    return _validar_salida("buscar_en_internet", salida)


@mcp.tool(description=CONTRATO_TOOLS["obtener_producto"][2])
def obtener_producto(consulta: str) -> dict:
    salida = herramientas.obtener_producto(consulta=consulta)
    return _validar_salida("obtener_producto", salida)


@mcp.tool(description=CONTRATO_TOOLS["obtener_resenas"][2])
def obtener_resenas(producto_id: str) -> dict:
    salida = herramientas.obtener_resenas(producto_id=producto_id)
    return _validar_salida("obtener_resenas", salida)


@mcp.tool(description=CONTRATO_TOOLS["verificar_compatibilidad"][2])
def verificar_compatibilidad(
    producto_id: str, plataforma: str | None = None, conexion: list[str] | None = None
) -> dict:
    salida = herramientas.verificar_compatibilidad(
        producto_id=producto_id, plataforma=plataforma, conexion=conexion
    )
    return _validar_salida("verificar_compatibilidad", salida)


@mcp.tool(description=CONTRATO_TOOLS["analizar_peticion"][2])
def analizar_peticion(texto: str) -> dict:
    salida = herramientas.analizar_peticion(texto=texto)
    return _validar_salida("analizar_peticion", salida)


@mcp.tool(description=CONTRATO_TOOLS["filtrar_presupuesto"][2])
def filtrar_presupuesto(
    productos: list[dict],
    presupuesto_min: float | None = None,
    presupuesto_max: float | None = None,
    estricto: bool = False,
    tolerancia: float = 1.15,
) -> dict:
    salida = herramientas.filtrar_presupuesto(
        productos=productos,
        presupuesto_min=presupuesto_min,
        presupuesto_max=presupuesto_max,
        estricto=estricto,
        tolerancia=tolerancia,
    )
    return _validar_salida("filtrar_presupuesto", salida)


@mcp.tool(description=CONTRATO_TOOLS["comparar_productos"][2])
def comparar_productos(producto_ids: list[str]) -> dict:
    salida = herramientas.comparar_productos(producto_ids=producto_ids)
    return _validar_salida("comparar_productos", salida)


if __name__ == "__main__":
    logger.info("Servidor MCP escuchando en 0.0.0.0:%s/mcp (Supabase %s)",
                mcp_settings.port, "activo" if mcp_settings.supabase_enabled else "no configurado, usando catalogo local")
    mcp.run(transport="streamable-http")
