"""Busqueda de productos en internet (Google Shopping Mexico via Serper.dev).

Lo usa la tool `buscar_en_internet` cuando el catalogo no tiene suficientes productos
reales para lo que pidio el usuario. Precio, enlace e imagen salen tal cual de la busqueda;
categoria, conexion, plataformas, caracteristicas y usos se deducen del titulo con las
mismas reglas del PLN (`app/nlp/extractor.py`), sin LLM, para no inventar datos. Si un
resultado no trae precio o enlace validos, se descarta.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import httpx

from app.nlp.extractor import (
    PLATAFORMAS,
    USOS,
    _valores_presentes,
    extraer_caracteristicas,
    extraer_categoria,
    extraer_conexion,
    extraer_marcas,
    normalizar,
)


URL_SERPER_SHOPPING = "https://google.serper.dev/shopping"

# Palabras con las que se arma la consulta a partir de los valores canonicos.
PALABRAS_CATEGORIA = {
    "audifonos": "audífonos", "teclado": "teclado", "mouse": "mouse", "monitor": "monitor",
    "webcam": "cámara web", "microfono": "micrófono", "control": "control", "bocinas": "bocina",
}
PALABRAS_CONEXION = {
    "inalambrico": "inalámbrico", "bluetooth": "bluetooth", "cable": "alámbrico", "usb": "usb",
    "3.5mm": "3.5mm",
}
PALABRAS_CARACTERISTICA = {
    "rgb": "rgb", "mecanico": "mecánico", "silencioso": "silencioso", "ergonomico": "ergonómico",
    "ligero": "ligero", "cancelacion_ruido": "cancelación de ruido", "microfono": "con micrófono",
    "alta_tasa_refresco": "144hz", "4k": "4k", "1440p": "1440p", "1080p": "1080p",
    "programable": "programable", "compacto": "compacto", "iluminacion": "rgb",
}
PALABRAS_PLATAFORMA = {
    "xbox": "xbox", "playstation": "ps5", "switch": "nintendo switch", "mac": "mac",
    "celular": "celular",
}
PALABRAS_USO = {"gaming": "gamer", "streaming": "streaming"}

# Accesorios (al inicio del titulo) y productos usados: no son lo que el usuario pidio.
_ACCESORIO = re.compile(
    r"^(?:\S+\s+){0,2}(?:fundas?|estuches?|repuestos?|refacci\w*|keycaps?|almohadillas?|"
    r"protectore?s?|skins?|soportes? para|bases? para|adaptador(?:es)? (?:de|para)|"
    r"mouse ?pads?|alfombrillas?|cables? (?:de|para))\b"
)
_USADO = re.compile(r"\b(?:usad[oa]s?|reacondicionad[oa]s?|seminuev[oa]s?|open box|renewed)\b")
_MONEDA_EXTRANJERA = re.compile(r"\b(?:us\$|usd|eur|€)", re.IGNORECASE)
# Plataforma "pc" por defecto: todo periferico de esta lista funciona en una computadora.
_CATEGORIAS_PC = {"audifonos", "teclado", "mouse", "monitor", "webcam", "microfono", "bocinas"}


class BusquedaWebError(RuntimeError):
    """Serper no respondio o respondio algo que no se pudo interpretar."""


def construir_consulta(
    categoria: str,
    marcas: list[str] | None = None,
    conexion: list[str] | None = None,
    caracteristicas: list[str] | None = None,
    plataforma: str | None = None,
    usos: list[str] | None = None,
) -> str:
    partes = [PALABRAS_CATEGORIA.get(categoria, categoria)]
    partes += [PALABRAS_CARACTERISTICA[c] for c in caracteristicas or [] if c in PALABRAS_CARACTERISTICA]
    partes += [PALABRAS_CONEXION[c] for c in conexion or [] if c in PALABRAS_CONEXION]
    partes += [PALABRAS_USO[u] for u in usos or [] if u in PALABRAS_USO]
    if plataforma in PALABRAS_PLATAFORMA:
        partes.append(PALABRAS_PLATAFORMA[plataforma])
    if marcas and len(marcas) == 1:
        partes.append(marcas[0])
    return " ".join(dict.fromkeys(partes))


def buscar_serper(consulta: str, api_key: str, timeout: float) -> list[dict[str, Any]]:
    """Resultados de Google Shopping Mexico para la consulta, en el orden de Google."""
    try:
        respuesta = httpx.post(
            URL_SERPER_SHOPPING,
            json={"q": consulta, "gl": "mx", "hl": "es-419"},
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            timeout=timeout,
        )
    except httpx.HTTPError as error:
        raise BusquedaWebError(f"No se pudo conectar con Serper: {type(error).__name__}") from error
    if respuesta.status_code >= 400:
        raise BusquedaWebError(f"Serper respondio {respuesta.status_code}: {respuesta.text[:200]}")
    try:
        return list(respuesta.json().get("shopping") or [])
    except ValueError as error:
        raise BusquedaWebError("Serper devolvio una respuesta que no es JSON.") from error


def parsear_precio(texto: Any) -> float | None:
    """'$1,899.00', 'MXN 1,899', '$1.899,00' -> 1899.0. None si no es un precio en pesos."""
    if isinstance(texto, (int, float)):
        return float(texto) if texto > 0 else None
    if not isinstance(texto, str) or _MONEDA_EXTRANJERA.search(texto):
        return None
    match = re.search(r"\d[\d.,]*", texto)
    if not match:
        return None
    cifra = match.group(0).rstrip(".,")
    if "," in cifra and "." in cifra:
        if cifra.rfind(".") > cifra.rfind(","):
            cifra = cifra.replace(",", "")
        else:
            cifra = cifra.replace(".", "").replace(",", ".")
    elif "," in cifra or "." in cifra:
        separador = "," if "," in cifra else "."
        enteros, _, decimales = cifra.rpartition(separador)
        if len(decimales) == 3:  # 1,899 o 1.899: separador de miles.
            cifra = cifra.replace(separador, "")
        else:
            cifra = enteros.replace(separador, "").replace("." if separador == "," else ",", "") + "." + decimales
    try:
        valor = float(cifra)
    except ValueError:
        return None
    return valor if valor > 0 else None


def _es_http(url: Any) -> bool:
    return isinstance(url, str) and url.startswith(("https://", "http://"))


def _slug(texto: str, largo: int = 60) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalizar(texto)).strip("-")[:largo].rstrip("-")


def clave_modelo(producto: dict[str, Any]) -> str:
    """Identifica el mismo modelo vendido en distintas tiendas: marca + tokens con digitos
    (k2, g502, 27up650). Sin numeros de modelo se usa el id."""
    tokens = re.findall(r"[a-z0-9]+", normalizar(producto["nombre"]))
    modelo = sorted({t for t in tokens if re.search(r"\d", t) and not re.fullmatch(r"\d+(?:gb|hz|mm|w)?", t)})
    return f"{producto['marca']}:{'-'.join(modelo)}" if modelo else producto["id"]


def a_producto(resultado: dict[str, Any], categoria_pedida: str, posicion: int = 0) -> dict[str, Any] | None:
    """Convierte un resultado de Google Shopping en un Producto del contrato (o None)."""
    titulo = str(resultado.get("title") or "").strip()
    precio = parsear_precio(resultado.get("price"))
    url = resultado.get("link")
    if not titulo or precio is None or not _es_http(url):
        return None
    texto = normalizar(titulo)
    if _ACCESORIO.search(texto) or _USADO.search(texto):
        return None
    categoria = extraer_categoria(texto)
    if categoria is not None and categoria != categoria_pedida:
        return None
    categoria = categoria_pedida
    marcas = extraer_marcas(texto)
    marca = marcas[0] if marcas else (re.findall(r"[a-z0-9]+", texto) or ["generico"])[0]
    plataformas = _valores_presentes(texto, PLATAFORMAS)
    if "switch" in plataformas and categoria == "teclado" and "nintendo" not in texto:
        plataformas.remove("switch")  # En teclados, "switch" es el interruptor de la tecla.
    if categoria in _CATEGORIAS_PC and "pc" not in plataformas:
        plataformas.insert(0, "pc")
    imagen = resultado.get("imageUrl")
    return {
        "id": f"web-{_slug(titulo)}",
        "nombre": titulo[:120],
        "marca": marca,
        "categoria": categoria,
        "precio": round(precio, 2),
        "moneda": "MXN",
        "conexion": extraer_conexion(texto),
        "plataformas": plataformas,
        "caracteristicas": extraer_caracteristicas(texto, categoria)[0],
        "usos": _valores_presentes(texto, USOS),
        "imagen_url": imagen if _es_http(imagen) else None,
        "url": url,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        # Solo para ordenar; se quitan antes de guardar y de responder.
        "_rating": float(resultado.get("rating") or 0),
        "_num_resenas": int(resultado.get("ratingCount") or 0),
        "_posicion": posicion,
    }


def ordenar_y_elegir(
    candidatos: list[dict[str, Any]],
    caracteristicas: list[str] | None,
    usos: list[str] | None,
    limite: int,
) -> list[dict[str, Any]]:
    """Los mejores `limite` modelos distintos: primero los que cumplen mas caracteristicas y
    usos pedidos, luego los mejor calificados (con al menos 5 opiniones), luego el orden de Google."""
    deseadas, usos_pedidos = set(caracteristicas or []), set(usos or [])

    def clave(p: dict[str, Any]) -> tuple:
        coincidencias = len(deseadas & set(p["caracteristicas"])) + len(usos_pedidos & set(p["usos"]))
        calificacion = p["_rating"] if p["_num_resenas"] >= 5 else 0.0
        return (-coincidencias, -calificacion, p["_posicion"])

    elegidos, vistos = [], set()
    for producto in sorted(candidatos, key=clave):
        modelo = clave_modelo(producto)
        if modelo in vistos or producto["id"] in vistos:
            continue
        vistos |= {modelo, producto["id"]}
        elegidos.append(producto)
        if len(elegidos) == limite:
            break
    return elegidos


def sin_campos_internos(producto: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in producto.items() if not k.startswith("_")}
