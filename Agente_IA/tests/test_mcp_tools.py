"""Pruebas de las tools del servidor MCP (mcp_server/) y de su infraestructura: cache,
reintentos/respaldo y limite de tokens. Corren sin Supabase ni red: usan el catalogo local
`app/multiagente/catalogo.json`, igual que `ServidorToolsLocal`.
"""

import os

os.environ["AGENT_PROVIDER"] = "mock"
os.environ["MCP_LOG_TOOL_CALLS"] = "false"

import pytest

import dataclasses

from app.multiagente.contratos import CONTRATO_TOOLS
from mcp_server import herramientas
from mcp_server.cache import CacheTTL, con_cache, limitar_tokens
from mcp_server.retry import con_reintentos


def _validar(nombre: str, salida: dict) -> dict:
    """Valida una salida de tool contra el contrato acordado (como hace server.py)."""
    _entrada, salida_modelo, _descripcion = CONTRATO_TOOLS[nombre]
    return salida_modelo.model_validate(salida).model_dump()


_TOOLS_CON_CACHE = (
    "buscar_productos", "obtener_producto", "obtener_resenas",
    "verificar_compatibilidad", "analizar_peticion", "comparar_productos",
)


@pytest.fixture(autouse=True)
def _cache_limpia() -> None:
    """Las tools cachean por argumentos; sin esto, un test podria leer el resultado de otro
    (por ejemplo, con distintos settings de resenas/tokens pero el mismo producto_id)."""
    for nombre in _TOOLS_CON_CACHE:
        getattr(herramientas, nombre).cache.limpiar()


# --- buscar_productos (RAG + filtros) ----------------------------------------

def test_buscar_productos_filtros_exactos() -> None:
    salida = _validar("buscar_productos", herramientas.buscar_productos(
        categoria="teclado", precio_max=1000, limite=10
    ))
    assert salida["total"] >= 1
    assert all(p["categoria"] == "teclado" for p in salida["productos"])
    assert all(p["precio"] <= 1000 for p in salida["productos"])


def test_buscar_productos_busqueda_semantica_ordena_por_relevancia() -> None:
    salida = _validar("buscar_productos", herramientas.buscar_productos(
        consulta_semantica="teclado mecanico silencioso para programar", limite=3
    ))
    assert len(salida["productos"]) == 3
    assert all(p["categoria"] == "teclado" for p in salida["productos"])


def test_buscar_productos_sin_resultados_devuelve_lista_vacia() -> None:
    salida = _validar("buscar_productos", herramientas.buscar_productos(
        categoria="teclado", precio_max=1
    ))
    assert salida == {"productos": [], "total": 0}


# --- obtener_producto ---------------------------------------------------------

def test_obtener_producto_por_id_exacto() -> None:
    salida = _validar("obtener_producto", herramientas.obtener_producto(consulta="mou-002"))
    assert salida["producto"]["nombre"] == "Logitech G305 Lightspeed"


def test_obtener_producto_por_nombre_aproximado() -> None:
    salida = _validar("obtener_producto", herramientas.obtener_producto(consulta="G305"))
    assert salida["producto"]["id"] == "mou-002"


def test_obtener_producto_no_acepta_solo_la_marca() -> None:
    salida = _validar("obtener_producto", herramientas.obtener_producto(consulta="logitech"))
    assert salida["producto"] is None


# --- obtener_resenas: limite de tokens / costo del LLM ------------------------

def test_obtener_resenas_respeta_el_maximo_por_producto(monkeypatch) -> None:
    monkeypatch.setattr(herramientas, "mcp_settings", dataclasses.replace(
        herramientas.mcp_settings, resenas_max_por_producto=2
    ))
    salida = _validar("obtener_resenas", herramientas.obtener_resenas(producto_id="aud-001"))
    assert len(salida["resenas"]) == 2


def test_obtener_resenas_recorta_texto_largo(monkeypatch) -> None:
    import mcp_server.cache as cache_mod

    nuevos_settings = dataclasses.replace(herramientas.mcp_settings, tool_text_token_limit=3)  # ~12 caracteres
    monkeypatch.setattr(herramientas, "mcp_settings", nuevos_settings)
    monkeypatch.setattr(cache_mod, "mcp_settings", nuevos_settings)
    salida = _validar("obtener_resenas", herramientas.obtener_resenas(producto_id="aud-001"))
    assert all(len(r["texto"]) <= 13 for r in salida["resenas"])
    assert salida["resenas"][0]["texto"].endswith("…")


# --- verificar_compatibilidad --------------------------------------------------

def test_verificar_compatibilidad_rechaza_bluetooth_en_xbox() -> None:
    salida = _validar("verificar_compatibilidad", herramientas.verificar_compatibilidad(
        producto_id="aud-006", plataforma="xbox", conexion=["bluetooth"]
    ))
    assert salida["compatible"] is False


def test_verificar_compatibilidad_producto_inexistente() -> None:
    salida = _validar("verificar_compatibilidad", herramientas.verificar_compatibilidad(
        producto_id="no-existe"
    ))
    assert salida["compatible"] is False
    assert "no encontrado" in salida["motivo"].lower()


# --- analizar_peticion (PLN) ---------------------------------------------------

def test_analizar_peticion_extrae_requisitos() -> None:
    salida = _validar("analizar_peticion", herramientas.analizar_peticion(
        texto="Busco un teclado mecanico silencioso para programar, presupuesto 1800 pesos"
    ))
    assert salida["categoria"] == "teclado"
    assert salida["presupuesto_max"] == 1800
    assert set(salida["caracteristicas"]) == {"mecanico", "silencioso"}


# --- filtrar_presupuesto -------------------------------------------------------

def test_filtrar_presupuesto_separa_tolerancia_y_descartados() -> None:
    productos = [
        {"id": "a", "nombre": "A", "marca": "x", "categoria": "mouse", "precio": 500,
         "conexion": [], "plataformas": [], "caracteristicas": [], "usos": []},
        {"id": "b", "nombre": "B", "marca": "x", "categoria": "mouse", "precio": 1100,
         "conexion": [], "plataformas": [], "caracteristicas": [], "usos": []},
        {"id": "c", "nombre": "C", "marca": "x", "categoria": "mouse", "precio": 5000,
         "conexion": [], "plataformas": [], "caracteristicas": [], "usos": []},
    ]
    salida = _validar("filtrar_presupuesto", herramientas.filtrar_presupuesto(
        productos=productos, presupuesto_max=1000
    ))
    assert [p["id"] for p in salida["dentro"]] == ["a"]
    assert [p["id"] for p in salida["con_tolerancia"]] == ["b"]  # 1100 <= 1000*1.15
    assert [d["producto_id"] for d in salida["descartados"]] == ["c"]


def test_filtrar_presupuesto_estricto_no_admite_tolerancia() -> None:
    productos = [{"id": "b", "nombre": "B", "marca": "x", "categoria": "mouse", "precio": 1100,
                  "conexion": [], "plataformas": [], "caracteristicas": [], "usos": []}]
    salida = herramientas.filtrar_presupuesto(productos=productos, presupuesto_max=1000, estricto=True)
    assert salida["con_tolerancia"] == []
    assert salida["descartados"][0]["producto_id"] == "b"


# --- comparar_productos --------------------------------------------------------

def test_comparar_productos_estructura_y_ganador() -> None:
    salida = _validar("comparar_productos", herramientas.comparar_productos(
        producto_ids=["mou-001", "mou-002"]
    ))
    assert len(salida["filas"]) == 2
    assert salida["ganador_id"] in {"mou-001", "mou-002"}
    assert set(salida["ganador_por_criterio"]) == {"precio", "resenas"}


def test_comparar_productos_falla_con_un_solo_id_valido() -> None:
    with pytest.raises(ValueError):
        herramientas.comparar_productos(producto_ids=["mou-001", "no-existe"])


# --- infraestructura: cache, reintentos/respaldo, limite de tokens ------------

def test_cache_evita_llamadas_repetidas() -> None:
    llamadas = []

    @con_cache(CacheTTL(ttl_segundos=60, max_entradas=10))
    def sumar(a: int, b: int) -> int:
        llamadas.append((a, b))
        return a + b

    assert sumar(1, 2) == 3
    assert sumar(1, 2) == 3
    assert sumar(2, 3) == 5
    assert llamadas == [(1, 2), (2, 3)]


def test_reintentos_usa_respaldo_tras_agotar_intentos() -> None:
    intentos_hechos = []

    def respaldo(error, x):
        return f"respaldo tras {error} con x={x}"

    @con_reintentos(intentos=2, espera_inicial=0, respaldo=respaldo)
    def siempre_falla(x: int) -> int:
        intentos_hechos.append(x)
        raise RuntimeError("fallo simulado")

    resultado = siempre_falla(7)
    assert resultado == "respaldo tras fallo simulado con x=7"
    assert intentos_hechos == [7, 7, 7]  # 1 intento + 2 reintentos


def test_reintentos_propaga_si_no_hay_respaldo() -> None:
    @con_reintentos(intentos=0, espera_inicial=0)
    def siempre_falla() -> None:
        raise ValueError("boom")

    with pytest.raises(ValueError):
        siempre_falla()


def test_limitar_tokens_recorta_y_marca_el_corte() -> None:
    texto_largo = "palabra " * 200
    recortado = limitar_tokens(texto_largo, max_tokens=10)
    assert len(recortado) <= 41  # 10 tokens * 4 caracteres + "…"
    assert recortado.endswith("…")
    assert limitar_tokens("corto", max_tokens=10) == "corto"
