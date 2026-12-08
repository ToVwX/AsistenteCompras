"""Cliente del servidor MCP real, para usar en vez de `ServidorToolsLocal`.

Implementa el mismo Protocol `invocar(nombre, argumentos) -> dict` que espera el
`Coordinador` (ver `app/multiagente/servidor_local.ServidorTools`), asi que conectar el
servidor MCP real es pasar `ClienteMCP()` como `servidor` del `Coordinador` (ver
`app/main.py`). Reintenta la llamada y, si el servidor MCP no responde, cae al catalogo
local para que el chat siga funcionando.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from mcp_server.config import mcp_settings
from mcp_server.retry import con_reintentos


logger = logging.getLogger(__name__)


class ClienteMCPError(RuntimeError):
    """La llamada al servidor MCP fallo o devolvio algo que no se pudo interpretar."""


async def _llamar_async(url: str, nombre: str, argumentos: dict[str, Any], timeout: float) -> dict[str, Any]:
    async with streamablehttp_client(url, timeout=timeout) as (read, write, _obtener_id_sesion):
        async with ClientSession(read, write) as session:
            await session.initialize()
            resultado = await session.call_tool(nombre, argumentos)
    if resultado.isError:
        texto = resultado.content[0].text if resultado.content else "error desconocido"
        raise ClienteMCPError(f"La tool {nombre} devolvio un error: {texto}")
    if resultado.structuredContent is not None:
        return resultado.structuredContent
    if resultado.content and hasattr(resultado.content[0], "text"):
        return json.loads(resultado.content[0].text)
    raise ClienteMCPError(f"La tool {nombre} no devolvio contenido valido.")


def _respaldo_local(error: Exception, self: "ClienteMCP", nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
    from app.multiagente.servidor_local import ServidorToolsLocal

    logger.error(
        "Servidor MCP (%s) no disponible tras varios intentos (%s); se usa el catalogo local para %s.",
        self.url, error, nombre,
    )
    return ServidorToolsLocal().invocar(nombre, argumentos)


class ClienteMCP:
    """Objeto `servidor` real para el Coordinador: habla con el servidor MCP por HTTP."""

    def __init__(self, url: str | None = None, timeout: float | None = None) -> None:
        self.url = url or mcp_settings.server_url
        if not self.url:
            raise ValueError("Falta MCP_SERVER_URL para usar ClienteMCP.")
        self.timeout = timeout if timeout is not None else mcp_settings.client_timeout_seconds

    def invocar(self, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        return self._invocar_con_reintentos(nombre, argumentos)

    @con_reintentos(respaldo=_respaldo_local)
    def _invocar_con_reintentos(self, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        return asyncio.run(_llamar_async(self.url, nombre, argumentos, self.timeout))
