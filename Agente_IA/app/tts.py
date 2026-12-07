from __future__ import annotations

import hashlib
import time
from collections import OrderedDict, defaultdict, deque
from threading import Lock

import httpx

from app.config import Settings


ELEVENLABS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
CACHE_SIZE = 64
# Limite por cliente para que una URL publica no gaste todos los creditos de ElevenLabs.
RATE_LIMIT_REQUESTS = 40
RATE_LIMIT_WINDOW_SECONDS = 600

ERROR_MESSAGES = {
    401: "La clave de ElevenLabs no es valida.",
    402: "La cuenta de ElevenLabs no tiene creditos o su plan no permite esta voz.",
    404: "ElevenLabs no encontro la voz configurada.",
    429: "ElevenLabs alcanzo su limite de uso; intenta en un momento.",
}


class TTSError(RuntimeError):
    """Fallo al generar audio; la interfaz usa la voz del navegador."""


class RateLimitExceeded(TTSError):
    pass


def trim_text(text: str, max_chars: int) -> str:
    """Recorta en el ultimo final de frase antes del limite para no cortar palabras."""
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return cut[: end + 1] if end > max_chars // 2 else cut.rsplit(" ", 1)[0]


class ElevenLabsTTS:
    """Convierte texto en audio MP3 con la voz configurada de ElevenLabs."""

    def __init__(self, settings: Settings, timeout: float = 30.0) -> None:
        self._api_key = settings.elevenlabs_api_key
        self._voice_id = settings.elevenlabs_voice_id
        self._model = settings.elevenlabs_model
        self.max_chars = settings.tts_max_chars
        self._http = httpx.Client(timeout=timeout)
        self._cache: OrderedDict[str, bytes] = OrderedDict()
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check_rate_limit(self, client_id: str) -> None:
        now = time.monotonic()
        with self._lock:
            calls = self._requests[client_id]
            while calls and now - calls[0] > RATE_LIMIT_WINDOW_SECONDS:
                calls.popleft()
            if len(calls) >= RATE_LIMIT_REQUESTS:
                raise RateLimitExceeded("Demasiadas lecturas seguidas; intenta en unos minutos.")
            calls.append(now)

    def synthesize(self, text: str) -> bytes:
        text = trim_text(text, self.max_chars)
        key = hashlib.sha256(f"{self._voice_id}|{self._model}|{text}".encode()).hexdigest()
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]

        try:
            response = self._http.post(
                ELEVENLABS_URL.format(voice_id=self._voice_id),
                params={"output_format": "mp3_44100_128"},
                headers={"xi-api-key": self._api_key, "Accept": "audio/mpeg"},
                json={"text": text, "model_id": self._model},
            )
        except httpx.HTTPError as error:
            raise TTSError(f"No se pudo conectar con ElevenLabs: {error}") from error
        if response.status_code >= 400:
            raise TTSError(
                ERROR_MESSAGES.get(response.status_code, f"ElevenLabs respondio {response.status_code}.")
            )

        audio = response.content
        with self._lock:
            self._cache[key] = audio
            if len(self._cache) > CACHE_SIZE:
                self._cache.popitem(last=False)
        return audio
