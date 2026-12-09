"""Configuracion del servidor MCP, leida de variables de entorno (ver .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "si", "yes"}


@dataclass(frozen=True)
class MCPSettings:
    """Configuracion del servidor MCP y del cliente que lo consume."""

    # Puerto donde escucha el servidor MCP (streamable-http) dentro del contenedor.
    port: int = int(os.getenv("PORT", "8080"))

    # Supabase con la clave service_role: solo la usa este servidor, nunca el navegador.
    supabase_url: str | None = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/") or None
    supabase_service_role_key: str | None = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or None

    # Busqueda en internet (Google Shopping Mexico via Serper.dev) cuando el catalogo no tiene
    # suficientes productos reales. Sin la clave, la tool buscar_en_internet no hace nada.
    serper_api_key: str | None = (os.getenv("SERPER_API_KEY") or "").strip() or None
    web_search_timeout_seconds: float = float(os.getenv("WEB_SEARCH_TIMEOUT_SECONDS", "6"))

    # RAG / embeddings.
    embedding_dim: int = int(os.getenv("MCP_EMBEDDING_DIM", "64"))
    rag_top_k: int = int(os.getenv("MCP_RAG_TOP_K", "10"))

    # Reintentos y respaldo cuando una tool falla.
    max_retries: int = int(os.getenv("MCP_MAX_RETRIES", "2"))
    retry_backoff_seconds: float = float(os.getenv("MCP_RETRY_BACKOFF_SECONDS", "0.3"))

    # Cache de resultados de tools, para no repetir busquedas ni llamadas a Supabase.
    cache_ttl_seconds: float = float(os.getenv("MCP_CACHE_TTL_SECONDS", "60"))
    cache_max_entries: int = int(os.getenv("MCP_CACHE_MAX_ENTRIES", "256"))

    # Limite de texto que las tools devuelven hacia el LLM (controla el costo de tokens).
    tool_text_token_limit: int = int(os.getenv("MCP_TOOL_TEXT_TOKEN_LIMIT", "400"))
    resenas_max_por_producto: int = int(os.getenv("MCP_RESENAS_MAX_POR_PRODUCTO", "5"))

    # Log de llamadas a tools en Supabase (entrada, salida, razon).
    log_tool_calls: bool = _env_bool("MCP_LOG_TOOL_CALLS", True)

    # URL del servidor MCP; la usa `ClienteMCP` (lado del API), no el servidor en si.
    server_url: str | None = os.getenv("MCP_SERVER_URL") or None
    client_timeout_seconds: float = float(os.getenv("MCP_CLIENT_TIMEOUT_SECONDS", "10"))

    @property
    def supabase_enabled(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_role_key)


mcp_settings = MCPSettings()
