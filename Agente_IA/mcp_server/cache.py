"""Cache en memoria (TTL + LRU) y control del tamano de texto hacia el LLM.

Dos formas de controlar el costo del LLM:
- `con_cache`: evita repetir busquedas semanticas y llamadas a Supabase para los mismos
  argumentos dentro de `MCP_CACHE_TTL_SECONDS`.
- `limitar_tokens`: recorta textos largos (resenas, listas) antes de que lleguen al LLM.
"""

from __future__ import annotations

import json
import time
from collections import OrderedDict
from functools import wraps
from typing import Any, Callable, TypeVar

from mcp_server.config import mcp_settings


T = TypeVar("T")


class CacheTTL:
    """Cache clave -> valor con expiracion y tope de entradas (descarta la mas antigua)."""

    def __init__(self, ttl_segundos: float, max_entradas: int) -> None:
        self.ttl = ttl_segundos
        self.max_entradas = max_entradas
        self._datos: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def obtener(self, clave: str) -> Any | None:
        entrada = self._datos.get(clave)
        if entrada is None:
            return None
        vence, valor = entrada
        if vence < time.monotonic():
            del self._datos[clave]
            return None
        self._datos.move_to_end(clave)
        return valor

    def guardar(self, clave: str, valor: Any) -> None:
        self._datos[clave] = (time.monotonic() + self.ttl, valor)
        self._datos.move_to_end(clave)
        while len(self._datos) > self.max_entradas:
            self._datos.popitem(last=False)

    def limpiar(self) -> None:
        self._datos.clear()

    def __len__(self) -> int:
        return len(self._datos)


def _clave(nombre: str, args: tuple, kwargs: dict) -> str:
    return f"{nombre}:{json.dumps({'a': args, 'k': kwargs}, sort_keys=True, default=str)}"


def con_cache(cache: CacheTTL | None = None) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Cachea el resultado de una tool segun sus argumentos."""
    almacen = cache if cache is not None else CacheTTL(
        mcp_settings.cache_ttl_seconds, mcp_settings.cache_max_entries
    )

    def decorador(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def envoltura(*args: Any, **kwargs: Any) -> T:
            clave = _clave(func.__name__, args, kwargs)
            encontrado = almacen.obtener(clave)
            if encontrado is not None:
                return encontrado
            resultado = func(*args, **kwargs)
            almacen.guardar(clave, resultado)
            return resultado

        envoltura.cache = almacen  # type: ignore[attr-defined]
        return envoltura

    return decorador


def limitar_tokens(texto: str, max_tokens: int | None = None) -> str:
    """Recorta un texto a un presupuesto aproximado de tokens (~4 caracteres por token)."""
    limite = max_tokens if max_tokens is not None else mcp_settings.tool_text_token_limit
    max_caracteres = max(1, limite) * 4
    if len(texto) <= max_caracteres:
        return texto
    return texto[: max_caracteres - 1].rstrip() + "…"
