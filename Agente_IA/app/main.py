import json
import logging
from pathlib import Path
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import AIMessage, HumanMessage

from app.agent import AgentResult
from app.config import settings
from app.memory import ConversationMemory
from app.multiagente.coordinador import Coordinador
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationSummary,
    HealthResponse,
    ResetResponse,
    StoredMessage,
    TTSRequest,
)
from app.supabase_client import AuthUser, SupabaseClient, SupabaseError
from app.tts import ElevenLabsTTS, RateLimitExceeded, TTSError


logger = logging.getLogger(__name__)

def _servidor_tools():
    """Servidor MCP real si MCP_SERVER_URL esta configurado; si no, None (catalogo local)."""
    if not settings.mcp_server_url:
        return None
    from mcp_server.cliente import ClienteMCP

    return ClienteMCP(url=settings.mcp_server_url, timeout=settings.mcp_client_timeout_seconds)


settings.validate()
memory = ConversationMemory(max_messages=settings.max_history_messages)
agent = Coordinador(settings=settings, memory=memory, servidor=_servidor_tools())
supabase = SupabaseClient(settings) if settings.supabase_enabled else None
tts = ElevenLabsTTS(settings) if settings.tts_enabled else None
frontend_dir = Path(__file__).resolve().parents[1] / "frontend"

app = FastAPI(
    title="Asistente inteligente de compras de perifericos",
    description="Sistema multiagente de compras de perifericos con interfaz web, historial y Supabase Auth.",
    version="3.0.0",
)
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
app.mount("/static", StaticFiles(directory=frontend_dir), name="static")


def current_user(authorization: str | None = Header(default=None)) -> AuthUser | None:
    """Usuario de Supabase si llega un token valido; None en modo anonimo."""
    if supabase is None:
        return None
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token:
        if settings.auth_required:
            raise HTTPException(status_code=401, detail="Inicia sesion para continuar.")
        return None
    try:
        user = supabase.verify_token(token)
    except SupabaseError as error:
        logger.warning("No se pudo validar el token: %s", error)
        raise HTTPException(status_code=503, detail="No se pudo validar la sesion.") from error
    if user is None:
        raise HTTPException(status_code=401, detail="La sesion expiro. Vuelve a iniciar sesion.")
    return user


def require_user(user: AuthUser | None = Depends(current_user)) -> AuthUser:
    if supabase is None:
        raise HTTPException(status_code=503, detail="El historial no esta configurado.")
    if user is None:
        raise HTTPException(status_code=401, detail="Inicia sesion para ver tu historial.")
    return user


def check_conversation_id(conversation_id: str) -> str:
    try:
        return str(UUID(conversation_id))
    except ValueError as error:
        raise HTTPException(status_code=422, detail="El id de conversacion no es valido.") from error


def memory_key(session_id: str, user: AuthUser | None) -> str:
    # Con sesion iniciada la memoria se aisla por usuario.
    return f"{user.id}:{session_id}" if user else session_id


def load_history_into_memory(user: AuthUser, conversation_id: str, key: str) -> None:
    """Recupera el contexto desde Supabase si el servidor se reinicio."""
    if memory.get(key):
        return
    try:
        stored = supabase.list_messages(user, conversation_id)
    except SupabaseError as error:
        logger.warning("No se pudo cargar el historial: %s", error)
        return
    recent = stored[-settings.max_history_messages:]
    memory.add_many(
        key,
        [
            HumanMessage(content=item["content"])
            if item["role"] == "user"
            else AIMessage(content=item["content"])
            for item in recent
        ],
    )


def response_payload(result: AgentResult) -> dict:
    return {
        "tools_used": result.tools_used,
        "agents_used": result.agents_used,
        "recommendations": [card.model_dump() for card in result.recommendations],
        "comparison": result.comparison.model_dump() if result.comparison else None,
        "plan": result.plan,
        "intent": result.intent,
    }


@app.get("/", include_in_schema=False)
def frontend() -> FileResponse:
    return FileResponse(frontend_dir / "index.html")


@app.get("/config.js", include_in_schema=False)
def frontend_config() -> Response:
    """Configuracion publica de la interfaz. Nunca incluye claves secretas."""
    config = {
        "apiBaseUrl": settings.api_base_url,
        "supabaseUrl": settings.supabase_url or "",
        "supabaseAnonKey": settings.supabase_anon_key or "",
        "authRequired": settings.auth_required,
        "planner": settings.planner_algorithm,
        "ttsEnabled": settings.tts_enabled,
    }
    return Response(
        content=f"window.COMPRATECH_CONFIG = {json.dumps(config)};\n",
        media_type="application/javascript",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="Sistema_ayuda_compras",
        provider=settings.provider,
    )


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, user: AuthUser | None = Depends(current_user)) -> ChatResponse:
    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=422, detail="El mensaje no puede estar vacio.")
    session_id = check_conversation_id(request.session_id) if user else request.session_id
    key = memory_key(session_id, user)
    if user:
        load_history_into_memory(user, session_id, key)
    try:
        result = agent.chat(message=message, session_id=key)
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="El agente no pudo procesar la solicitud.",
        ) from error

    payload = response_payload(result)
    if user:
        try:
            supabase.save_exchange(user, session_id, message, result.response, payload)
        except SupabaseError as error:
            # El chat sigue funcionando aunque el historial no se guarde.
            logger.warning("No se pudo guardar el historial: %s", error)

    return ChatResponse(
        response=result.response,
        session_id=session_id,
        provider=settings.provider,
        **payload,
    )


@app.post("/tts", response_class=Response)
def text_to_speech(
    body: TTSRequest, request: Request, user: AuthUser | None = Depends(current_user)
) -> Response:
    """Lee una respuesta con la voz de ElevenLabs. La clave nunca sale del servidor."""
    if tts is None:
        raise HTTPException(status_code=503, detail="La voz de ElevenLabs no esta configurada.")
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="No hay texto para leer.")
    client_id = user.id if user else (request.client.host if request.client else "anonimo")
    try:
        tts.check_rate_limit(client_id)
        audio = tts.synthesize(text)
    except RateLimitExceeded as error:
        raise HTTPException(status_code=429, detail=str(error)) from error
    except TTSError as error:
        logger.warning("ElevenLabs fallo: %s", error)
        raise HTTPException(status_code=502, detail=str(error)) from error
    return Response(content=audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


@app.delete("/sessions/{session_id}", response_model=ResetResponse)
def reset_session(session_id: str, user: AuthUser | None = Depends(current_user)) -> ResetResponse:
    memory.clear(memory_key(session_id, user))
    return ResetResponse(
        message="Memoria de conversacion eliminada.", session_id=session_id
    )


@app.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(user: AuthUser = Depends(require_user)) -> list[ConversationSummary]:
    try:
        rows = supabase.list_conversations(user)
    except SupabaseError as error:
        raise HTTPException(status_code=503, detail="No se pudo leer el historial.") from error
    return [ConversationSummary(**row) for row in rows]


@app.get("/conversations/{conversation_id}/messages", response_model=list[StoredMessage])
def conversation_messages(
    conversation_id: str, user: AuthUser = Depends(require_user)
) -> list[StoredMessage]:
    conversation_id = check_conversation_id(conversation_id)
    try:
        rows = supabase.list_messages(user, conversation_id)
    except SupabaseError as error:
        raise HTTPException(status_code=503, detail="No se pudo leer la conversacion.") from error
    return [StoredMessage(**row) for row in rows]


@app.delete("/conversations/{conversation_id}", response_model=ResetResponse)
def delete_conversation(
    conversation_id: str, user: AuthUser = Depends(require_user)
) -> ResetResponse:
    conversation_id = check_conversation_id(conversation_id)
    try:
        supabase.delete_conversation(user, conversation_id)
    except SupabaseError as error:
        raise HTTPException(status_code=503, detail="No se pudo borrar la conversacion.") from error
    memory.clear(memory_key(conversation_id, user))
    return ResetResponse(message="Conversacion eliminada.", session_id=conversation_id)
