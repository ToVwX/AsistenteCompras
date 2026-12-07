"""Clasificador Naive Bayes multinomial para decidir a que agente va la peticion.

Clases:
- "comparar": la peticion pide comparar productos -> comparador.
- "buscar":   la peticion pide encontrar o recomendar -> buscador y recomendador.

P(clase | palabras) ∝ P(clase) * Π P(palabra | clase), con suavizado de Laplace y
logaritmos para evitar underflow.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from app.nlp.extractor import normalizar


EJEMPLOS: dict[str, tuple[str, ...]] = {
    "comparar": (
        "compara el logitech g305 con el g203",
        "comparame estos dos teclados",
        "cual es mejor el g502 o el deathadder",
        "que diferencia hay entre el mx master y el g305",
        "diferencias entre audifonos hyperx y razer",
        "razer kaira x vs hyperx cloud stinger",
        "cual conviene mas entre estos dos monitores",
        "compara los audifonos de sony contra los jbl",
        "cual me recomiendas entre el keychron k2 y el mx keys",
        "en que se diferencian el dualsense y el control de xbox",
        "comparacion de dos mouse gamer",
        "que tiene mejor microfono el solocast o el fifine",
        "es mejor el samsung odyssey o el asus tuf",
        "versus cual elijo",
        "comparar precios y caracteristicas de dos webcams",
    ),
    "buscar": (
        "busco audifonos inalambricos para jugar",
        "necesito un teclado mecanico para programar",
        "recomiendame un mouse barato",
        "quiero un monitor de 144hz por menos de 4000 pesos",
        "que webcam me recomiendas para clases",
        "tengo 1500 pesos para unos audifonos",
        "estoy buscando un microfono para streaming",
        "quiero comprar un control para pc",
        "me interesa un teclado silencioso para oficina",
        "que bocinas compro para mi escritorio",
        "algo bueno para jugar en xbox",
        "necesito un mouse ergonomico para trabajar",
        "dame opciones de audifonos con cancelacion de ruido",
        "un monitor 4k para diseno",
        "uno mas barato por favor",
    ),
}

STOPWORDS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "para", "por",
    "en", "y", "a", "con", "mi", "me", "que", "es", "lo", "al", "se", "su",
}


def tokenizar(texto: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", normalizar(texto)) if t not in STOPWORDS]


class ClasificadorBayes:
    def __init__(self, ejemplos: dict[str, tuple[str, ...]] = EJEMPLOS, alfa: float = 1.0) -> None:
        self.alfa = alfa
        self.clases = list(ejemplos)
        total_docs = sum(len(docs) for docs in ejemplos.values())
        self.log_prior = {c: math.log(len(docs) / total_docs) for c, docs in ejemplos.items()}
        self.conteos = {c: Counter(t for d in docs for t in tokenizar(d)) for c, docs in ejemplos.items()}
        self.total_palabras = {c: sum(conteo.values()) for c, conteo in self.conteos.items()}
        self.vocabulario = {t for conteo in self.conteos.values() for t in conteo}

    def _log_verosimilitud(self, clase: str, token: str) -> float:
        numerador = self.conteos[clase][token] + self.alfa
        denominador = self.total_palabras[clase] + self.alfa * len(self.vocabulario)
        return math.log(numerador / denominador)

    def probabilidades(self, texto: str) -> dict[str, float]:
        tokens = [t for t in tokenizar(texto) if t in self.vocabulario]
        puntajes = {
            c: self.log_prior[c] + sum(self._log_verosimilitud(c, t) for t in tokens)
            for c in self.clases
        }
        maximo = max(puntajes.values())
        exponenciales = {c: math.exp(p - maximo) for c, p in puntajes.items()}
        total = sum(exponenciales.values())
        return {c: round(v / total, 4) for c, v in exponenciales.items()}

    def clasificar(self, texto: str) -> tuple[str, dict[str, float]]:
        probabilidades = self.probabilidades(texto)
        return max(probabilidades, key=probabilidades.get), probabilidades
