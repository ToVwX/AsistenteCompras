from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(default="default", min_length=1, max_length=100)


class TTSRequest(BaseModel):
    # El servidor recorta a TTS_MAX_CHARS; este limite solo evita cuerpos enormes.
    text: str = Field(min_length=1, max_length=8000)


class ProductCard(BaseModel):
    """Producto recomendado que la interfaz muestra como tarjeta."""

    id: str | None = None
    nombre: str
    marca: str | None = None
    tipo: str | None = None
    imagen_url: str | None = None
    precio: float | None = None
    moneda: str = "MXN"
    fecha_precio: str | None = None
    url: str | None = None
    motivo: str = Field(description="Por que se recomienda para la peticion del usuario.")
    caracteristicas: list[str] = Field(default_factory=list)
    puntuacion: float | None = Field(default=None, ge=0, le=1)
    sentimiento: Literal["positivo", "neutral", "negativo"] | None = None
    es_ejemplo: bool = False


class ComparisonProduct(BaseModel):
    id: str | None = None
    nombre: str
    imagen_url: str | None = None
    precio: float | None = None
    moneda: str = "MXN"
    valores: dict[str, str] = Field(
        default_factory=dict,
        description="Valor de cada criterio, con las mismas claves de 'criterios'.",
    )


class ComparisonView(BaseModel):
    """Resultado del agente comparador para la vista lado a lado."""

    criterios: list[str]
    productos: list[ComparisonProduct] = Field(min_length=2)
    ganador_id: str | None = None
    resumen: str | None = None
    es_ejemplo: bool = False


class ChatResponse(BaseModel):
    response: str
    session_id: str
    tools_used: list[str] = Field(default_factory=list)
    agents_used: list[str] = Field(default_factory=list)
    recommendations: list[ProductCard] = Field(default_factory=list)
    comparison: ComparisonView | None = None
    plan: list[str] = Field(default_factory=list)
    intent: str | None = None
    provider: str


class ResetResponse(BaseModel):
    message: str
    session_id: str


class HealthResponse(BaseModel):
    status: str
    service: str
    provider: str


class ConversationSummary(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class StoredMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
