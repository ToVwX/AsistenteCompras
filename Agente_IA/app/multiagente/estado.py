"""Estado compartido que el coordinador pasa a cada agente."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.multiagente.servidor_local import ServidorTools
from app.nlp.extractor import Requisitos


@dataclass
class EstadoCompartido:
    peticion: str
    requisitos: Requisitos
    servidor: ServidorTools
    intencion: str = "buscar"
    probabilidades: dict[str, float] = field(default_factory=dict)
    plan: list[str] = field(default_factory=list)
    # Productos encontrados (dicts con el formato de contratos.Producto).
    productos: list[dict[str, Any]] = field(default_factory=list)
    # producto_id -> {"resenas": [...], "puntaje": float, "etiqueta": str}
    resenas: dict[str, dict[str, Any]] = field(default_factory=dict)
    # producto_id -> salida de verificar_compatibilidad
    compatibilidad: dict[str, dict[str, Any]] = field(default_factory=dict)
    # "recomendacion" y/o "comparacion"
    resultados: dict[str, Any] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)
    agentes_usados: list[str] = field(default_factory=list)
    tools_usadas: list[str] = field(default_factory=list)

    def llamar_tool(self, agente: str, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        """Todas las llamadas al servidor MCP pasan por aqui para dejar rastro."""
        if agente not in self.agentes_usados:
            self.agentes_usados.append(agente)
        if nombre not in self.tools_usadas:
            self.tools_usadas.append(nombre)
        return self.servidor.invocar(nombre, argumentos)
