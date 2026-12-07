from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from typing import Any

import httpx

from app.config import Settings


logger = logging.getLogger(__name__)

TITLE_LENGTH = 60
TOKEN_CACHE_SECONDS = 60


@dataclass(frozen=True)
class AuthUser:
    id: str
    email: str | None
    token: str


class SupabaseError(RuntimeError):
    """Fallo al comunicarse con Supabase."""


class SupabaseClient:
    """Auth e historial de conversaciones sobre la API REST de Supabase.

    Todas las consultas usan el token del usuario, asi que las politicas RLS de
    supabase/migrations limitan cada usuario a sus propias conversaciones.
    """

    def __init__(self, settings: Settings, timeout: float = 8.0) -> None:
        self._url = settings.supabase_url
        self._anon_key = settings.supabase_anon_key
        self._http = httpx.Client(timeout=timeout)
        self._token_cache: dict[str, tuple[float, AuthUser]] = {}
        self._lock = Lock()

    def _headers(self, token: str) -> dict[str, str]:
        return {"apikey": self._anon_key, "Authorization": f"Bearer {token}"}

    def _request(self, method: str, path: str, token: str, **kwargs: Any) -> httpx.Response:
        headers = self._headers(token) | kwargs.pop("headers", {})
        try:
            response = self._http.request(method, f"{self._url}{path}", headers=headers, **kwargs)
        except httpx.HTTPError as error:
            raise SupabaseError(f"No se pudo conectar con Supabase: {error}") from error
        if response.status_code >= 400:
            raise SupabaseError(
                f"Supabase respondio {response.status_code} en {path}: {response.text[:200]}"
            )
        return response

    # --- Auth -------------------------------------------------------------

    def verify_token(self, token: str) -> AuthUser | None:
        """Valida el access token con Supabase Auth; devuelve None si no es valido."""
        now = time.monotonic()
        with self._lock:
            cached = self._token_cache.get(token)
            if cached and cached[0] > now:
                return cached[1]
        try:
            response = self._http.get(f"{self._url}/auth/v1/user", headers=self._headers(token))
        except httpx.HTTPError as error:
            raise SupabaseError(f"No se pudo validar la sesion: {error}") from error
        if response.status_code in (401, 403):
            return None
        if response.status_code >= 400:
            raise SupabaseError(f"Supabase Auth respondio {response.status_code}.")
        data = response.json()
        user = AuthUser(id=data["id"], email=data.get("email"), token=token)
        with self._lock:
            self._token_cache[token] = (now + TOKEN_CACHE_SECONDS, user)
        return user

    # --- Historial --------------------------------------------------------

    def save_exchange(
        self,
        user: AuthUser,
        conversation_id: str,
        user_text: str,
        assistant_text: str,
        payload: dict[str, Any],
    ) -> None:
        """Guarda el mensaje del usuario y la respuesta del agente."""
        title = user_text.strip().replace("\n", " ")
        if len(title) > TITLE_LENGTH:
            title = title[: TITLE_LENGTH - 1].rstrip() + "…"
        # Crea la conversacion si no existe; si ya existe solo actualiza la fecha.
        self._request(
            "POST",
            "/rest/v1/conversations",
            user.token,
            json={"id": conversation_id, "title": title},
            headers={"Prefer": "resolution=ignore-duplicates,return=minimal"},
        )
        self._request(
            "PATCH",
            f"/rest/v1/conversations?id=eq.{conversation_id}",
            user.token,
            json={"updated_at": datetime.now(timezone.utc).isoformat()},
            headers={"Prefer": "return=minimal"},
        )
        self._request(
            "POST",
            "/rest/v1/messages",
            user.token,
            json=[
                {"conversation_id": conversation_id, "role": "user", "content": user_text},
                {
                    "conversation_id": conversation_id,
                    "role": "assistant",
                    "content": assistant_text,
                    "payload": payload,
                },
            ],
            headers={"Prefer": "return=minimal"},
        )

    def list_conversations(self, user: AuthUser, limit: int = 50) -> list[dict[str, Any]]:
        response = self._request(
            "GET",
            "/rest/v1/conversations",
            user.token,
            params={
                "select": "id,title,created_at,updated_at",
                "order": "updated_at.desc",
                "limit": str(limit),
            },
        )
        return response.json()

    def list_messages(self, user: AuthUser, conversation_id: str) -> list[dict[str, Any]]:
        response = self._request(
            "GET",
            "/rest/v1/messages",
            user.token,
            params={
                "select": "role,content,payload,created_at",
                "conversation_id": f"eq.{conversation_id}",
                "order": "created_at.asc,id.asc",
            },
        )
        return response.json()

    def delete_conversation(self, user: AuthUser, conversation_id: str) -> None:
        self._request(
            "DELETE",
            f"/rest/v1/conversations?id=eq.{conversation_id}",
            user.token,
            headers={"Prefer": "return=minimal"},
        )
