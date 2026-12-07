"""Planificacion del coordinador como busqueda en un espacio de estados.

- Estado: conjunto de hechos verdaderos (frozenset), p. ej. {"requisitos", "candidatos"}.
- Acciones: estilo STRIPS, con precondiciones, precondiciones negativas y efectos.
- Estado inicial: hechos que el coordinador ya conoce tras el PLN y Bayes.
- Meta: hechos que deben cumplirse (p. ej. {"recomendacion"} o {"comparacion"}).

BFS devuelve el plan mas corto; DFS devuelve el primero que encuentra siguiendo el
orden de las acciones, que puede incluir pasos innecesarios.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass


Estado = frozenset[str]


@dataclass(frozen=True)
class Accion:
    nombre: str
    agente: str
    precondiciones: frozenset[str]
    efectos: frozenset[str]
    prohibidas: frozenset[str] = frozenset()

    def aplicable(self, estado: Estado) -> bool:
        return self.precondiciones <= estado and not (self.prohibidas & estado)

    def aplicar(self, estado: Estado) -> Estado:
        return estado | self.efectos


def _accion(nombre: str, agente: str, pre: set[str], efectos: set[str], prohibidas: set[str] = set()) -> Accion:
    return Accion(nombre, agente, frozenset(pre), frozenset(efectos), frozenset(prohibidas))


# El orden importa para DFS (y para desempatar en BFS).
ACCIONES: tuple[Accion, ...] = (
    _accion("obtener_productos_nombrados", "comparador",
            {"requisitos", "comparar_nombrados"}, {"candidatos"}),
    _accion("buscar_productos", "buscador",
            {"requisitos"}, {"candidatos"}, prohibidas={"comparar_nombrados"}),
    _accion("obtener_resenas", "coordinador", {"candidatos"}, {"resenas"}),
    _accion("verificar_compatibilidad", "recomendador", {"candidatos"}, {"compatibilidad"}),
    _accion("recomendar", "recomendador",
            {"candidatos", "resenas", "compatibilidad", "intencion_buscar"}, {"recomendacion"}),
    _accion("comparar", "comparador",
            {"candidatos", "resenas", "intencion_comparar"}, {"comparacion"}),
)
ACCIONES_POR_NOMBRE = {a.nombre: a for a in ACCIONES}


@dataclass
class ResultadoBusqueda:
    algoritmo: str
    plan: list[Accion] | None
    nodos_expandidos: int

    @property
    def nombres(self) -> list[str]:
        return [f"{a.agente}.{a.nombre}" for a in self.plan or []]


def bfs(inicial: Estado, meta: frozenset[str], acciones=ACCIONES) -> ResultadoBusqueda:
    frontera: deque[tuple[Estado, list[Accion]]] = deque([(inicial, [])])
    visitados = {inicial}
    expandidos = 0
    while frontera:
        estado, camino = frontera.popleft()
        if meta <= estado:
            return ResultadoBusqueda("bfs", camino, expandidos)
        expandidos += 1
        for accion in acciones:
            if not accion.aplicable(estado):
                continue
            sucesor = accion.aplicar(estado)
            if sucesor not in visitados:
                visitados.add(sucesor)
                frontera.append((sucesor, camino + [accion]))
    return ResultadoBusqueda("bfs", None, expandidos)


def dfs(inicial: Estado, meta: frozenset[str], acciones=ACCIONES, limite: int = 10) -> ResultadoBusqueda:
    # Pila con sucesores en orden inverso para explorar primero la primera accion aplicable.
    pila: list[tuple[Estado, list[Accion]]] = [(inicial, [])]
    visitados: set[Estado] = set()
    expandidos = 0
    while pila:
        estado, camino = pila.pop()
        if meta <= estado:
            return ResultadoBusqueda("dfs", camino, expandidos)
        if estado in visitados or len(camino) >= limite:
            continue
        visitados.add(estado)
        expandidos += 1
        sucesores = [
            (accion.aplicar(estado), camino + [accion])
            for accion in acciones
            if accion.aplicable(estado) and accion.aplicar(estado) != estado
        ]
        pila.extend(reversed(sucesores))
    return ResultadoBusqueda("dfs", None, expandidos)


ALGORITMOS = {"bfs": bfs, "dfs": dfs}


def planificar(inicial: Estado, meta: frozenset[str], algoritmo: str = "bfs") -> ResultadoBusqueda:
    return ALGORITMOS[algoritmo](inicial, meta)
