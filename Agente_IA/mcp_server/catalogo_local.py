"""Catalogo local de respaldo: el mismo `app/multiagente/catalogo.json` que usa
`ServidorToolsLocal`. Lo usa el servidor MCP cuando Supabase no esta configurado (o no
responde), y los scripts `cargar_catalogo.py` / `generar_embeddings.py` como fuente de datos
para llenar Supabase. Mantener un solo catalogo evita que el respaldo local y los datos
reales en Supabase queden desincronizados.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


RUTA_CATALOGO = Path(__file__).resolve().parents[1] / "app" / "multiagente" / "catalogo.json"


def cargar_catalogo(ruta: Path = RUTA_CATALOGO) -> list[dict[str, Any]]:
    return json.loads(ruta.read_text(encoding="utf-8"))


def productos_y_resenas(
    ruta: Path = RUTA_CATALOGO,
) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Devuelve (producto_id -> producto sin resenas, producto_id -> lista de resenas)."""
    datos = cargar_catalogo(ruta)
    productos = {item["id"]: {k: v for k, v in item.items() if k != "resenas"} for item in datos}
    resenas = {item["id"]: item.get("resenas", []) for item in datos}
    return productos, resenas
