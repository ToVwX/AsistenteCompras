"""Reintentos con backoff y respuesta de respaldo para las tools del servidor MCP.

Si una tool falla (red, Supabase caido, embeddings rotos) se reintenta unas veces y, si
sigue fallando, se devuelve una respuesta de respaldo en vez de tumbar el chat completo.
"""

from __future__ import annotations

import logging
import time
from functools import wraps
from typing import Any, Callable, TypeVar

from mcp_server.config import mcp_settings


logger = logging.getLogger(__name__)
T = TypeVar("T")


def con_reintentos(
    intentos: int | None = None,
    espera_inicial: float | None = None,
    respaldo: Callable[..., T] | None = None,
):
    """Reintenta la funcion decorada ante cualquier excepcion, con backoff exponencial.

    `respaldo`, si se da, se llama como `respaldo(error, *args, **kwargs)` con los mismos
    argumentos de la llamada que fallo, y su resultado se devuelve en vez de propagar el error.
    """

    def decorador(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def envoltura(*args: Any, **kwargs: Any) -> T:
            maximo = intentos if intentos is not None else mcp_settings.max_retries
            espera = espera_inicial if espera_inicial is not None else mcp_settings.retry_backoff_seconds
            ultimo_error: Exception | None = None
            for intento in range(maximo + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as error:  # noqa: BLE001 - se reintenta cualquier fallo transitorio
                    ultimo_error = error
                    if intento < maximo:
                        logger.warning(
                            "%s fallo (intento %s/%s): %s", func.__name__, intento + 1, maximo, error
                        )
                        time.sleep(espera * (2 ** intento))
            logger.error("%s fallo tras %s intentos: %s", func.__name__, maximo + 1, ultimo_error)
            if respaldo is not None:
                return respaldo(ultimo_error, *args, **kwargs)
            raise ultimo_error  # type: ignore[misc]

        return envoltura

    return decorador
