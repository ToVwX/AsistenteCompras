"""Genera los embeddings del catalogo y los sube a Supabase (columna productos.embedding).

Uso:
    python scripts/cargar_catalogo.py        # primero: sube productos y resenas
    python scripts/generar_embeddings.py     # despues: ajusta y sube los embeddings

Ajusta un modelo TF-IDF + SVD (ver mcp_server/embeddings.py) sobre el texto de cada producto
del catalogo local, lo guarda en mcp_server/data/modelo_embeddings.pkl (el servidor MCP lo
usa para vectorizar las consultas en el mismo espacio) y sube el vector de cada producto a
Supabase con la clave service_role. Sin Supabase configurado, solo guarda el modelo local
para que la busqueda semantica funcione igual en el respaldo sin red.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp_server import catalogo_local  # noqa: E402
from mcp_server.config import mcp_settings  # noqa: E402
from mcp_server.embeddings import ModeloEmbeddings, RUTA_MODELO, texto_producto  # noqa: E402
from mcp_server.supabase_repo import RepositorioSupabase, RepositorioSupabaseError  # noqa: E402


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("generar_embeddings")


def main() -> int:
    productos = list(catalogo_local.productos_y_resenas()[0].values())
    if not productos:
        logger.error("El catalogo local esta vacio; no hay nada para vectorizar.")
        return 1

    modelo = ModeloEmbeddings()
    modelo.ajustar([texto_producto(p) for p in productos])
    modelo.guardar()
    logger.info("Modelo de embeddings ajustado sobre %s productos y guardado en %s.", len(productos), RUTA_MODELO)

    if not mcp_settings.supabase_enabled:
        logger.warning(
            "SUPABASE_URL/SUPABASE_SERVICE_ROLE_KEY no configurados: el modelo queda listo "
            "para la busqueda semantica local, pero no se subio ningun embedding a Supabase."
        )
        return 0

    repo = RepositorioSupabase()
    subidos = 0
    for producto in productos:
        vector = modelo.vectorizar_uno(texto_producto(producto))
        try:
            repo.actualizar_embedding(producto["id"], vector)
            subidos += 1
        except RepositorioSupabaseError as error:
            logger.error("No se pudo actualizar el embedding de %s: %s", producto["id"], error)
    logger.info("%s/%s embeddings subidos a Supabase.", subidos, len(productos))
    return 0 if subidos == len(productos) else 1


if __name__ == "__main__":
    raise SystemExit(main())
