"""Acceso a Supabase (API REST / PostgREST) para el catalogo, las resenas y el log de tools.

Usa la clave `service_role`: corre solo dentro del servidor MCP (nunca se expone al
navegador ni al frontend). Las politicas RLS de `supabase/migrations/20261208000000_catalogo.sql`
dejan el catalogo de solo lectura para `anon`/`authenticated`; solo `service_role` escribe,
que es justo lo que hace este modulo.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from mcp_server.config import mcp_settings


logger = logging.getLogger(__name__)


class RepositorioSupabaseError(RuntimeError):
    """Fallo al comunicarse con Supabase desde el servidor MCP."""


class RepositorioSupabase:
    def __init__(self, timeout: float = 8.0) -> None:
        if not mcp_settings.supabase_enabled:
            raise RepositorioSupabaseError(
                "Supabase no esta configurado (faltan SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY)."
            )
        self._url = mcp_settings.supabase_url
        headers = {
            "apikey": mcp_settings.supabase_service_role_key,
            "Authorization": f"Bearer {mcp_settings.supabase_service_role_key}",
        }
        self._http = httpx.Client(timeout=timeout, headers=headers)

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        headers = kwargs.pop("headers", {})
        try:
            response = self._http.request(method, f"{self._url}{path}", headers=headers, **kwargs)
        except httpx.HTTPError as error:
            raise RepositorioSupabaseError(f"No se pudo conectar con Supabase: {error}") from error
        if response.status_code >= 400:
            raise RepositorioSupabaseError(
                f"Supabase respondio {response.status_code} en {path}: {response.text[:300]}"
            )
        return response

    # --- catalogo: escritura (scripts de carga y embeddings) --------------------

    def upsert_productos(self, productos: list[dict[str, Any]]) -> None:
        self._request(
            "POST",
            "/rest/v1/productos_perifericos",
            json=productos,
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    def upsert_resenas(self, resenas: list[dict[str, Any]]) -> None:
        self._request(
            "POST",
            "/rest/v1/resenas",
            json=resenas,
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    def actualizar_embedding(self, producto_id: str, embedding: list[float]) -> None:
        self._request(
            "PATCH",
            f"/rest/v1/productos_perifericos?id=eq.{producto_id}",
            json={"embedding": embedding},
            headers={"Prefer": "return=minimal"},
        )

    # --- catalogo: lectura (tools) ------------------------------------------------

    def buscar_productos(
        self,
        categoria: str | None = None,
        precio_min: float | None = None,
        precio_max: float | None = None,
        marcas: list[str] | None = None,
        conexion: list[str] | None = None,
        caracteristicas: list[str] | None = None,
        limite: int = 10,
        solo_con_url: bool = False,
    ) -> list[dict[str, Any]]:
        params: list[tuple[str, str]] = [
            ("select", "id,nombre,marca,categoria,precio,conexion,plataformas,caracteristicas,usos,moneda,imagen_url,url,updated_at"),
            ("limit", str(limite)),
            ("order", "precio.asc"),
        ]
        if categoria:
            params.append(("categoria", f"eq.{categoria}"))
        if precio_min is not None:
            params.append(("precio", f"gte.{precio_min}"))
        if precio_max is not None:
            params.append(("precio", f"lte.{precio_max}"))
        if marcas:
            params.append(("marca", f"in.({','.join(marcas)})"))
        for conector in conexion or []:
            params.append(("conexion", f"cs.{{{conector}}}"))
        for caracteristica in caracteristicas or []:
            params.append(("caracteristicas", f"cs.{{{caracteristica}}}"))
        if solo_con_url:
            params.append(("url", "not.is.null"))
        return self._request("GET", "/rest/v1/productos_perifericos", params=params).json()

    def buscar_semantico(
        self,
        embedding: list[float],
        limite: int = 10,
        categoria: str | None = None,
        precio_min: float | None = None,
        precio_max: float | None = None,
    ) -> list[dict[str, Any]]:
        """Llama a la funcion `buscar_productos_semantico` (pgvector, similitud coseno)."""
        cuerpo = {
            "query_embedding": embedding,
            "match_count": limite,
            "filtro_categoria": categoria,
            "filtro_precio_min": precio_min,
            "filtro_precio_max": precio_max,
        }
        return self._request("POST", "/rest/v1/rpc/buscar_productos_semantico", json=cuerpo).json()

    def obtener_producto_por_id(self, producto_id: str) -> dict[str, Any] | None:
        filas = self._request(
            "GET", "/rest/v1/productos_perifericos", params=[("id", f"eq.{producto_id}"), ("select", "*")]
        ).json()
        return filas[0] if filas else None

    def todos_los_productos(self) -> list[dict[str, Any]]:
        return self._request(
            "GET", "/rest/v1/productos_perifericos", params=[("select", "*"), ("limit", "1000")]
        ).json()

    def obtener_resenas(self, producto_id: str) -> list[dict[str, Any]]:
        return self._request(
            "GET",
            "/rest/v1/resenas",
            params=[("producto_id", f"eq.{producto_id}"), ("select", "texto,calificacion")],
        ).json()

    # --- log de llamadas a tools --------------------------------------------------

    def registrar_llamada(
        self,
        tool_name: str,
        entrada: dict[str, Any],
        salida: Any,
        razon: str,
        exito: bool,
        duracion_ms: int,
        session_id: str | None,
    ) -> None:
        """Inserta una fila en tool_logs. Nunca propaga el error: el log no debe tumbar el chat."""
        try:
            self._request(
                "POST",
                "/rest/v1/tool_logs",
                json={
                    "tool_name": tool_name,
                    "entrada": entrada,
                    "salida": salida,
                    "razon": razon,
                    "exito": exito,
                    "duracion_ms": duracion_ms,
                    "session_id": session_id,
                },
                headers={"Prefer": "return=minimal"},
            )
        except RepositorioSupabaseError as error:
            logger.warning("No se pudo registrar el log de la tool %s: %s", tool_name, error)
