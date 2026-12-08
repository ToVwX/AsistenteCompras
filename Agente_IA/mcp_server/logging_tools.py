"""Log de cada llamada a una tool: entrada, salida, razon, exito y duracion.

Con Supabase configurado, cada llamada queda en `public.tool_logs`
(`supabase/migrations/20261208000001_log_tools.sql`). Sin Supabase, se registra con el
logger estandar para no perder el rastro en desarrollo/pruebas. Nunca lanza: un fallo al
guardar el log no debe romper la respuesta al usuario.
"""

from __future__ import annotations

import logging
from typing import Any

from mcp_server.config import mcp_settings


logger = logging.getLogger("mcp_server.tool_logs")


def registrar_llamada(
    tool_name: str,
    entrada: dict[str, Any],
    salida: Any,
    razon: str,
    exito: bool,
    duracion_ms: int,
    session_id: str | None = None,
) -> None:
    if not mcp_settings.log_tool_calls:
        return
    try:
        if mcp_settings.supabase_enabled:
            from mcp_server.supabase_repo import RepositorioSupabase, RepositorioSupabaseError

            try:
                RepositorioSupabase().registrar_llamada(
                    tool_name, entrada, salida, razon, exito, duracion_ms, session_id
                )
                return
            except RepositorioSupabaseError as error:
                logger.warning("No se pudo guardar el log en Supabase, se usa el logger: %s", error)
        nivel = logging.INFO if exito else logging.WARNING
        logger.log(
            nivel,
            "tool=%s exito=%s duracion_ms=%s razon=%s entrada=%s salida=%s",
            tool_name,
            exito,
            duracion_ms,
            razon,
            entrada,
            salida,
        )
    except Exception:  # noqa: BLE001 - el log nunca debe tumbar la tool
        logger.exception("No se pudo registrar el log de la tool %s.", tool_name)
