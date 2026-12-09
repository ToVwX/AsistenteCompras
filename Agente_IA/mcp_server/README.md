# Servidor MCP (Persona B)

Servidor [MCP](https://modelcontextprotocol.io/) real (protocolo `streamable-http`, paquete
`mcp`) con las tools de `app/multiagente/contratos.py`: catalogo, busqueda semantica (RAG),
PLN, presupuesto, resenas, compatibilidad, comparacion de productos y busqueda en internet.

## Como corre

- **Con Supabase** (`SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` en `.env`): el catalogo, las
  resenas y el log de tools viven en Supabase (`supabase/migrations/20261208000000_catalogo.sql`
  y `..._log_tools.sql`), y `buscar_productos` puede ordenar por similitud coseno con pgvector.
- **Sin Supabase**: cada tool cae a `app/multiagente/catalogo.json` (el mismo catalogo que usa
  `ServidorToolsLocal`), con una busqueda semantica equivalente calculada en memoria. El chat
  nunca se queda sin respuesta por falta de Supabase.

## Busqueda en internet (`buscar_en_internet`)

El agente buscador consulta primero la base con `buscar_productos(solo_con_url=True)`. Si hay
al menos 3 productos reales (con `url` de tienda y precio de los ultimos 7 dias) usa esos y no
sale a internet. Si faltan, llama a `buscar_en_internet`, que:

1. Arma la consulta con los requisitos (categoria, caracteristicas, conexion, uso, plataforma,
   marca) y busca en Google Shopping Mexico via [Serper.dev](https://serper.dev)
   (`SERPER_API_KEY` en `.env`).
2. Toma precio, enlace e imagen tal cual del resultado; deduce categoria, conexion,
   caracteristicas y usos del titulo con las reglas del PLN (sin LLM, para no inventar datos).
   Descarta accesorios, usados, otras categorias y resultados sin precio o sin enlace.
3. Aplica presupuesto, marca y conexion, y elige los 3 mejores modelos distintos.
4. Los guarda en `productos_perifericos` (con embedding) para que la siguiente peticion
   parecida los tome de la base. `updated_at` marca cuando se consulto el precio.

Sin `SERPER_API_KEY` la tool no hace nada y se muestran los productos de ejemplo.

## Probar en local

```powershell
python -m pip install -r requirements.txt
python -m mcp_server.server          # escucha en http://localhost:8080/mcp
```

Con Docker: `docker compose --profile mcp up --build` (puerto 8020, ver `docker-compose.yml`).

Para que el sistema multiagente (Persona A) use este servidor en vez del catalogo local,
define `MCP_SERVER_URL=http://localhost:8020/mcp` en `.env` del API: `app/main.py` conecta
automaticamente un `ClienteMCP` en vez de `ServidorToolsLocal`.

## Llenar el catalogo real y sus embeddings

```powershell
python scripts/cargar_catalogo.py        # sube app/multiagente/catalogo.json a Supabase
python scripts/generar_embeddings.py     # ajusta el modelo y sube los embeddings
```

`generar_embeddings.py` tambien guarda el modelo ajustado en
`mcp_server/data/modelo_embeddings.pkl` (no se versiona, ver `.gitignore`): el servidor lo
usa para vectorizar las consultas en el mismo espacio que los embeddings guardados en
Supabase. Sin ese archivo, el servidor ajusta uno temporal en memoria (mas lento, pero sigue
funcionando).

## Por que TF-IDF + SVD y no un modelo de embeddings pesado

Se eligio TF-IDF + SVD (LSA, en `mcp_server/embeddings.py`) en vez de sentence-transformers
u OpenAI porque el catalogo es pequeno (decenas de productos), no necesita GPU ni clave de
API, es determinista y corre sin red — importante porque las pruebas del proyecto
(`pytest -q`) no deben necesitar Internet. La dimension (`MCP_EMBEDDING_DIM`, 64 por defecto)
y el resto del sistema (pgvector, cache, tools) no cambian si despues se quiere otro
proveedor de embeddings: solo hay que cambiar `ModeloEmbeddings.ajustar`/`vectorizar_uno`.

## Confiabilidad y costo

- **Reintentos y respaldo** (`retry.py`): cada tool se reintenta ante errores transitorios
  (`MCP_MAX_RETRIES`) y, si sigue fallando, cae al catalogo local en vez de romper el chat.
- **Cache** (`cache.py`): evita repetir busquedas semanticas y llamadas a Supabase para los
  mismos argumentos (`MCP_CACHE_TTL_SECONDS`).
- **Limite de tokens** (`cache.limitar_tokens`): recorta el texto de las resenas y limita
  cuantas se devuelven por producto (`MCP_TOOL_TEXT_TOKEN_LIMIT`,
  `MCP_RESENAS_MAX_POR_PRODUCTO`) para no inflar el costo del LLM que redacta la respuesta.
- **Log de tools** (`logging_tools.py`): cada llamada (entrada, salida, razon, exito,
  duracion) se guarda en `public.tool_logs` si Supabase esta configurado; si no, se registra
  con el logger estandar. Un fallo al guardar el log nunca rompe la tool.

Todas las variables se documentan en `.env.example`.
