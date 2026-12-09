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
    # Solo los traen los productos reales de Supabase; el catalogo de ejemplo los deja vacios.
    moneda: str = "MXN"
    imagen_url: str | None = None
    url: str | None = None
    updated_at: str | None = Field(
        default=None, description="Ultima actualizacion del precio (Supabase). Vacio = producto de ejemplo."
    )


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
    consulta_semantica: str | None = Field(
        default=None,
        description=(
            "Texto libre para ordenar por similitud semantica (RAG) ademas de los filtros "
            "exactos, por ejemplo la peticion original del usuario."
        ),
    )
    solo_con_url: bool = Field(
        default=False,
        description="Solo productos reales: los que tienen enlace a la tienda donde se vio el precio.",
    )
    limite: int = Field(default=10, ge=1, le=50)


class BuscarProductosSalida(BaseModel):
    productos: list[Producto]
    total: int


# --- buscar_en_internet -----------------------------------------------------

class BuscarEnInternetEntrada(BaseModel):
    categoria: str = Field(description="Categoria canonica del periferico.")
    precio_min: float | None = Field(default=None, description="Precio minimo en MXN.")
    precio_max: float | None = Field(default=None, description="Precio maximo en MXN.")
    marcas: list[str] = Field(default_factory=list, description="Marcas aceptadas; vacio = todas.")
    conexion: list[str] = Field(
        default_factory=list, description="Conexiones pedidas; el titulo del producto debe confirmarlas."
    )
    caracteristicas: list[str] = Field(
        default_factory=list, description="Caracteristicas deseadas; ordenan, no descartan."
    )
    plataforma: str | None = Field(default=None, description="Plataforma canonica del usuario.")
    usos: list[str] = Field(default_factory=list, description="Usos pedidos (gaming, oficina...).")
    limite: int = Field(default=3, ge=1, le=10)


class BuscarEnInternetSalida(BaseModel):
    productos: list[Producto] = Field(
        description="Productos con precio, enlace e imagen tomados de la busqueda; ya guardados en el catalogo."
    )
    total: int
    aviso: str | None = Field(
        default=None, description="Por que no hubo resultados (sin API key, error de red...)."
    )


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


# --- analizar_peticion (PLN) -------------------------------------------------

class AnalizarPeticionEntrada(BaseModel):
    texto: str = Field(min_length=1, description="Mensaje del usuario en lenguaje natural.")


class AnalizarPeticionSalida(BaseModel):
    categoria: str | None = None
    presupuesto_min: float | None = None
    presupuesto_max: float | None = None
    presupuesto_estricto: bool = False
    marcas: list[str] = Field(default_factory=list)
    conexion: list[str] = Field(default_factory=list)
    plataforma: str | None = None
    usos: list[str] = Field(default_factory=list)
    caracteristicas: list[str] = Field(default_factory=list)
    caracteristicas_excluidas: list[str] = Field(default_factory=list)
    productos_mencionados: list[str] = Field(default_factory=list)


# --- filtrar_presupuesto -----------------------------------------------------

class FiltrarPresupuestoEntrada(BaseModel):
    productos: list[Producto]
    presupuesto_min: float | None = None
    presupuesto_max: float | None = None
    estricto: bool = Field(
        default=False, description="Si es True no se admite el margen de tolerancia."
    )
    tolerancia: float = Field(
        default=1.15, ge=1.0, le=2.0, description="Margen admitido sobre presupuesto_max."
    )


class ProductoDescartado(BaseModel):
    producto_id: str
    motivo: str


class FiltrarPresupuestoSalida(BaseModel):
    dentro: list[Producto]
    con_tolerancia: list[Producto] = Field(
        default_factory=list, description="Exceden presupuesto_max pero dentro de la tolerancia."
    )
    descartados: list[ProductoDescartado] = Field(default_factory=list)


# --- comparar_productos ------------------------------------------------------

class CompararProductosEntrada(BaseModel):
    producto_ids: list[str] = Field(
        min_length=2, description="Ids de al menos dos productos del catalogo a comparar."
    )


class FilaComparacion(BaseModel):
    producto_id: str
    nombre: str
    precio: float
    sentimiento: float = Field(description="Promedio de sentimiento de resenas, entre -1 y 1.")
    etiqueta_sentimiento: str
    calificacion_promedio: float
    caracteristicas: list[str] = Field(default_factory=list)


class CompararProductosSalida(BaseModel):
    filas: list[FilaComparacion] = Field(min_length=2)
    ganador_por_criterio: dict[str, str]
    ganador_id: str
    resumen: str


# Nombre de la tool -> (modelo de entrada, modelo de salida, descripcion).
CONTRATO_TOOLS: dict[str, tuple[type[BaseModel], type[BaseModel], str]] = {
    "buscar_productos": (
        BuscarProductosEntrada,
        BuscarProductosSalida,
        "Busca productos del catalogo que cumplan los filtros indicados.",
    ),
    "buscar_en_internet": (
        BuscarEnInternetEntrada,
        BuscarEnInternetSalida,
        "Busca en Google Shopping Mexico los mejores productos que cumplan los requisitos, con "
        "precio, enlace a la tienda e imagen reales, y los guarda en el catalogo.",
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
    "analizar_peticion": (
        AnalizarPeticionEntrada,
        AnalizarPeticionSalida,
        "Extrae categoria, presupuesto, marcas, conexion, plataforma, usos y caracteristicas "
        "de la peticion en lenguaje natural del usuario (PLN con reglas).",
    ),
    "filtrar_presupuesto": (
        FiltrarPresupuestoEntrada,
        FiltrarPresupuestoSalida,
        "Separa una lista de productos en los que caben en el presupuesto, los que lo exceden "
        "dentro de la tolerancia y los descartados, con el motivo de cada descarte.",
    ),
    "comparar_productos": (
        CompararProductosEntrada,
        CompararProductosSalida,
        "Compara dos o mas productos por precio, resenas y caracteristicas, y senala un ganador.",
    ),
}
