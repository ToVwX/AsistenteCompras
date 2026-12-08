"""Embeddings ligeros (TF-IDF + SVD / LSA) para la busqueda semantica (RAG) del catalogo.

Se elige TF-IDF + SVD en vez de un modelo de embeddings pesado (sentence-transformers,
OpenAI) porque el catalogo es pequeno, no necesita GPU ni clave de API, es determinista y
corre sin red (importante para las pruebas, que no deben necesitar Internet). Si el equipo
quiere mas calidad semantica despues, basta con cambiar `ModeloEmbeddings.ajustar` y
`vectorizar_uno` por otro proveedor: pgvector, la cache y el resto de las tools no cambian
mientras se respete la misma dimension (`MCP_EMBEDDING_DIM`).

`generar_embeddings.py` ajusta el modelo sobre todo el catalogo y lo guarda en
`mcp_server/data/modelo_embeddings.pkl`; el servidor lo carga para vectorizar las consultas
en el mismo espacio vectorial que los embeddings guardados en Supabase. Sin ese archivo (o
sin Supabase configurado), `modelo_para_catalogo` ajusta uno en memoria sobre el catalogo
local como respaldo.
"""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from mcp_server.config import mcp_settings


RUTA_MODELO = Path(__file__).with_name("data") / "modelo_embeddings.pkl"


class ModeloEmbeddings:
    """Vectoriza texto a un vector denso de `dimension` componentes, normalizado (norma 1)
    para que el producto punto entre vectores sea la similitud coseno."""

    def __init__(self, dimension: int | None = None) -> None:
        self.dimension = dimension or mcp_settings.embedding_dim
        self._vectorizador: TfidfVectorizer | None = None
        self._svd: TruncatedSVD | None = None
        self._dimension_real = self.dimension

    @property
    def ajustado(self) -> bool:
        return self._vectorizador is not None and self._svd is not None

    def ajustar(self, textos: list[str]) -> None:
        if not textos:
            raise ValueError("No hay textos para ajustar el modelo de embeddings.")
        self._vectorizador = TfidfVectorizer(strip_accents="unicode", lowercase=True, min_df=1)
        matriz = self._vectorizador.fit_transform(textos)
        n_componentes = max(1, min(self.dimension, matriz.shape[0] - 1, matriz.shape[1] - 1))
        self._dimension_real = n_componentes
        self._svd = TruncatedSVD(n_components=n_componentes, random_state=0)
        self._svd.fit(matriz)

    def vectorizar(self, textos: Iterable[str]) -> np.ndarray:
        if not self.ajustado:
            raise RuntimeError("El modelo de embeddings no esta ajustado todavia.")
        matriz = self._vectorizador.transform(list(textos))  # type: ignore[union-attr]
        reducida = self._svd.transform(matriz)  # type: ignore[union-attr]
        if self._dimension_real < self.dimension:
            relleno = np.zeros((reducida.shape[0], self.dimension - self._dimension_real))
            reducida = np.hstack([reducida, relleno])
        return normalize(reducida)

    def vectorizar_uno(self, texto: str) -> list[float]:
        return self.vectorizar([texto])[0].tolist()

    def guardar(self, ruta: Path = RUTA_MODELO) -> None:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with ruta.open("wb") as archivo:
            pickle.dump(
                {
                    "vectorizador": self._vectorizador,
                    "svd": self._svd,
                    "dimension": self.dimension,
                    "dimension_real": self._dimension_real,
                },
                archivo,
            )

    @classmethod
    def cargar(cls, ruta: Path = RUTA_MODELO) -> "ModeloEmbeddings":
        with ruta.open("rb") as archivo:
            datos: dict[str, Any] = pickle.load(archivo)
        modelo = cls(dimension=datos["dimension"])
        modelo._vectorizador = datos["vectorizador"]
        modelo._svd = datos["svd"]
        modelo._dimension_real = datos["dimension_real"]
        return modelo


def texto_producto(producto: dict[str, Any]) -> str:
    """Texto que representa un producto para generar su embedding (RAG)."""
    partes = [
        str(producto.get("nombre", "")),
        str(producto.get("marca", "")),
        str(producto.get("categoria", "")),
        " ".join(producto.get("caracteristicas", []) or []),
        " ".join(producto.get("usos", []) or []),
        " ".join(producto.get("conexion", []) or []),
        " ".join(producto.get("plataformas", []) or []),
    ]
    return " ".join(p for p in partes if p)


_modelo_local: ModeloEmbeddings | None = None
_firma_catalogo_local: tuple[str, ...] | None = None


def modelo_para_catalogo(productos: list[dict[str, Any]]) -> ModeloEmbeddings:
    """Modelo ajustado en memoria sobre el catalogo dado (respaldo sin Supabase ni red).

    Se cachea por proceso mientras el catalogo (sus ids) no cambie, para no reajustar en
    cada llamada.
    """
    global _modelo_local, _firma_catalogo_local
    firma = tuple(sorted(p["id"] for p in productos))
    if _modelo_local is None or _firma_catalogo_local != firma:
        modelo = ModeloEmbeddings()
        modelo.ajustar([texto_producto(p) for p in productos])
        _modelo_local, _firma_catalogo_local = modelo, firma
    return _modelo_local
