"""Pruebas de la busqueda en internet: conversion de resultados de Google Shopping, la tool
`buscar_en_internet` y la regla del buscador "primero la base, internet solo si faltan".
Corren sin red: la llamada a Serper se reemplaza por resultados fijos.
"""

import os

os.environ["AGENT_PROVIDER"] = "mock"
os.environ["MCP_LOG_TOOL_CALLS"] = "false"

import dataclasses
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from app.multiagente.buscador import Buscador, precio_vigente
from app.multiagente.contratos import CONTRATO_TOOLS
from app.multiagente.estado import EstadoCompartido
from app.multiagente.servidor_local import ServidorToolsLocal
from app.nlp import extraer_requisitos
from mcp_server import busqueda_web, herramientas


RESULTADOS_SERPER = [
    {"title": "Funda para teclado Keychron K2", "price": "$199.00", "link": "https://tienda.mx/funda",
     "imageUrl": "https://img.mx/funda.jpg"},
    {"title": "Teclado Mecánico Inalámbrico Keychron K2 Bluetooth RGB", "price": "$1,749.00",
     "link": "https://tienda.mx/k2", "imageUrl": "https://img.mx/k2.jpg", "rating": 4.7, "ratingCount": 320},
    {"title": "Keychron K2 Teclado Mecánico Inalámbrico", "price": "MXN 1,799", "link": "https://otra.mx/k2",
     "imageUrl": "data:image/webp;base64,AAAA"},
    {"title": "Teclado Mecánico Redragon Kumara K552 con cable", "price": "$599.00",
     "link": "https://tienda.mx/kumara", "imageUrl": "https://img.mx/kumara.jpg"},
    {"title": "Teclado Mecánico Inalámbrico Logitech G915 TKL", "price": "$3,999.00",
     "link": "https://tienda.mx/g915", "imageUrl": "https://img.mx/g915.jpg"},
    {"title": "Teclado Mecánico Inalámbrico Redragon K530 Draconic", "price": "$899.00",
     "link": "https://tienda.mx/k530", "imageUrl": "https://img.mx/k530.jpg", "rating": 4.5, "ratingCount": 80},
    {"title": "Teclado Mecánico Inalámbrico Aula F75 Reacondicionado", "price": "$700.00",
     "link": "https://tienda.mx/f75"},
    {"title": "Mouse Inalámbrico Logitech M240", "price": "$349.00", "link": "https://tienda.mx/m240"},
    {"title": "Teclado Mecánico Inalámbrico Royal Kludge RK61", "price": "$1,099.00",
     "link": "https://tienda.mx/rk61", "imageUrl": "https://img.mx/rk61.jpg"},
    {"title": "Teclado Inalámbrico sin precio", "link": "https://tienda.mx/x"},
]


@pytest.fixture(autouse=True)
def _limpio(monkeypatch: pytest.MonkeyPatch) -> None:
    herramientas.buscar_en_internet.cache.limpiar()
    herramientas._productos_web.clear()
    # Sin Supabase: los productos de internet quedan en memoria del proceso.
    monkeypatch.setattr(herramientas, "mcp_settings", dataclasses.replace(
        herramientas.mcp_settings, supabase_url=None, supabase_service_role_key=None, serper_api_key="clave-prueba",
    ))


# --- conversion de resultados ---------------------------------------------------

@pytest.mark.parametrize("texto, esperado", [
    ("$1,899.00", 1899.0), ("MXN 1,899", 1899.0), ("$1.899,50", 1899.5), ("$599", 599.0),
    ("$1,299.9", 1299.9), (1499, 1499.0), ("US$ 99.99", None), ("Gratis", None), (None, None),
])
def test_parsear_precio(texto: Any, esperado: float | None) -> None:
    assert busqueda_web.parsear_precio(texto) == esperado


def test_a_producto_deduce_campos_del_titulo() -> None:
    producto = busqueda_web.a_producto(RESULTADOS_SERPER[1], "teclado")
    assert producto is not None
    assert producto["marca"] == "keychron"
    assert producto["precio"] == 1749.0
    assert {"bluetooth", "inalambrico"} <= set(producto["conexion"])
    assert {"mecanico", "rgb"} <= set(producto["caracteristicas"])
    assert producto["plataformas"] == ["pc"]
    assert producto["url"] == "https://tienda.mx/k2"
    assert producto["imagen_url"] == "https://img.mx/k2.jpg"
    assert producto["id"].startswith("web-")
    assert producto["updated_at"]


@pytest.mark.parametrize("indice", [0, 6, 7, 9])  # funda, reacondicionado, otra categoria, sin precio
def test_a_producto_descarta_lo_que_no_sirve(indice: int) -> None:
    assert busqueda_web.a_producto(RESULTADOS_SERPER[indice], "teclado") is None


def test_imagen_que_no_es_http_se_omite() -> None:
    producto = busqueda_web.a_producto(RESULTADOS_SERPER[2], "teclado")
    assert producto is not None and producto["imagen_url"] is None


def test_construir_consulta() -> None:
    consulta = busqueda_web.construir_consulta(
        "teclado", marcas=["keychron"], conexion=["inalambrico"], caracteristicas=["mecanico"], usos=["gaming"]
    )
    assert consulta == "teclado mecánico inalámbrico gamer keychron"


# --- tool buscar_en_internet -------------------------------------------------------

def test_buscar_en_internet_elige_tres_modelos_distintos(monkeypatch: pytest.MonkeyPatch) -> None:
    consultas: list[str] = []

    def falso_serper(consulta: str, _clave: str, _timeout: float) -> list[dict[str, Any]]:
        consultas.append(consulta)
        return RESULTADOS_SERPER

    monkeypatch.setattr(busqueda_web, "buscar_serper", falso_serper)
    salida = herramientas.buscar_en_internet(
        categoria="teclado", precio_max=2500, conexion=["inalambrico"], caracteristicas=["mecanico"],
    )
    salida = CONTRATO_TOOLS["buscar_en_internet"][1].model_validate(salida).model_dump()
    nombres = [p["nombre"] for p in salida["productos"]]
    assert consultas == ["teclado mecánico inalámbrico"]
    assert len(nombres) == 3
    # El K2 aparece una sola vez (dos tiendas), primero por calificacion; el G915 excede el
    # presupuesto y el Kumara es de cable.
    assert sum("K2" in n for n in nombres) == 1
    assert "K2" in nombres[0]
    assert not any("G915" in n or "Kumara" in n for n in nombres)
    assert all(p["url"] and p["updated_at"] for p in salida["productos"])
    # Queda disponible para el resto del flujo aunque no haya Supabase.
    compat = herramientas.verificar_compatibilidad(producto_id=salida["productos"][0]["id"], plataforma="pc")
    assert compat["compatible"] is True


def test_buscar_en_internet_sin_clave_no_busca(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(herramientas, "mcp_settings", dataclasses.replace(herramientas.mcp_settings, serper_api_key=None))
    monkeypatch.setattr(busqueda_web, "buscar_serper", lambda *a: pytest.fail("no debe llamar a Serper"))
    assert herramientas.buscar_en_internet(categoria="teclado") == {"productos": [], "total": 0, "aviso": None}


def test_buscar_en_internet_si_serper_falla_responde_vacio(monkeypatch: pytest.MonkeyPatch) -> None:
    def falla(*_args: Any) -> list[dict[str, Any]]:
        raise busqueda_web.BusquedaWebError("Serper respondio 403")

    monkeypatch.setattr(busqueda_web, "buscar_serper", falla)
    salida = herramientas.buscar_en_internet(categoria="mouse")
    assert salida["productos"] == [] and salida["aviso"]


# --- buscador: primero la base, internet solo si faltan -------------------------------

def _producto_real(indice: int, dias: int = 0) -> dict[str, Any]:
    fecha = datetime.now(timezone.utc) - timedelta(days=dias)
    return {
        "id": f"real-{indice}", "nombre": f"Teclado real {indice}", "marca": "keychron", "categoria": "teclado",
        "precio": 1000 + indice, "conexion": ["inalambrico"], "plataformas": ["pc"],
        "caracteristicas": ["mecanico"], "usos": [], "moneda": "MXN", "imagen_url": None,
        "url": f"https://tienda.mx/{indice}", "updated_at": fecha.isoformat(),
    }


class ServidorFalso:
    """Base con `reales` productos con enlace; el resto de tools, del catalogo local."""

    def __init__(self, reales: list[dict[str, Any]], web: list[dict[str, Any]], aviso: str | None = None) -> None:
        self.reales, self.web, self.aviso = reales, web, aviso
        self.llamadas: list[str] = []
        self.local = ServidorToolsLocal()

    def invocar(self, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        self.llamadas.append(nombre)
        if nombre == "buscar_productos" and argumentos.get("solo_con_url"):
            return {"productos": self.reales, "total": len(self.reales)}
        if nombre == "buscar_en_internet":
            return {"productos": self.web, "total": len(self.web), "aviso": self.aviso}
        return self.local.invocar(nombre, argumentos)


def _estado(servidor: ServidorFalso) -> EstadoCompartido:
    peticion = "Busco un teclado mecanico inalambrico hasta 2500 pesos"
    return EstadoCompartido(peticion=peticion, requisitos=extraer_requisitos(peticion), servidor=servidor)


def test_con_suficientes_productos_reales_no_va_a_internet() -> None:
    servidor = ServidorFalso([_producto_real(i) for i in range(3)], web=[])
    estado = _estado(servidor)
    assert Buscador().buscar_productos(estado) is True
    assert "buscar_en_internet" not in servidor.llamadas
    assert [p["id"] for p in estado.productos] == ["real-0", "real-1", "real-2"]


def test_si_faltan_reales_busca_en_internet_y_combina() -> None:
    servidor = ServidorFalso([_producto_real(0), _producto_real(1, dias=30)], web=[_producto_real(7)])
    estado = _estado(servidor)
    assert Buscador().buscar_productos(estado) is True
    assert "buscar_en_internet" in servidor.llamadas
    # El de hace 30 dias ya no cuenta como precio vigente.
    assert [p["id"] for p in estado.productos] == ["real-7", "real-0"]


def test_sin_reales_ni_internet_usa_el_catalogo_de_ejemplo() -> None:
    servidor = ServidorFalso([], web=[], aviso="No se pudo consultar internet en este momento.")
    estado = _estado(servidor)
    assert Buscador().buscar_productos(estado) is True
    assert estado.productos and all(not p.get("url") for p in estado.productos)
    assert any("productos de ejemplo" in a for a in estado.avisos)


def test_precio_vigente() -> None:
    assert precio_vigente(_producto_real(0, dias=1)) is True
    assert precio_vigente(_producto_real(0, dias=8)) is False
    assert precio_vigente({**_producto_real(0), "url": None}) is False
