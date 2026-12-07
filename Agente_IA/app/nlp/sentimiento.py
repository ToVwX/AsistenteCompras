"""Sentimiento de resenas con un diccionario de palabras positivas y negativas.

Reglas:
- Las frases de varias palabras se evaluan antes que las palabras sueltas.
- Un negador ("no", "nunca", "ni", "tampoco") invierte la polaridad de las 3 palabras siguientes.
- Un intensificador ("muy", "super", ...) multiplica por 1.5 la siguiente palabra con polaridad.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.nlp.extractor import normalizar


POSITIVAS = {
    "bueno", "buena", "buenos", "buenas", "buen", "excelente", "excelentes", "genial",
    "perfecto", "perfecta", "perfectos", "increible", "increibles", "encanta", "encantan",
    "comodo", "comoda", "comodos", "comodas", "comodisimo", "recomendable", "recomendables",
    "recomiendo", "solido", "solida", "duradero", "duradera", "preciso", "precisa",
    "precisos", "claro", "clara", "nitido", "nitida", "rapido", "rapidos", "ligero",
    "ligeros", "silencioso", "fluido", "fluidos", "util", "utiles", "facil", "confiable",
    "resistente", "satisfecho", "cumple", "cumplen", "mejor", "ideal", "fantastico",
    "calidad", "bonito", "barato", "baratos", "baratas",
}

NEGATIVAS = {
    "malo", "mala", "malos", "malas", "pesimo", "pesima", "terrible", "horrible",
    "incomodo", "incomoda", "incomodos", "falla", "fallan", "fallo", "roto", "rompio",
    "lento", "lenta", "ruidoso", "ruidosa", "defectuoso", "decepcion", "decepcionante",
    "problema", "problemas", "fragil", "endeble", "molesto", "molesta", "pobre", "pobres",
    "caro", "cara", "caros", "aprieta", "rigido", "confuso", "drift", "latencia", "eco",
    "fuga", "peor", "tambalea", "devolvi", "calienta", "desconecta", "desconectan",
}

FRASES_POSITIVAS = (
    "vale la pena", "valen la pena", "relacion calidad precio", "lo recomiendo",
    "los recomiendo", "funciona bien", "funciona perfecto", "sin latencia", "plug and play",
)
FRASES_NEGATIVAS = (
    "deja de funcionar", "dejo de funcionar", "no sirve", "no funciona", "plastico barato",
    "se siente barato", "se sienten algo baratos", "dura poco", "muchos recursos",
)
# Frases neutras que contienen palabras con polaridad y se eliminan antes de puntuar.
FRASES_NEUTRAS = ("cancelacion de ruido", "para el precio", "para su precio")

NEGADORES = {"no", "nunca", "ni", "tampoco", "sin"}
INTENSIFICADORES = {"muy", "super", "bastante", "demasiado", "realmente", "muchisimo"}
VENTANA_NEGACION = 3


@dataclass
class Sentimiento:
    puntaje: float          # entre -1 y 1
    etiqueta: str           # positivo | neutral | negativo
    positivas: list[str]
    negativas: list[str]


def analizar_sentimiento(texto: str) -> Sentimiento:
    limpio = normalizar(texto)
    for frase in FRASES_NEUTRAS:
        limpio = limpio.replace(frase, " ")

    positivo = negativo = 0.0
    encontradas_pos: list[str] = []
    encontradas_neg: list[str] = []
    for frase in FRASES_POSITIVAS:
        if frase in limpio:
            positivo += 1
            encontradas_pos.append(frase)
            limpio = limpio.replace(frase, " ")
    for frase in FRASES_NEGATIVAS:
        if frase in limpio:
            negativo += 1
            encontradas_neg.append(frase)
            limpio = limpio.replace(frase, " ")

    negacion_restante = 0
    peso = 1.0
    for palabra in re.findall(r"[a-z0-9]+", limpio):
        if palabra in NEGADORES:
            negacion_restante = VENTANA_NEGACION
            continue
        if palabra in INTENSIFICADORES:
            peso = 1.5
            continue
        polaridad = 1 if palabra in POSITIVAS else -1 if palabra in NEGATIVAS else 0
        if polaridad and negacion_restante:
            polaridad = -polaridad
        if polaridad > 0:
            positivo += peso
            encontradas_pos.append(palabra)
        elif polaridad < 0:
            negativo += peso
            encontradas_neg.append(palabra)
        if polaridad:
            peso = 1.0
        negacion_restante = max(0, negacion_restante - 1)

    total = positivo + negativo
    puntaje = 0.0 if total == 0 else round((positivo - negativo) / total, 3)
    etiqueta = "positivo" if puntaje > 0.2 else "negativo" if puntaje < -0.2 else "neutral"
    return Sentimiento(puntaje, etiqueta, encontradas_pos, encontradas_neg)


def sentimiento_promedio(textos: list[str]) -> Sentimiento:
    """Promedia varias resenas de un mismo producto."""
    if not textos:
        return Sentimiento(0.0, "neutral", [], [])
    analisis = [analizar_sentimiento(t) for t in textos]
    puntaje = round(sum(a.puntaje for a in analisis) / len(analisis), 3)
    etiqueta = "positivo" if puntaje > 0.2 else "negativo" if puntaje < -0.2 else "neutral"
    return Sentimiento(
        puntaje,
        etiqueta,
        [p for a in analisis for p in a.positivas],
        [n for a in analisis for n in a.negativas],
    )
