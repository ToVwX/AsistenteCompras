"""Recomendador: verifica compatibilidad y aplica reglas de presupuesto y compatibilidad."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from app.multiagente.agente_base import Agente
from app.multiagente.estado import EstadoCompartido
from app.nlp.extractor import Requisitos


TOLERANCIA_PRESUPUESTO = 1.15
MAX_RECOMENDACIONES = 3


@dataclass
class Evaluacion:
    producto: dict[str, Any]
    puntaje: float = 0.0
    razones: list[str] = field(default_factory=list)
    descartado: str | None = None
    excede_presupuesto: bool = False


Regla = Callable[[Evaluacion, Requisitos, EstadoCompartido], None]


# --- Reglas duras: si fallan, el producto se descarta -------------------------

def regla_presupuesto(ev: Evaluacion, req: Requisitos, estado: EstadoCompartido) -> None:
    precio, maximo = ev.producto["precio"], req.presupuesto_max
    if maximo is None:
        return
    if precio <= maximo:
        ev.razones.append(f"Dentro del presupuesto (${precio:,.0f} de ${maximo:,.0f}).")
    elif not req.presupuesto_estricto and precio <= maximo * TOLERANCIA_PRESUPUESTO:
        ev.excede_presupuesto = True
        ev.puntaje -= 1.5
        ev.razones.append(f"Excede el presupuesto por ${precio - maximo:,.0f}; solo si puedes estirarlo.")
    else:
        ev.descartado = f"Cuesta ${precio:,.0f}, muy por encima de ${maximo:,.0f}."


def regla_compatibilidad(ev: Evaluacion, req: Requisitos, estado: EstadoCompartido) -> None:
    verificacion = estado.compatibilidad.get(ev.producto["id"])
    if verificacion and not verificacion["compatible"]:
        ev.descartado = verificacion["motivo"]
    elif verificacion and req.plataforma:
        ev.razones.append(verificacion["motivo"])


def regla_caracteristicas_excluidas(ev: Evaluacion, req: Requisitos, estado: EstadoCompartido) -> None:
    no_deseadas = set(req.caracteristicas_excluidas) & set(ev.producto["caracteristicas"])
    if no_deseadas:
        ev.descartado = f"Tiene {', '.join(sorted(no_deseadas))}, que pediste evitar."


# --- Reglas de preferencia: suman o restan puntaje ----------------------------

def regla_caracteristicas(ev: Evaluacion, req: Requisitos, estado: EstadoCompartido) -> None:
    coinciden = set(req.caracteristicas) & set(ev.producto["caracteristicas"])
    ev.puntaje += 2 * len(coinciden)
    if coinciden:
        ev.razones.append(f"Cumple: {', '.join(sorted(coinciden))}.")


def regla_uso(ev: Evaluacion, req: Requisitos, estado: EstadoCompartido) -> None:
    coinciden = set(req.usos) & set(ev.producto["usos"])
    if coinciden:
        ev.puntaje += 2
        ev.razones.append(f"Pensado para {', '.join(sorted(coinciden))}.")
    elif req.usos:
        ev.puntaje -= 1


def regla_marca(ev: Evaluacion, req: Requisitos, estado: EstadoCompartido) -> None:
    if req.marcas and ev.producto["marca"] in req.marcas:
        ev.puntaje += 1


def regla_resenas(ev: Evaluacion, req: Requisitos, estado: EstadoCompartido) -> None:
    resenas = estado.resenas.get(ev.producto["id"])
    if not resenas:
        return
    ev.puntaje += 3 * resenas["puntaje"]
    ev.razones.append(f"Resenas con sentimiento {resenas['etiqueta']} ({resenas['puntaje']:+.2f}).")


def regla_precio_bajo(ev: Evaluacion, req: Requisitos, estado: EstadoCompartido) -> None:
    # Con igualdad de condiciones, gana el mas barato respecto al presupuesto.
    if req.presupuesto_max:
        ev.puntaje += max(0.0, 1 - ev.producto["precio"] / req.presupuesto_max)


REGLAS_DURAS: tuple[Regla, ...] = (
    regla_presupuesto, regla_compatibilidad, regla_caracteristicas_excluidas,
)
REGLAS_PREFERENCIA: tuple[Regla, ...] = (
    regla_caracteristicas, regla_uso, regla_marca, regla_resenas, regla_precio_bajo,
)


class Recomendador(Agente):
    nombre = "recomendador"

    def verificar_compatibilidad(self, estado: EstadoCompartido) -> bool:
        req = estado.requisitos
        for producto in estado.productos:
            estado.compatibilidad[producto["id"]] = estado.llamar_tool(
                self.nombre,
                "verificar_compatibilidad",
                {"producto_id": producto["id"], "plataforma": req.plataforma, "conexion": req.conexion},
            )
        return True

    def recomendar(self, estado: EstadoCompartido) -> bool:
        req = estado.requisitos
        aceptados: list[Evaluacion] = []
        descartados: list[Evaluacion] = []
        for producto in estado.productos:
            ev = Evaluacion(producto)
            for regla in REGLAS_DURAS:
                regla(ev, req, estado)
                if ev.descartado:
                    break
            if ev.descartado:
                descartados.append(ev)
                continue
            for regla in REGLAS_PREFERENCIA:
                regla(ev, req, estado)
            aceptados.append(ev)

        aceptados.sort(key=lambda e: (e.excede_presupuesto, -e.puntaje))
        estado.resultados["recomendacion"] = {
            "recomendados": [self._a_dict(e) for e in aceptados[:MAX_RECOMENDACIONES]],
            "descartados": [self._a_dict(e) for e in descartados],
        }
        return bool(aceptados)

    @staticmethod
    def _a_dict(ev: Evaluacion) -> dict[str, Any]:
        return {
            "producto": ev.producto,
            "puntaje": round(ev.puntaje, 2),
            "razones": ev.razones,
            "descartado": ev.descartado,
            "excede_presupuesto": ev.excede_presupuesto,
        }
