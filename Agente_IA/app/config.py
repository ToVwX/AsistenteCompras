from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


project_root = Path(__file__).resolve().parents[1]
load_dotenv(project_root / ".env")

# Compatibilidad con el agente anterior del mismo workspace. El proyecto puede
# estar directamente en el workspace o dentro de una carpeta adicional.
if not (os.getenv("GROQ_API_KEY") or os.getenv("API_KEY_GROQ")):
    legacy_env = next(
        (
            parent / "Mi primer ia" / ".env"
            for parent in project_root.parents
            if (parent / "Mi primer ia" / ".env").exists()
        ),
        None,
    )
    if legacy_env is not None:
        load_dotenv(legacy_env, override=False)


def _default_provider() -> str:
    has_key = bool(os.getenv("GROQ_API_KEY") or os.getenv("API_KEY_GROQ"))
    return "groq" if has_key else "mock"


def _env_list(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "")
    return tuple(item.strip().rstrip("/") for item in raw.split(",") if item.strip())


def _env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "si", "yes"}


@dataclass(frozen=True)
class Settings:
    """Configuracion obtenida de variables de entorno."""

    provider: str = os.getenv("AGENT_PROVIDER", _default_provider()).strip().lower()
    groq_api_key: str | None = os.getenv("GROQ_API_KEY") or os.getenv("API_KEY_GROQ")
    groq_model: str | None = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
    max_output_tokens: int = int(os.getenv("GROQ_MAX_OUTPUT_TOKENS", "500"))
    max_history_messages: int = int(os.getenv("MAX_HISTORY_MESSAGES", "12"))
    planner_algorithm: str = os.getenv("PLANIFICADOR", "bfs").strip().lower()

    # Voz de ElevenLabs. Sin clave, la interfaz usa la voz del navegador.
    elevenlabs_api_key: str | None = os.getenv("ELEVENLABS_API_KEY") or None
    elevenlabs_voice_id: str = os.getenv("ELEVENLABS_VOICE_ID", "OTSj1sNdhDt4uHjiInem").strip()
    elevenlabs_model: str = os.getenv("ELEVENLABS_MODEL", "eleven_flash_v2_5").strip()
    tts_max_chars: int = int(os.getenv("TTS_MAX_CHARS", "2500"))

    # Supabase Auth e historial. Solo se usa la clave publica (anon); nunca la service_role.
    supabase_url: str | None = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/") or None
    supabase_anon_key: str | None = os.getenv("SUPABASE_ANON_KEY") or None
    auth_required: bool = _env_bool("AUTH_REQUIRED")

    # Origenes permitidos cuando la interfaz se sirve desde otro dominio (Cloud Run).
    cors_origins: tuple[str, ...] = _env_list("CORS_ORIGINS")
    # URL publica del API que usa la interfaz; vacio significa el mismo origen.
    api_base_url: str = os.getenv("API_BASE_URL", "").strip().rstrip("/")

    # Servidor MCP (Persona B). Vacio = el Coordinador usa el catalogo local
    # (ServidorToolsLocal) en vez de ClienteMCP.
    mcp_server_url: str | None = (os.getenv("MCP_SERVER_URL") or "").strip() or None
    mcp_client_timeout_seconds: float = float(os.getenv("MCP_CLIENT_TIMEOUT_SECONDS", "10"))

    @property
    def supabase_enabled(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key)

    @property
    def tts_enabled(self) -> bool:
        return bool(self.elevenlabs_api_key and self.elevenlabs_voice_id)

    def validate(self) -> None:
        if self.provider not in {"mock", "groq"}:
            raise ValueError("AGENT_PROVIDER debe ser 'mock' o 'groq'.")
        if self.planner_algorithm not in {"bfs", "dfs"}:
            raise ValueError("PLANIFICADOR debe ser 'bfs' o 'dfs'.")
        if self.max_history_messages < 2:
            raise ValueError("MAX_HISTORY_MESSAGES debe ser igual o mayor que 2.")
        if not 64 <= self.max_output_tokens <= 900:
            raise ValueError("GROQ_MAX_OUTPUT_TOKENS debe estar entre 64 y 900.")
        if self.provider == "groq" and not self.groq_api_key:
            raise ValueError("Falta GROQ_API_KEY para usar AGENT_PROVIDER=groq.")
        if self.provider == "groq" and not self.groq_model:
            raise ValueError("Falta GROQ_MODEL para usar AGENT_PROVIDER=groq.")
        if self.auth_required and not self.supabase_enabled:
            raise ValueError(
                "AUTH_REQUIRED=true necesita SUPABASE_URL y SUPABASE_ANON_KEY."
            )


settings = Settings()
