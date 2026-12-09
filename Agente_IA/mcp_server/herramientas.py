"""Implementacion real de las tools del contrato (`app/multiagente/contratos.py`).

Con Supabase configurado, el catalogo y las resenas viven ahi y `buscar_productos` puede
hacer busqueda semantica (RAG) con pgvector. Sin Supabase (o si falla), cada tool cae al
catalogo local `app/multiagente/catalogo.json`, exactamente como `ServidorToolsLocal`, para
que el chat nunca se quede sin respuesta. Cada llamada se reintenta, se cachea y se registra
(entrada, salida, razon) via `logging_tools.registrar_llamada`.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from app.multiagente.herramientas_comunes import analizar_peticion as _analizar_peticion_pura
from app.multiagente.herramientas_comunes import comparar_productos as _comparar_productos_pura
from app.multiagente.herramientas_comunes import filtrar_presupuesto as _filtrar_presupuesto_pura
from app.nlp.extractor import normalizar
from mcp_server import busqueda_web, catalogo_local
from mcp_server.cache import con_cache, limitar_tokens
from mcp_server.config import mcp_settings
from mcp_server.embeddings import modelo_para_catalogo, texto_producto
from mcp_server.logging_tools import registrar_llamada
from mcp_server.retry import con_reintentos
from mcp_server.supabase_repo import RepositorioSupabase, RepositorioSupabaseError


logger = logging.getLogger(__name__)

CONEXIONES_EQUIVALENTES = {
    "inalambrico": {"inalambrico", "bluetooth"},
    "cable": {"cable", "usb", "3.5mm"},
}
CONSOLAS = {"xbox", "playstation"}

# Productos traidos de internet en este proceso. Si Supabase no esta configurado o falla al
# guardarlos, verificar_compatibilidad y obtener_producto los encuentran aqui.
_productos_web: dict[str, dict[str, Any]] = {}


def _repositorio() -> RepositorioSupabase | None:
    if not mcp_settings.supabase_enabled:
        return None
    try:
        return RepositorioSupabase()
    except RepositorioSupabaseError as error:
        logger.warning("Supabase no disponible, se usa el catalogo local: %s", error)
        return None


def _registrar(nombre: str, entrada: dict[str, Any], salida: Any, razon: str, exito: bool,
                inicio: float, session_id: str | None) -> None:
    duracion_ms = int((time.monotonic() - inicio) * 1000)
    registrar_llamada(nombre, entrada, salida, razon, exito, duracion_ms, session_id)


def _ofrece_conexion(producto: dict[str, Any], conexion: str) -> bool:
    equivalentes = CONEXIONES_EQUIVALENTES.get(conexion, {conexion})
    return bool(equivalentes & set(producto.get("conexion", [])))


def _filtrar_localmente(
    productos: list[dict[str, Any]],
    categoria: str | None = None,
    precio_min: float | None = None,
    precio_max: float | None = None,
    marcas: list[str] | None = None,
    conexion: list[str] | None = None,
    caracteristicas: list[str] | None = None,
) -> list[dict[str, Any]]:
    resultado = []
    for producto in productos:
        if categoria and producto["categoria"] != categoria:
            continue
        if precio_min is not None and producto["precio"] < precio_min:
            continue
        if precio_max is not None and producto["precio"] > precio_max:
            continue
        if marcas and producto["marca"] not in marcas:
            continue
        if conexion and not all(_ofrece_conexion(producto, c) for c in conexion):
            continue
        if caracteristicas and not set(caracteristicas) <= set(producto.get("caracteristicas", [])):
            continue
        resultado.append(producto)
    resultado.sort(key=lambda p: p["precio"])
    return resultado


def _ordenar_por_similitud(
    candidatos: list[dict[str, Any]], consulta: str, limite: int
) -> list[dict[str, Any]]:
    if not candidatos:
        return []
    import numpy as np

    modelo = modelo_para_catalogo(candidatos)
    vectores = modelo.vectorizar([texto_producto(p) for p in candidatos])
    consulta_vec = np.array(modelo.vectorizar_uno(consulta))
    similitudes = vectores @ consulta_vec
    orden = sorted(zip(candidatos, similitudes), key=lambda par: -par[1])
    return [producto for producto, _similitud in orden[:limite]]


# --- buscar_productos (RAG + filtros) ---------------------------------------

def _respaldo_buscar_productos(
    _error: Exception,
    categoria: str | None = None,
    precio_min: float | None = None,
    precio_max: float | None = None,
    marcas: list[str] | None = None,
    conexion: list[str] | None = None,
    caracteristicas: list[str] | None = None,
    consulta_semantica: str | None = None,
    limite: int = 10,
    session_id: str | None = None,
    solo_con_url: bool = False,
) -> dict[str, Any]:
    catalogo = list(catalogo_local.productos_y_resenas()[0].values())
    if solo_con_url:
        catalogo = [p for p in catalogo if p.get("url")]
    if consulta_semantica:
        productos = _ordenar_por_similitud(
            _filtrar_localmente(catalogo, categoria, precio_min, precio_max, marcas, conexion, caracteristicas) or catalogo,
            consulta_semantica,
            limite,
        )
    else:
        productos = _filtrar_localmente(
            catalogo, categoria, precio_min, precio_max, marcas, conexion, caracteristicas
        )[:limite]
    return {"productos": productos, "total": len(productos)}


@con_cache()
@con_reintentos(respaldo=_respaldo_buscar_productos)
def buscar_productos(
    categoria: str | None = None,
    precio_min: float | None = None,
    precio_max: float | None = None,
    marcas: list[str] | None = None,
    conexion: list[str] | None = None,
    caracteristicas: list[str] | None = None,
    consulta_semantica: str | None = None,
    limite: int = 10,
    session_id: str | None = None,
    solo_con_url: bool = False,
) -> dict[str, Any]:
    """Busca productos del catalogo. Con `consulta_semantica` ordena por similitud (RAG);
    sin ella, aplica los filtros exactos (categoria, precio, marca, conexion, caracteristicas).
    Con `solo_con_url` devuelve solo productos reales (con enlace a la tienda)."""
    inicio = time.monotonic()
    entrada = {
        "categoria": categoria, "precio_min": precio_min, "precio_max": precio_max,
        "marcas": marcas or [], "conexion": conexion or [], "caracteristicas": caracteristicas or [],
        "consulta_semantica": consulta_semantica, "limite": limite, "solo_con_url": solo_con_url,
    }
    try:
        repo = _repositorio()
        if repo is not None and consulta_semantica:
            modelo = _modelo_para_supabase(repo)
            vector = modelo.vectorizar_uno(consulta_semantica)
            productos = repo.buscar_semantico(vector, limite, categoria, precio_min, precio_max)
            if solo_con_url:
                productos = [p for p in productos if p.get("url")]
            razon = "busqueda semantica (pgvector) en Supabase"
        elif repo is not None:
            productos = repo.buscar_productos(
                categoria, precio_min, precio_max, marcas, conexion, caracteristicas, limite, solo_con_url
            )
            razon = "filtros exactos en Supabase"
        else:
            catalogo = list(catalogo_local.productos_y_resenas()[0].values())
            if solo_con_url:
                catalogo = [p for p in catalogo if p.get("url")]
            if consulta_semantica:
                candidatos = _filtrar_localmente(
                    catalogo, categoria, precio_min, precio_max, marcas, conexion, caracteristicas
                ) or catalogo
                productos = _ordenar_por_similitud(candidatos, consulta_semantica, limite)
                razon = "busqueda semantica local (respaldo sin Supabase)"
            else:
                productos = _filtrar_localmente(
                    catalogo, categoria, precio_min, precio_max, marcas, conexion, caracteristicas
                )[:limite]
                razon = "filtros exactos en el catalogo local (respaldo sin Supabase)"
        salida = {"productos": productos[:limite], "total": len(productos)}
    except Exception as error:
        _registrar("buscar_productos", entrada, {"error": str(error)}, "fallo", False, inicio, session_id)
        raise
    _registrar("buscar_productos", entrada, salida, razon, True, inicio, session_id)
    return salida


def _modelo_para_supabase(repo: RepositorioSupabase):
    from mcp_server.embeddings import RUTA_MODELO, ModeloEmbeddings

    if RUTA_MODELO.exists():
        return ModeloEmbeddings.cargar()
    logger.warning(
        "Falta %s; corre scripts/generar_embeddings.py. Se ajusta un modelo temporal con el "
        "catalogo de Supabase (la similitud puede no coincidir con embeddings ya guardados).",
        RUTA_MODELO,
    )
    productos = repo.todos_los_productos()
    return modelo_para_catalogo(productos)


# --- buscar_en_internet --------------------------------------------------------

def _respaldo_buscar_en_internet(_error: Exception, *args: Any, **kwargs: Any) -> dict[str, Any]:
    return {"productos": [], "total": 0, "aviso": "No se pudo consultar internet en este momento."}


def _guardar_productos_web(productos: list[dict[str, Any]]) -> None:
    """Guarda en Supabase los productos traidos de internet (con su embedding, si se puede),
    para que la siguiente busqueda igual los tome de la base sin volver a internet."""
    for producto in productos:
        _productos_web[producto["id"]] = producto
    repo = _repositorio()
    if repo is None or not productos:
        return
    filas = [dict(p) for p in productos]
    try:
        modelo = _modelo_para_supabase(repo)
        for fila, vector in zip(filas, modelo.vectorizar([texto_producto(p) for p in filas])):
            fila["embedding"] = vector.tolist()
    except Exception as error:  # noqa: BLE001 - sin embedding igual sirven los filtros exactos
        logger.warning("No se pudo calcular el embedding de los productos de internet: %s", error)
        for fila in filas:
            fila.pop("embedding", None)
    try:
        repo.upsert_productos(filas)
    except RepositorioSupabaseError as error:
        logger.warning("No se pudieron guardar en Supabase los productos de internet: %s", error)


@con_cache()
@con_reintentos(intentos=0, respaldo=_respaldo_buscar_en_internet)
def buscar_en_internet(
    categoria: str,
    precio_min: float | None = None,
    precio_max: float | None = None,
    marcas: list[str] | None = None,
    conexion: list[str] | None = None,
    caracteristicas: list[str] | None = None,
    plataforma: str | None = None,
    usos: list[str] | None = None,
    limite: int = 3,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Busca en Google Shopping Mexico, se queda con los `limite` mejores modelos que cumplen
    categoria, precio, marca y conexion, y los guarda en el catalogo con su enlace e imagen."""
    inicio = time.monotonic()
    entrada = {
        "categoria": categoria, "precio_min": precio_min, "precio_max": precio_max,
        "marcas": marcas or [], "conexion": conexion or [], "caracteristicas": caracteristicas or [],
        "plataforma": plataforma, "usos": usos or [], "limite": limite,
    }
    if not mcp_settings.serper_api_key:
        salida = {"productos": [], "total": 0, "aviso": None}
        _registrar("buscar_en_internet", entrada, salida, "sin SERPER_API_KEY: no se busca en internet",
                   True, inicio, session_id)
        return salida
    try:
        consulta = busqueda_web.construir_consulta(categoria, marcas, conexion, caracteristicas, plataforma, usos)
        resultados = busqueda_web.buscar_serper(
            consulta, mcp_settings.serper_api_key, mcp_settings.web_search_timeout_seconds
        )
        candidatos = [
            producto for posicion, resultado in enumerate(resultados)
            if (producto := busqueda_web.a_producto(resultado, categoria, posicion)) is not None
        ]
        candidatos = _filtrar_localmente(candidatos, categoria, precio_min, precio_max, marcas, conexion)
        elegidos = [
            busqueda_web.sin_campos_internos(p)
            for p in busqueda_web.ordenar_y_elegir(candidatos, caracteristicas, usos, limite)
        ]
        _guardar_productos_web(elegidos)
        salida = {
            "productos": elegidos,
            "total": len(elegidos),
            "aviso": None if elegidos else "No encontre en internet productos que cumplan lo que pides.",
        }
    except Exception as error:
        _registrar("buscar_en_internet", entrada, {"error": str(error)}, "fallo", False, inicio, session_id)
        raise
    _registrar("buscar_en_internet", entrada, {"consulta": consulta, **salida},
               f"Google Shopping Mexico (Serper): {len(resultados)} resultados", True, inicio, session_id)
    return salida


# --- obtener_producto --------------------------------------------------------

def _respaldo_obtener_producto(_error: Exception, consulta: str, session_id: str | None = None) -> dict[str, Any]:
    catalogo = list(catalogo_local.productos_y_resenas()[0].values())
    return {"producto": buscar_producto_por_nombre(catalogo, consulta)}


def buscar_producto_por_nombre(productos: list[dict[str, Any]], consulta: str) -> dict[str, Any] | None:
    """Coincidencia difusa por tokens del nombre/marca (igual que ServidorToolsLocal)."""
    import re

    tokens = set(re.findall(r"[a-z0-9]+", normalizar(consulta)))
    mejor, mejor_puntaje = None, 0.0
    for producto in productos:
        nombre_tokens = set(re.findall(r"[a-z0-9]+", normalizar(f"{producto['marca']} {producto['nombre']}")))
        if not (tokens & nombre_tokens) - {producto["marca"]}:
            continue  # Coincidir solo en la marca no identifica el modelo.
        puntaje = len(tokens & nombre_tokens) / len(tokens) if tokens else 0.0
        if puntaje > mejor_puntaje:
            mejor, mejor_puntaje = producto, puntaje
    return mejor if mejor_puntaje >= 0.5 else None


@con_cache()
@con_reintentos(respaldo=_respaldo_obtener_producto)
def obtener_producto(consulta: str, session_id: str | None = None) -> dict[str, Any]:
    """Devuelve un producto por id exacto o por nombre aproximado del modelo."""
    inicio = time.monotonic()
    entrada = {"consulta": consulta}
    try:
        repo = _repositorio()
        if repo is not None:
            producto = repo.obtener_producto_por_id(consulta) or _productos_web.get(consulta)
            if producto is None:
                producto = buscar_producto_por_nombre(repo.todos_los_productos(), consulta)
            razon = "busqueda en Supabase"
        else:
            catalogo = list(catalogo_local.productos_y_resenas()[0].values())
            productos_por_id = {p["id"]: p for p in catalogo}
            producto = (
                productos_por_id.get(consulta) or _productos_web.get(consulta)
                or buscar_producto_por_nombre(catalogo, consulta)
            )
            razon = "busqueda en el catalogo local (respaldo sin Supabase)"
        salida = {"producto": producto}
    except Exception as error:
        _registrar("obtener_producto", entrada, {"error": str(error)}, "fallo", False, inicio, session_id)
        raise
    _registrar("obtener_producto", entrada, salida, razon, True, inicio, session_id)
    return salida


# --- obtener_resenas ----------------------------------------------------------

def _respaldo_obtener_resenas(_error: Exception, producto_id: str, session_id: str | None = None) -> dict[str, Any]:
    resenas = catalogo_local.productos_y_resenas()[1].get(producto_id, [])
    return {"producto_id": producto_id, "resenas": _recortar_resenas(resenas)}


def _recortar_resenas(resenas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Limita cuantas resenas y cuanto texto de cada una llegan al LLM (costo de tokens)."""
    recortadas = resenas[: mcp_settings.resenas_max_por_producto]
    return [{**r, "texto": limitar_tokens(r["texto"])} for r in recortadas]


@con_cache()
@con_reintentos(respaldo=_respaldo_obtener_resenas)
def obtener_resenas(producto_id: str, session_id: str | None = None) -> dict[str, Any]:
    """Devuelve las resenas de un producto (recortadas para no inflar el costo del LLM)."""
    inicio = time.monotonic()
    entrada = {"producto_id": producto_id}
    try:
        repo = _repositorio()
        if repo is not None:
            resenas = repo.obtener_resenas(producto_id)
            razon = "resenas de Supabase"
        else:
            resenas = catalogo_local.productos_y_resenas()[1].get(producto_id, [])
            razon = "resenas del catalogo local (respaldo sin Supabase)"
        salida = {"producto_id": producto_id, "resenas": _recortar_resenas(resenas)}
    except Exception as error:
        _registrar("obtener_resenas", entrada, {"error": str(error)}, "fallo", False, inicio, session_id)
        raise
    _registrar("obtener_resenas", entrada, salida, razon, True, inicio, session_id)
    return salida


# --- verificar_compatibilidad -------------------------------------------------

def _respaldo_verificar_compatibilidad(
    _error: Exception, producto_id: str, plataforma: str | None = None,
    conexion: list[str] | None = None, session_id: str | None = None,
) -> dict[str, Any]:
    catalogo = catalogo_local.productos_y_resenas()[0]
    producto = catalogo.get(producto_id) or _productos_web.get(producto_id)
    return _evaluar_compatibilidad(producto, producto_id, plataforma, conexion)


def _evaluar_compatibilidad(
    producto: dict[str, Any] | None, producto_id: str, plataforma: str | None, conexion: list[str] | None
) -> dict[str, Any]:
    if producto is None:
        return {"producto_id": producto_id, "compatible": False, "motivo": "Producto no encontrado."}
    conexion = conexion or []
    compatible, motivo = True, "Sin restricciones de plataforma o conexion."
    if plataforma and plataforma not in producto.get("plataformas", []):
        compatible = False
        motivo = f"El fabricante no indica compatibilidad con {plataforma}."
    elif faltantes := [c for c in conexion if not _ofrece_conexion(producto, c)]:
        compatible = False
        motivo = f"No ofrece conexion {', '.join(faltantes)}."
    elif (
        plataforma in CONSOLAS
        and producto.get("categoria") == "audifonos"
        and "inalambrico" in conexion
        and "inalambrico" not in producto.get("conexion", [])
    ):
        compatible = False
        motivo = f"{plataforma} no acepta audio Bluetooth generico; necesita enlace propio."
    elif plataforma:
        motivo = f"Compatible con {plataforma} segun la ficha del fabricante."
    return {"producto_id": producto_id, "compatible": compatible, "motivo": motivo}


@con_cache()
@con_reintentos(respaldo=_respaldo_verificar_compatibilidad)
def verificar_compatibilidad(
    producto_id: str, plataforma: str | None = None, conexion: list[str] | None = None,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Indica si un producto es compatible con la plataforma y conexion del usuario."""
    inicio = time.monotonic()
    entrada = {"producto_id": producto_id, "plataforma": plataforma, "conexion": conexion or []}
    try:
        repo = _repositorio()
        if repo is not None:
            producto = repo.obtener_producto_por_id(producto_id) or _productos_web.get(producto_id)
            razon = "ficha de Supabase"
        else:
            producto = catalogo_local.productos_y_resenas()[0].get(producto_id) or _productos_web.get(producto_id)
            razon = "ficha del catalogo local (respaldo sin Supabase)"
        salida = _evaluar_compatibilidad(producto, producto_id, plataforma, conexion)
    except Exception as error:
        _registrar("verificar_compatibilidad", entrada, {"error": str(error)}, "fallo", False, inicio, session_id)
        raise
    _registrar("verificar_compatibilidad", entrada, salida, razon, True, inicio, session_id)
    return salida


# --- analizar_peticion (PLN) --------------------------------------------------

def _respaldo_analizar_peticion(_error: Exception, texto: str, session_id: str | None = None) -> dict[str, Any]:
    return _analizar_peticion_pura(texto)


@con_cache()
@con_reintentos(respaldo=_respaldo_analizar_peticion)
def analizar_peticion(texto: str, session_id: str | None = None) -> dict[str, Any]:
    """PLN con reglas: categoria, presupuesto, marcas, conexion, plataforma, uso y caracteristicas."""
    inicio = time.monotonic()
    entrada = {"texto": texto}
    try:
        salida = _analizar_peticion_pura(texto)
    except Exception as error:
        _registrar("analizar_peticion", entrada, {"error": str(error)}, "fallo", False, inicio, session_id)
        raise
    _registrar("analizar_peticion", entrada, salida, "extractor con expresiones regulares (PLN)", True, inicio, session_id)
    return salida


# --- filtrar_presupuesto ------------------------------------------------------

def _respaldo_filtrar_presupuesto(
    _error: Exception, productos: list[dict[str, Any]], presupuesto_min: float | None = None,
    presupuesto_max: float | None = None, estricto: bool = False, tolerancia: float = 1.15,
    session_id: str | None = None,
) -> dict[str, Any]:
    return _filtrar_presupuesto_pura(productos, presupuesto_min, presupuesto_max, estricto, tolerancia)


@con_reintentos(respaldo=_respaldo_filtrar_presupuesto)
def filtrar_presupuesto(
    productos: list[dict[str, Any]],
    presupuesto_min: float | None = None,
    presupuesto_max: float | None = None,
    estricto: bool = False,
    tolerancia: float = 1.15,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Separa productos en dentro / con_tolerancia (15% por defecto) / descartados."""
    inicio = time.monotonic()
    entrada = {
        "productos": [p.get("id") for p in productos], "presupuesto_min": presupuesto_min,
        "presupuesto_max": presupuesto_max, "estricto": estricto, "tolerancia": tolerancia,
    }
    try:
        salida = _filtrar_presupuesto_pura(productos, presupuesto_min, presupuesto_max, estricto, tolerancia)
    except Exception as error:
        _registrar("filtrar_presupuesto", entrada, {"error": str(error)}, "fallo", False, inicio, session_id)
        raise
    _registrar("filtrar_presupuesto", entrada, salida, "reglas de presupuesto con tolerancia", True, inicio, session_id)
    return salida


# --- comparar_productos -------------------------------------------------------

def _respaldo_comparar_productos(
    _error: Exception, producto_ids: list[str], session_id: str | None = None
) -> dict[str, Any]:
    catalogo, resenas = catalogo_local.productos_y_resenas()
    productos = [catalogo[pid] for pid in producto_ids if pid in catalogo]
    if len(productos) < 2:
        raise ValueError("Se necesitan al menos dos productos validos del catalogo para comparar.")
    return _comparar_productos_pura(productos, {pid: resenas.get(pid, []) for pid in producto_ids})


@con_cache()
@con_reintentos(respaldo=_respaldo_comparar_productos)
def comparar_productos(producto_ids: list[str], session_id: str | None = None) -> dict[str, Any]:
    """Compara dos o mas productos por precio, resenas y caracteristicas."""
    inicio = time.monotonic()
    entrada = {"producto_ids": producto_ids}
    try:
        repo = _repositorio()
        if repo is not None:
            productos = [repo.obtener_producto_por_id(pid) for pid in producto_ids]
            productos = [p for p in productos if p is not None]
            resenas = {pid: repo.obtener_resenas(pid) for pid in producto_ids}
            razon = "catalogo y resenas de Supabase"
        else:
            catalogo, resenas_locales = catalogo_local.productos_y_resenas()
            productos = [catalogo[pid] for pid in producto_ids if pid in catalogo]
            resenas = {pid: resenas_locales.get(pid, []) for pid in producto_ids}
            razon = "catalogo y resenas locales (respaldo sin Supabase)"
        if len(productos) < 2:
            raise ValueError("Se necesitan al menos dos productos validos del catalogo para comparar.")
        salida = _comparar_productos_pura(productos, resenas)
    except Exception as error:
        _registrar("comparar_productos", entrada, {"error": str(error)}, "fallo", False, inicio, session_id)
        raise
    _registrar("comparar_productos", entrada, salida, razon, True, inicio, session_id)
    return salida
