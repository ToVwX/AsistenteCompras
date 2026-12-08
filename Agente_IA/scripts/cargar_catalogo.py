"""Carga el catalogo local (app/multiagente/catalogo.json) en Supabase.

Uso:
    python scripts/cargar_catalogo.py

Necesita SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY en el entorno o en .env. Sube los
productos y sus resenas; no genera embeddings (para eso corre despues
`scripts/generar_embeddings.py`). Se puede correr varias veces: los productos se actualizan
por id (upsert) y las resenas solo se insertan si la tabla esta vacia, para no duplicarlas.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp_server import catalogo_local  # noqa: E402
from mcp_server.config import mcp_settings  # noqa: E402
from mcp_server.supabase_repo import RepositorioSupabase, RepositorioSupabaseError  # noqa: E402


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("cargar_catalogo")


def main() -> int:
    if not mcp_settings.supabase_enabled:
        logger.error(
            "Falta SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY en .env; no se puede cargar el catalogo."
        )
        return 1

    datos = catalogo_local.cargar_catalogo()
    productos = [
        {
            "id": item["id"],
            "nombre": item["nombre"],
            "marca": item["marca"],
            "categoria": item["categoria"],
            "precio": item["precio"],
            "conexion": item["conexion"],
            "plataformas": item["plataformas"],
            "caracteristicas": item["caracteristicas"],
            "usos": item["usos"],
        }
        for item in datos
    ]
    resenas = [
        {"producto_id": item["id"], "texto": r["texto"], "calificacion": r["calificacion"]}
        for item in datos
        for r in item.get("resenas", [])
    ]

    repo = RepositorioSupabase()
    try:
        repo.upsert_productos(productos)
        logger.info("%s productos cargados/actualizados en Supabase.", len(productos))
        existentes = repo.obtener_resenas(productos[0]["id"]) if productos else []
        if existentes:
            logger.info(
                "Ya hay resenas en Supabase; no se vuelven a insertar para no duplicarlas. "
                "Borra la tabla resenas primero si quieres recargarlas."
            )
        else:
            repo.upsert_resenas(resenas)
            logger.info("%s resenas cargadas en Supabase.", len(resenas))
    except RepositorioSupabaseError as error:
        logger.error("No se pudo cargar el catalogo: %s", error)
        return 1
    logger.info("Listo. Corre 'python -m scripts.generar_embeddings' para habilitar la busqueda semantica.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
