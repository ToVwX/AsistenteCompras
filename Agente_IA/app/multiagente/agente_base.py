from __future__ import annotations

from langchain_core.runnables import RunnableLambda

from app.multiagente.estado import EstadoCompartido


class Agente:
    """Agente especializado. Cada accion del plan es un metodo con el mismo nombre.

    Se envuelve en un RunnableLambda de LangChain para que el coordinador lo invoque
    como una funcion mas de la cadena (sin LangGraph). Cada metodo modifica el estado
    compartido y devuelve True si cumplio su objetivo.
    """

    nombre = "agente"

    def __init__(self) -> None:
        self.runnable = RunnableLambda(self._ejecutar, name=self.nombre)

    def __call__(self, estado: EstadoCompartido, accion: str) -> bool:
        return self.runnable.invoke({"estado": estado, "accion": accion})

    def _ejecutar(self, entrada: dict) -> bool:
        estado: EstadoCompartido = entrada["estado"]
        if self.nombre not in estado.agentes_usados:
            estado.agentes_usados.append(self.nombre)
        return getattr(self, entrada["accion"])(estado)
