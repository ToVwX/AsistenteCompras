"""Contrato de entrada y salida de las tools del servidor MCP (acordado entre A y B).

Persona B implementa estas tools en el servidor MCP; Persona A (agentes) solo depende
de estos modelos. Mientras el servidor no este listo, `servidor_local.py` las implementa
sobre un catalogo JSON de ejemplo con exactamente la misma firma.

Valores canonicos compartidos (mismos que produce app/nlp/extractor.py):
- categoria: audifonos | teclado | mouse | monitor | webcam | microfono | control | bocinas
- conexion: inalambrico | bluetooth | cable | usb | 3.5mm
- plataforma: pc | mac | xbox | playstation | switch | celular
- precios en pesos mexicanos (MXN)
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Producto(BaseModel):
    id: str
    nombre: str
    marca: str
    categoria: str
    precio: float
    conexion: list[str]
    plataformas: list[str]
    caracteristicas: list[str]
    usos: list[str]


# --- buscar_productos -------------------------------------------------------

class BuscarProductosEntrada(BaseModel):
    categoria: str | None = Field(default=None, description="Categoria canonica del periferico.")
    precio_min: float | None = Field(default=None, description="Precio minimo en MXN.")
    precio_max: float | None = Field(default=None, description="Precio maximo en MXN.")
    marcas: list[str] = Field(default_factory=list, description="Marcas aceptadas; vacio = todas.")
    conexion: list[str] = Field(
        default_factory=list, description="El producto debe ofrecer todas estas conexiones."
    )
    caracteristicas: list[str] = Field(
        default_factory=list, description="El producto debe tener todas estas caracteristicas."
    )
    limite: int = Field(default=10, ge=1, le=50)


class BuscarProductosSalida(BaseModel):
    productos: list[Producto]
    total: int


# --- obtener_producto -------------------------------------------------------

class ObtenerProductoEntrada(BaseModel):
    consulta: str = Field(description="Id del producto o nombre aproximado del modelo.")


class ObtenerProductoSalida(BaseModel):
    producto: Producto | None


# --- obtener_resenas --------------------------------------------------------

class Resena(BaseModel):
    texto: str
    calificacion: int = Field(ge=1, le=5)


class ObtenerResenasEntrada(BaseModel):
    producto_id: str


class ObtenerResenasSalida(BaseModel):
    producto_id: str
    resenas: list[Resena]


# --- verificar_compatibilidad -----------------------------------------------

class VerificarCompatibilidadEntrada(BaseModel):
    producto_id: str
    plataforma: str | None = Field(default=None, description="Plataforma canonica del usuario.")
    conexion: list[str] = Field(
        default_factory=list, description="Conexiones que el usuario pidio usar."
    )


class VerificarCompatibilidadSalida(BaseModel):
    producto_id: str
    compatible: bool
    motivo: str


# Nombre de la tool -> (modelo de entrada, modelo de salida, descripcion).
CONTRATO_TOOLS: dict[str, tuple[type[BaseModel], type[BaseModel], str]] = {
    "buscar_productos": (
        BuscarProductosEntrada,
        BuscarProductosSalida,
        "Busca productos del catalogo que cumplan los filtros indicados.",
    ),
    "obtener_producto": (
        ObtenerProductoEntrada,
        ObtenerProductoSalida,
        "Devuelve un producto por id o por nombre aproximado del modelo.",
    ),
    "obtener_resenas": (
        ObtenerResenasEntrada,
        ObtenerResenasSalida,
        "Devuelve las resenas de usuarios de un producto.",
    ),
    "verificar_compatibilidad": (
        VerificarCompatibilidadEntrada,
        VerificarCompatibilidadSalida,
        "Indica si un producto es compatible con la plataforma y conexion del usuario.",
    ),
}
