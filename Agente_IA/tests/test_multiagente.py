import os

os.environ["AGENT_PROVIDER"] = "mock"

import pytest

from app.config import Settings
from app.memory import ConversationMemory
from app.multiagente.bayes import ClasificadorBayes
from app.multiagente.coordinador import Coordinador, _es_ejemplo, _fecha_precio
from app.multiagente.planificador import bfs, dfs
from app.multiagente.servidor_local import ServidorToolsLocal
from app.nlp import analizar_sentimiento, extraer_requisitos


@pytest.fixture
def coordinador() -> Coordinador:
    return Coordinador(Settings(provider="mock", planner_algorithm="bfs"), ConversationMemory(12))


# --- PLN ----------------------------------------------------------------------

def test_extrae_requisitos_de_peticion_completa() -> None:
    req = extraer_requisitos(
        "Busco unos audífonos inalámbricos Logitech, tengo $1,500 y los quiero para jugar en Xbox"
    )
    assert req.categoria == "audifonos"
    assert req.presupuesto_max == 1500
    assert req.marcas == ["logitech"]
    assert req.conexion == ["inalambrico"]
    assert req.plataforma == "xbox"
    assert req.usos == ["gaming"]


@pytest.mark.parametrize(
    ("texto", "minimo", "maximo"),
    [
        ("teclado de menos de 2 mil pesos", None, 2000),
        ("monitor entre 3000 y 5k", 3000, 5000),
        ("mouse de 800 pesos", None, 800),
        ("monitor 4k de 144hz", None, None),
    ],
)
def test_extrae_presupuesto(texto: str, minimo, maximo) -> None:
    req = extraer_requisitos(texto)
    assert (req.presupuesto_min, req.presupuesto_max) == (minimo, maximo)


def test_extrae_caracteristicas_y_exclusiones() -> None:
    req = extraer_requisitos("teclado mecánico silencioso para programar, sin RGB")
    assert req.caracteristicas == ["mecanico", "silencioso"]
    assert req.caracteristicas_excluidas == ["rgb"]


def test_switch_de_teclado_no_es_la_consola() -> None:
    assert extraer_requisitos("teclado con switches rojos").plataforma is None
    assert extraer_requisitos("control para Nintendo Switch").plataforma == "switch"


def test_extrae_productos_a_comparar() -> None:
    req = extraer_requisitos("Compara el Logitech G305 con el G203, ¿cuál es mejor?")
    assert req.productos_mencionados == ["Logitech G305", "G203"]


def test_sentimiento_con_negacion_e_intensificador() -> None:
    assert analizar_sentimiento("Muy comodos y el sonido es increible").etiqueta == "positivo"
    assert analizar_sentimiento("No es bueno, se rompio en un mes").etiqueta == "negativo"
    assert analizar_sentimiento("Plastico barato e incomodo").etiqueta == "negativo"


# --- Bayes y planificacion ----------------------------------------------------

def test_bayes_distingue_comparar_de_buscar() -> None:
    bayes = ClasificadorBayes()
    assert bayes.clasificar("compara el g502 contra el deathadder")[0] == "comparar"
    assert bayes.clasificar("busco un microfono para clases")[0] == "buscar"
    _, probabilidades = bayes.clasificar("cual es mejor")
    assert sum(probabilidades.values()) == pytest.approx(1, abs=1e-3)


def test_bfs_encuentra_plan_de_busqueda_y_recomendacion() -> None:
    resultado = bfs(frozenset({"requisitos", "intencion_buscar"}), frozenset({"recomendacion"}))
    assert resultado.nombres == [
        "buscador.buscar_productos",
        "coordinador.obtener_resenas",
        "recomendador.verificar_compatibilidad",
        "recomendador.recomendar",
    ]


def test_bfs_es_optimo_y_dfs_no_necesariamente() -> None:
    inicial = frozenset({"requisitos", "intencion_comparar", "comparar_nombrados"})
    meta = frozenset({"comparacion"})
    plan_bfs, plan_dfs = bfs(inicial, meta), dfs(inicial, meta)
    assert plan_bfs.nombres == [
        "comparador.obtener_productos_nombrados",
        "coordinador.obtener_resenas",
        "comparador.comparar",
    ]
    assert plan_dfs.plan is not None
    assert len(plan_dfs.plan) >= len(plan_bfs.plan)


def test_meta_inalcanzable_devuelve_none() -> None:
    assert bfs(frozenset(), frozenset({"recomendacion"})).plan is None
    assert dfs(frozenset(), frozenset({"recomendacion"})).plan is None


# --- Tools del contrato -------------------------------------------------------

def test_tool_compatibilidad_rechaza_plataforma_no_soportada() -> None:
    servidor = ServidorToolsLocal()
    salida = servidor.invocar(
        "verificar_compatibilidad",
        {"producto_id": "aud-006", "plataforma": "xbox", "conexion": ["bluetooth"]},
    )
    assert salida["compatible"] is False


def test_tool_obtener_producto_no_acepta_solo_la_marca() -> None:
    servidor = ServidorToolsLocal()
    assert servidor.invocar("obtener_producto", {"consulta": "G305"})["producto"]["id"] == "mou-002"
    assert servidor.invocar("obtener_producto", {"consulta": "Razer Z1000"})["producto"] is None


# --- Flujo completo -----------------------------------------------------------

def test_flujo_buscar_aplica_reglas_de_compatibilidad(coordinador: Coordinador) -> None:
    resultado = coordinador.chat(
        "Busco audifonos inalambricos para jugar en Xbox, tengo 1500 pesos", "s1"
    )
    assert resultado.intent == "buscar"
    assert resultado.agents_used == ["coordinador", "buscador", "recomendador"]
    assert "JBL Tune 520BT" in resultado.response  # descartado por no ser compatible
    assert "HyperX Cloud Stinger 2" in resultado.response  # alternativa con cable


def test_flujo_buscar_respeta_presupuesto_y_exclusiones(coordinador: Coordinador) -> None:
    estado = coordinador.procesar(
        "teclado para programar sin rgb hasta 2000 pesos",
        extraer_requisitos("teclado para programar sin rgb hasta 2000 pesos"),
    )
    recomendados = estado.resultados["recomendacion"]["recomendados"]
    assert recomendados
    for item in recomendados:
        assert "rgb" not in item["producto"]["caracteristicas"]
        assert item["producto"]["precio"] <= 2000 * 1.15


def test_flujo_comparar_usa_comparador(coordinador: Coordinador) -> None:
    resultado = coordinador.chat("Compara el Logitech G305 con el G203", "s2")
    assert resultado.intent == "comparar"
    assert "comparador" in resultado.agents_used
    assert "buscador" not in resultado.agents_used
    assert "### Mi recomendacion" in resultado.response


def test_comparar_modelos_desconocidos_replanifica_con_buscador(coordinador: Coordinador) -> None:
    resultado = coordinador.chat("compara el Corsair X99 contra el Razer Z1000 de mouse", "s3")
    assert "buscador.buscar_productos" in resultado.plan
    assert "No encontre en el catalogo" in resultado.response


def test_replanificar_no_repite_el_plan(coordinador: Coordinador) -> None:
    # No hay audifonos inalambricos compatibles con Xbox en presupuesto: se replanifica.
    resultado = coordinador.chat("Busco audifonos inalambricos para Xbox, tengo 1500 pesos", "s6")
    assert resultado.plan[0] == "coordinador.replanificar"
    pasos = resultado.plan[1:]
    assert len(pasos) == len(set(pasos))
    assert pasos[-1] == "recomendador.recomendar"


def test_seguimiento_mas_barato_hereda_requisitos(coordinador: Coordinador) -> None:
    coordinador.chat("Busco un teclado mecanico para jugar hasta 2500 pesos", "s4")
    resultado = coordinador.chat("y uno mas barato?", "s4")
    assert resultado.intent == "buscar"
    assert "Excede" not in resultado.response


def test_saludo_se_delega_al_agente_conversacional(coordinador: Coordinador) -> None:
    resultado = coordinador.chat("hola", "s5")
    assert resultado.plan == []
    assert "CompraTech" in resultado.response


# --- Datos reales vs. ejemplo ---------------------------------------------------

def test_producto_de_supabase_con_url_es_real() -> None:
    producto = {"updated_at": "2026-12-09T15:30:00+00:00", "url": "https://tienda.example/p/1"}
    assert _es_ejemplo(producto) is False
    assert _fecha_precio(producto) == "09/12/2026"


def test_producto_de_supabase_sin_url_sigue_como_ejemplo() -> None:
    producto = {"updated_at": "2026-12-09T15:30:00+00:00", "url": None}
    assert _es_ejemplo(producto) is True


def test_producto_sin_updated_at_es_ejemplo_y_sin_fecha() -> None:
    producto = {"url": "https://tienda.example/p/1"}
    assert _es_ejemplo(producto) is True
    assert _fecha_precio(producto) is None
