"""Coordinador del sistema multiagente (LangChain, sin LangGraph).

Flujo de una peticion:
1. PLN con reglas: extrae requisitos (categoria, presupuesto, marca, conexion, uso...).
2. Bayes: decide si la peticion es de comparar o de buscar.
3. Si pide comparar entra el comparador; si no, va buscador -> recomendador. Esto se
   expresa como meta de un problema de planificacion y el plan se obtiene con BFS o DFS
   sobre el espacio de estados (planificador.py).
4. Ejecuta el plan llamando a cada agente como funcion con el estado compartido. Si una
   accion falla (p. ej. no encontro los modelos a comparar) se replanifica.
5. Redacta la respuesta con el LLM a partir del estado, o con una plantilla en modo mock.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.agent import AgentResult, ShoppingAssistantAgent
from app.config import Settings
from app.memory import ConversationMemory
from app.multiagente.agente_base import Agente
from app.multiagente.bayes import ClasificadorBayes
from app.multiagente.buscador import Buscador
from app.multiagente.comparador import Comparador
from app.multiagente.estado import EstadoCompartido
from app.multiagente.planificador import planificar
from app.multiagente.recomendador import Recomendador
from app.multiagente.servidor_local import ServidorTools, ServidorToolsLocal
from app.nlp.extractor import Requisitos, extraer_requisitos, normalizar
from app.nlp.sentimiento import sentimiento_promedio
from app.schemas import ComparisonProduct, ComparisonView, ProductCard


MAX_REPLANIFICACIONES = 2
SEGUIMIENTO = re.compile(r"\b(?:mas barat\w*|mas economic\w*|otro|otra|otros|otras|alguno|alguna|y si)\b")
MAS_BARATO = re.compile(r"\bmas (?:barat|economic)\w*")

PROMPT_REDACCION = """Eres CompraTech, asistente de compra de perifericos. Redacta en espanol,
de forma natural y breve (menos de 220 palabras), la respuesta final para el usuario usando SOLO
los datos del JSON que recibes: no inventes productos, precios ni caracteristicas. Explica por que
se recomiendan o como se comparan, menciona los descartes relevantes y los avisos.

Formato (la interfaz lo convierte en secciones limpias):
- Empieza con una o dos frases de resumen, sin titulo.
- Luego secciones cortas con titulo de una linea que inicia con "### ". Usa solo las que apliquen,
  en este orden: "### Opciones", "### Diferencias clave", "### Mi recomendacion",
  "### Antes de comprar".
- Dentro de cada seccion usa vinetas "- ", una idea por vineta.
- Usa **negritas** solo para nombres de producto o el dato clave.
- Sin emojis, tablas, separadores ni citas.
- En "### Antes de comprar" recuerda que los precios son de referencia y deben confirmarse en la
  ficha oficial."""


class Coordinador(Agente):
    nombre = "coordinador"

    def __init__(
        self,
        settings: Settings,
        memory: ConversationMemory,
        servidor: ServidorTools | None = None,
    ) -> None:
        super().__init__()
        self.settings = settings
        self.memory = memory
        self.servidor = servidor or ServidorToolsLocal()
        self.bayes = ClasificadorBayes()
        # Agente conversacional de la Entrega 1: atiende saludos y preguntas generales.
        self.conversacional = ShoppingAssistantAgent(settings, memory)
        self.agentes: dict[str, Agente] = {
            "coordinador": self,
            "buscador": Buscador(),
            "recomendador": Recomendador(),
            "comparador": Comparador(),
        }
        self._ultimo_estado: dict[str, EstadoCompartido] = {}
        self._llm = None
        if settings.provider == "groq":
            from langchain_groq import ChatGroq

            self._llm = ChatGroq(
                api_key=settings.groq_api_key,
                model=settings.groq_model,
                temperature=0.4,
                max_tokens=settings.max_output_tokens,
            )

    # --- punto de entrada -------------------------------------------------------

    def chat(self, message: str, session_id: str) -> AgentResult:
        history = self.memory.get(session_id)
        requisitos = self._interpretar(message, session_id)
        if requisitos.vacio() and not self.conversacional._is_in_scope(message, history):
            return self.conversacional.chat(message, session_id)
        if not requisitos.categoria and len(requisitos.productos_mencionados) < 2:
            # Sin producto concreto no hay nada que buscar: conversa con el LLM.
            return self.conversacional.chat(message, session_id)

        estado = self.procesar(message, requisitos)
        if estado.intencion == "buscar":
            self._ultimo_estado[session_id] = estado
        respuesta = self._redactar(estado)
        self.memory.add_many(session_id, [HumanMessage(content=message), AIMessage(content=respuesta)])
        return AgentResult(
            response=respuesta,
            tools_used=estado.tools_usadas,
            agents_used=estado.agentes_usados,
            plan=estado.plan,
            intent=estado.intencion,
            recommendations=tarjetas(estado),
            comparison=vista_comparacion(estado),
        )

    def procesar(self, peticion: str, requisitos: Requisitos) -> EstadoCompartido:
        estado = EstadoCompartido(peticion=peticion, requisitos=requisitos, servidor=self.servidor)
        estado.agentes_usados.append(self.nombre)
        estado.intencion, estado.probabilidades = self.decidir_intencion(peticion)
        self._ejecutar_plan(estado)
        return estado

    # --- decision y planificacion -----------------------------------------------

    def _interpretar(self, message: str, session_id: str) -> Requisitos:
        requisitos = extraer_requisitos(message)
        anterior = self._ultimo_estado.get(session_id)
        texto = normalizar(message)
        es_seguimiento = not requisitos.vacio() or SEGUIMIENTO.search(texto)
        if (
            anterior is None
            or not es_seguimiento
            or requisitos.productos_mencionados
            or requisitos.categoria not in (None, anterior.requisitos.categoria)
        ):
            return requisitos
        # Seguimiento ("y uno mas barato?"): hereda lo que no se repitio.
        requisitos = requisitos.combinar_con(anterior.requisitos)
        recomendados = anterior.resultados.get("recomendacion", {}).get("recomendados", [])
        if MAS_BARATO.search(texto) and recomendados:
            requisitos.presupuesto_max = min(r["producto"]["precio"] for r in recomendados) - 1
            requisitos.presupuesto_estricto = True
        return requisitos

    def decidir_intencion(self, peticion: str) -> tuple[str, dict[str, float]]:
        return self.bayes.clasificar(peticion)

    @staticmethod
    def hechos_iniciales(estado: EstadoCompartido) -> set[str]:
        hechos = {"requisitos", f"intencion_{estado.intencion}"}
        if estado.intencion == "comparar" and len(estado.requisitos.productos_mencionados) >= 2:
            hechos.add("comparar_nombrados")
        return hechos

    @staticmethod
    def meta(estado: EstadoCompartido) -> frozenset[str]:
        # Si la peticion pide comparar entra el comparador; si no, buscador -> recomendador.
        if estado.intencion == "comparar":
            return frozenset({"comparacion"})
        return frozenset({"recomendacion"})

    def _ejecutar_plan(self, estado: EstadoCompartido) -> None:
        hechos = self.hechos_iniciales(estado)
        meta = self.meta(estado)
        replanificado = False
        for _ in range(MAX_REPLANIFICACIONES + 1):
            resultado = planificar(frozenset(hechos), meta, self.settings.planner_algorithm)
            if resultado.plan is None:
                estado.avisos.append("No encontre un plan para atender la peticion.")
                return
            # El plan visible es el que se completa; si hubo que replanificar se marca al inicio
            # en lugar de concatenar los intentos anteriores.
            estado.plan = (["coordinador.replanificar"] if replanificado else []) + resultado.nombres
            for accion in resultado.plan:
                exito = self.agentes[accion.agente](estado, accion.nombre)
                if not exito and self._ajustar_para_replanificar(estado, accion.nombre, hechos):
                    replanificado = True
                    break
                hechos |= accion.efectos
            else:
                return

    @staticmethod
    def _ajustar_para_replanificar(estado: EstadoCompartido, accion: str, hechos: set[str]) -> bool:
        """Cambia los hechos tras un fallo recuperable. Devuelve True si hay que replanificar."""
        if accion == "obtener_productos_nombrados":
            # No se hallaron los modelos: se busca por categoria.
            hechos.discard("comparar_nombrados")
            return True
        descartados = estado.resultados.get("recomendacion", {}).get("descartados")
        if accion == "recomendar" and estado.requisitos.conexion and descartados:
            # Nada compatible con la conexion pedida: se buscan alternativas con otra conexion.
            estado.avisos.append(
                f"No hay opciones {'/'.join(estado.requisitos.conexion)} compatibles; "
                "te muestro alternativas con otra conexion."
            )
            estado.requisitos = replace(estado.requisitos, conexion=[])
            estado.productos, estado.resenas, estado.compatibilidad = [], {}, {}
            hechos -= {"candidatos", "resenas", "compatibilidad"}
            return True
        return False

    # --- accion propia del coordinador --------------------------------------------

    def obtener_resenas(self, estado: EstadoCompartido) -> bool:
        for producto in estado.productos:
            salida = estado.llamar_tool(self.nombre, "obtener_resenas", {"producto_id": producto["id"]})
            resenas = salida["resenas"]
            if not resenas:
                continue  # Sin resenas (p. ej. productos traidos de internet) no hay sentimiento que mostrar.
            sentimiento = sentimiento_promedio([r["texto"] for r in resenas])
            estado.resenas[producto["id"]] = {
                "resenas": resenas,
                "puntaje": sentimiento.puntaje,
                "etiqueta": sentimiento.etiqueta,
                "calificacion_promedio": (
                    round(sum(r["calificacion"] for r in resenas) / len(resenas), 2) if resenas else 0.0
                ),
            }
        return True

    # --- respuesta ----------------------------------------------------------------

    def _redactar(self, estado: EstadoCompartido) -> str:
        plantilla = redactar_plantilla(estado)
        if self._llm is None:
            return plantilla
        try:
            mensaje = self._llm.invoke([
                SystemMessage(content=PROMPT_REDACCION),
                HumanMessage(content=f"Peticion: {estado.peticion}\n\nDatos:\n{json.dumps(resumen(estado), ensure_ascii=False)}"),
            ])
            texto = re.sub(r"<think>.*?</think>", "", str(mensaje.content), flags=re.DOTALL).strip()
            return texto or plantilla
        except Exception:
            return plantilla


def resumen(estado: EstadoCompartido) -> dict:
    """Vista compacta del estado para el LLM (sin el texto completo de las resenas)."""
    return {
        "intencion": estado.intencion,
        "requisitos": estado.requisitos.a_dict(),
        "resultados": estado.resultados,
        "avisos": estado.avisos,
    }


NOMBRES_CARACTERISTICAS = {
    "rgb": "RGB", "mecanico": "Mecanico", "silencioso": "Silencioso", "ergonomico": "Ergonomico",
    "ligero": "Ligero", "comodo": "Comodo", "cancelacion_ruido": "Cancelacion de ruido",
    "microfono": "Con microfono", "alta_tasa_refresco": "Alta tasa de refresco", "4k": "4K",
    "1440p": "1440p", "1080p": "1080p", "programable": "Programable", "compacto": "Compacto",
    "bateria_larga": "Bateria larga", "iluminacion": "Iluminacion",
}
# El contrato de la interfaz usa "bocina" en singular.
TIPOS_INTERFAZ = {"bocinas": "bocina"}


def _caracteristicas_visibles(producto: dict) -> list[str]:
    visibles = [NOMBRES_CARACTERISTICAS.get(c, c) for c in producto["caracteristicas"]]
    # Los productos traidos de internet pueden no indicar la conexion en el titulo.
    if producto["conexion"]:
        visibles.append(", ".join(producto["conexion"]))
    return visibles


def _es_ejemplo(producto: dict) -> bool:
    """Real = viene de Supabase (trae `updated_at`) y tiene enlace a la tienda (`url`).

    El catalogo local nunca es real. Un producto cargado a Supabase sigue marcado como
    ejemplo hasta que alguien le pone el enlace de la tienda donde se verifico el precio.
    """
    return not (producto.get("updated_at") and producto.get("url"))


def _fecha_precio(producto: dict) -> str | None:
    fecha = producto.get("updated_at")
    if not fecha:
        return None
    anio, mes, dia = str(fecha)[:10].split("-")
    return f"{dia}/{mes}/{anio}"


def tarjetas(estado: EstadoCompartido) -> list[ProductCard]:
    """Recomendaciones en el formato de tarjeta de docs/entrega-3/contrato_chat.md."""
    recomendados = estado.resultados.get("recomendacion", {}).get("recomendados", [])
    if not recomendados:
        return []
    # Puntuacion 0-1 relativa al mejor recomendado, para la barra de "coincidencia".
    maximo = max(max(item["puntaje"] for item in recomendados), 1e-6)
    return [
        ProductCard(
            id=item["producto"]["id"],
            nombre=item["producto"]["nombre"],
            marca=item["producto"]["marca"],
            tipo=TIPOS_INTERFAZ.get(item["producto"]["categoria"], item["producto"]["categoria"]),
            imagen_url=item["producto"].get("imagen_url"),
            precio=item["producto"]["precio"],
            moneda=item["producto"].get("moneda") or "MXN",
            fecha_precio=_fecha_precio(item["producto"]),
            url=item["producto"].get("url"),
            motivo=" ".join(item["razones"][:2]) or "Cumple con lo que pediste.",
            caracteristicas=_caracteristicas_visibles(item["producto"]),
            puntuacion=round(min(1.0, max(0.0, item["puntaje"] / maximo)), 2),
            sentimiento=estado.resenas.get(item["producto"]["id"], {}).get("etiqueta"),
            es_ejemplo=_es_ejemplo(item["producto"]),
        )
        for item in recomendados
    ]


def vista_comparacion(estado: EstadoCompartido) -> ComparisonView | None:
    comparacion = estado.resultados.get("comparacion")
    if not comparacion:
        return None
    criterios = ["Precio", "Resenas", "Calificacion", "Conexion", "Caracteristicas"]
    productos = [
        ComparisonProduct(
            id=fila["producto"]["id"],
            nombre=fila["producto"]["nombre"],
            imagen_url=fila["producto"].get("imagen_url"),
            precio=fila["precio"],
            moneda=fila["producto"].get("moneda") or "MXN",
            valores={
                "Precio": _precio(fila["precio"]),
                "Resenas": f"{fila['sentimiento']:+.2f}",
                "Calificacion": f"{fila['calificacion']}/5",
                "Conexion": ", ".join(fila["producto"]["conexion"]) or "—",
                "Caracteristicas": ", ".join(
                    NOMBRES_CARACTERISTICAS.get(c, c) for c in fila["producto"]["caracteristicas"]
                ) or "—",
            },
        )
        for fila in comparacion["filas"]
    ]
    ganadores = "; ".join(f"{c}: {n}" for c, n in comparacion["ganador_por_criterio"].items())
    return ComparisonView(
        criterios=criterios,
        productos=productos,
        ganador_id=comparacion["ganador"]["id"],
        resumen=f"Conviene {comparacion['ganador']['nombre']}. Mejor por criterio: {ganadores}.",
        es_ejemplo=any(_es_ejemplo(fila["producto"]) for fila in comparacion["filas"]),
    )


def _precio(valor: float) -> str:
    return f"${valor:,.0f}"


def redactar_plantilla(estado: EstadoCompartido) -> str:
    """Respuesta sin LLM, con el formato por secciones que dibuja la interfaz (format.js)."""
    lineas: list[str] = []
    antes_de_comprar = list(dict.fromkeys(estado.avisos))
    if "comparacion" in estado.resultados:
        comparacion = estado.resultados["comparacion"]
        ganador = comparacion["ganador"]["nombre"]
        lineas += [f"Compare {len(comparacion['filas'])} productos; para tu caso conviene **{ganador}**.", ""]
        lineas.append("### Diferencias clave")
        for fila in comparacion["filas"]:
            lineas.append(
                f"- **{fila['producto']['nombre']}**: {_precio(fila['precio'])}, resenas "
                f"{fila['sentimiento']:+.2f} ({fila['calificacion']}/5)."
            )
        for criterio, nombre in comparacion["ganador_por_criterio"].items():
            lineas.append(f"- Mejor en {criterio}: {nombre}.")
        lineas += ["", "### Mi recomendacion", f"- **{ganador}**."]
    elif "recomendacion" in estado.resultados:
        recomendacion = estado.resultados["recomendacion"]
        recomendados = recomendacion["recomendados"]
        if recomendados:
            lineas += [f"Encontre {len(recomendados)} opciones que encajan con lo que pides.", ""]
            lineas.append("### Opciones")
            for item in recomendados:
                producto = item["producto"]
                lineas.append(
                    f"- **{producto['nombre']}** ({_precio(producto['precio'])}). "
                    + " ".join(item["razones"])
                )
            lineas += ["", "### Mi recomendacion", f"- **{recomendados[0]['producto']['nombre']}**."]
        else:
            lineas.append("No encontre opciones que cumplan todo lo que pides.")
        antes_de_comprar = [
            f"Descartado {item['producto']['nombre']}: {item['descartado']}"
            for item in recomendacion["descartados"][:3]
        ] + antes_de_comprar
    else:
        lineas.append("No pude completar la busqueda con la informacion disponible.")
    antes_de_comprar.append("Los precios son de referencia; confirmalos en la ficha oficial antes de comprar.")
    lineas += ["", "### Antes de comprar"] + [f"- {texto}" for texto in antes_de_comprar]
    return "\n".join(lineas)
