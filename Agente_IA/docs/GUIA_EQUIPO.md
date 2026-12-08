# Guía para el equipo: cómo integrar y modificar CompraTech

Este documento es para las Personas A (sistema multiagente) y B (FastAPI, MCP y Supabase).
Explica qué dejó lista la Persona C, dónde conecta cada parte y qué cuidar al modificar.

**Resumen:** la interfaz, el inicio de sesión, el historial y el despliegue ya funcionan. Lo
único que falta para que todo sea real es que **el coordinador devuelva un `AgentResult` con
datos del catálogo**. La interfaz ya sabe dibujarlo.

---

## 1. Cómo está armado

```text
Navegador (frontend/)
   │  POST /chat  { message, session_id }  + token de Supabase opcional
   ▼
FastAPI (app/main.py)
   │  valida la sesión, recupera la memoria y llama a  agent.chat(message, session_id)
   ▼
Agente (app/agent.py)  ← aquí se conecta el coordinador de A
   │  devuelve AgentResult(response, agents_used, tools_used, recommendations, comparison)
   ▼
FastAPI guarda el intercambio en Supabase (si hay sesión) y responde ChatResponse
   ▼
Navegador dibuja: texto + comparación + tarjetas + chips de agentes/tools, y lee el texto en voz alta
```

El contrato completo de `/chat`, con ejemplos JSON y qué significa cada campo, está en
**[docs/entrega-3/contrato_chat.md](entrega-3/contrato_chat.md)**. Léanlo antes de tocar código.

---

## 2. Probar en local (2 minutos)

```powershell
cd "C:\Users\edgar\Documents\AgentesIA\Sistema_ayuda_videojuego\Agente_IA"
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env        # solo la primera vez; luego llenen las claves
python -m uvicorn app.main:app --reload --port 8010
```

Abran http://127.0.0.1:8010. La documentación del API está en http://127.0.0.1:8010/docs.

**Modo de prueba sin gastar tokens:** pongan `AGENT_PROVIDER=mock` en `.env`. Si escriben "Busco
audífonos para Xbox" salen tarjetas de ejemplo; con "Compara dos teclados" sale la tabla lado a
lado. Los datos están en `app/fixtures/productos_ejemplo.json` y en pantalla dicen "Ejemplo".

**Pruebas:**

```powershell
python -m pytest -q
```

No usan red ni tokens. Si su cambio rompe una prueba, revisen si cambió el contrato antes de
"arreglar" la prueba.

---

## 3. Persona A: conectar el coordinador

### Lo único obligatorio

Su coordinador necesita un método `chat(message: str, session_id: str) -> AgentResult`.
`AgentResult` está definido en `app/agent.py`:

```python
from app.agent import AgentResult
from app.schemas import ComparisonProduct, ComparisonView, ProductCard

class Coordinador:
    def __init__(self, settings, memory):
        self.settings = settings
        self.memory = memory   # ConversationMemory compartida; usen session_id como clave

    def chat(self, message: str, session_id: str) -> AgentResult:
        estado = {"peticion": message, "requisitos": {}, "productos": [], "resultados": {}}
        ...
        return AgentResult(
            response="Texto final para el usuario (también se lee en voz alta).",
            agents_used=["coordinador", "buscador", "recomendador"],  # en orden de ejecución
            tools_used=["analizar_peticion", "buscar_productos", "filtrar_presupuesto"],
            recommendations=[
                ProductCard(
                    id="prod-123", nombre="...", marca="...", tipo="audifonos",
                    imagen_url="https://...", precio=1399, fecha_precio="2026-12-01",
                    motivo="Por qué encaja con lo que pidió (1–2 frases).",
                    caracteristicas=["...", "..."], puntuacion=0.86, sentimiento="positivo",
                ),
            ],
            comparison=None,   # o ComparisonView(...) cuando entra el comparador
        )
```

Después cambien **una línea** en `app/main.py`:

```python
agent = ShoppingAssistantAgent(settings=settings, memory=memory)   # actual
agent = Coordinador(settings=settings, memory=memory)               # nuevo
```

Si quieren conservar el agente actual como respaldo, agreguen un valor nuevo de
`AGENT_PROVIDER` (por ejemplo `multiagente`) en `app/config.py` → `Settings.validate()` y elijan
la clase según ese valor.

### Qué dibuja la interfaz con cada campo

| Campo | Se ve como | Notas |
|---|---|---|
| `response` | Texto por secciones + voz | Ver "Formato del texto" abajo; la voz quita los símbolos (`limpiarParaVoz` en `voice.js`) |
| `agents_used` | Chips morados unidos con → | Pónganlos en el orden real; es para la demo |
| `tools_used` | Chips en monoespaciado | Usen el mismo nombre que la tool del MCP |
| `recommendations` | Tarjetas | `nombre` y `motivo` obligatorios; lo demás opcional |
| `comparison` | Tabla lado a lado | Mínimo 2 productos; las claves de `valores` = `criterios` |

- `sentimiento` solo acepta `positivo`, `neutral` o `negativo` (sale de su diccionario de reseñas).
- `puntuacion` va de 0 a 1.
- `tipo`: usen `audifonos`, `teclado`, `mouse`, `monitor`, `webcam`, `microfono`, `control` o
  `bocina` para que la etiqueta salga bien escrita.
- **No pongan `es_ejemplo=True`** en datos reales; muestra la etiqueta "Ejemplo".
- Si mandan `comparison` y `recommendations` a la vez, la tabla se dibuja primero.

### Formato del texto de `response`

La interfaz (`frontend/format.js`) convierte Markdown sencillo en bloques limpios y nunca muestra
los símbolos. El prompt actual (`SYSTEM_PROMPT` en `app/agent.py`) ya le pide al LLM este formato;
si escriben prompts nuevos para sus agentes, pidan lo mismo:

- Una o dos frases de resumen al inicio, sin título.
- Secciones con `### Título` (por ejemplo: Qué buscar, Opciones, Diferencias clave,
  Mi recomendación, Antes de comprar). Un título que contenga "recomendación" sale resaltado en verde.
- Viñetas con `- ` y pasos o preguntas con `1. `.
- `**negritas**` solo para nombres de producto o datos clave.
- Sin emojis (se quitan solos), tablas (se ven, pero mejor usar `comparison`) ni separadores.

Para ver cómo queda cada tipo de respuesta, abran los ejemplos de la interfaz (panel izquierdo
o botones del mensaje de bienvenida). Están en `frontend/examples.js` y no llaman al API.

### Cuidado con

- **`session_id` no siempre es el UUID de la conversación.** Con sesión iniciada llega como
  `"<user_id>:<conversation_id>"` para separar la memoria de cada usuario. Trátenlo como una clave
  opaca: no lo partan ni lo validen como UUID.
- **Memoria:** `ConversationMemory` (`app/memory.py`) guarda mensajes de LangChain (`HumanMessage`,
  `AIMessage`). Al reiniciar el servidor, `main.py` la vuelve a llenar desde Supabase con los
  últimos mensajes del usuario. Si guardan el estado compartido en otro lado, no dependan de que
  sobreviva a un reinicio.
- **Filtro de dominio:** `_is_in_scope` en `agent.py` rechaza temas que no son periféricos antes
  de llamar al LLM. Si lo reemplazan, las preguntas fuera de tema deben devolver `agents_used=[]`
  y `tools_used=[]` (hay una prueba que revisa `tools_used`).
- **Errores:** si `chat()` lanza una excepción, el API responde 503 con un mensaje genérico. Para
  fallas de una tool, mejor devuelvan una respuesta de respaldo en `response` que lanzar.

---

## 4. Persona B: FastAPI, MCP y Supabase

### `/chat` ya existe

No hace falta crear otro endpoint: `/chat` ya valida, llama al agente, guarda el historial y
devuelve el contrato. Su trabajo es que las tools devuelvan los datos para llenar `ProductCard`:

| Campo de la tarjeta | Columna sugerida del catálogo |
|---|---|
| `id` | id del producto |
| `nombre`, `marca`, `tipo` | nombre, marca, tipo |
| `imagen_url` | URL pública (bucket de Supabase Storage o la del fabricante) |
| `precio`, `moneda`, `fecha_precio` | precio, `MXN`, fecha en que se consultó |
| `url` | ficha del fabricante o tienda |
| `caracteristicas` | lista corta (máx. 4 se muestran) |

Las imágenes deben ser `https` y accesibles sin sesión; si fallan, la tarjeta muestra un marcador.

### Supabase: qué ya existe

- `supabase/migrations/20261207000000_historial_conversaciones.sql` crea `conversations` y
  `messages` con RLS. **No las usen para el log de tools**; creen sus propias tablas en otra
  migración (por ejemplo `20261208000000_catalogo.sql`, `..._log_tools.sql`).
- El historial guarda en `messages.payload` las tarjetas, la comparación, los agentes y las tools
  de cada respuesta. Si cambian el contrato, las conversaciones viejas se siguen viendo porque la
  interfaz ignora campos que no conoce.
- El API habla con Supabase usando el **token del usuario + la clave anon** (`app/supabase_client.py`),
  así RLS protege los datos. Para el catálogo y el log probablemente necesiten la clave
  `service_role` **solo del lado del servidor**: agréguenla como `SUPABASE_SERVICE_ROLE_KEY` en
  Secret Manager, nunca en `config.js`, el frontend ni el repositorio.

### Servidor MCP

Ya existe en [`mcp_server/`](../mcp_server/README.md), con su `Dockerfile` (`$PORT`, ruta
`/mcp`) y las tools del contrato (`buscar_productos` con RAG/pgvector, `analizar_peticion`,
`filtrar_presupuesto`, `comparar_productos`, `obtener_producto`, `obtener_resenas`,
`verificar_compatibilidad`). Sin Supabase configurado usa `catalogo.json` como respaldo, asi
que corre igual sin configuracion adicional. Para conectarlo al Coordinador, definan
`MCP_SERVER_URL` (ver `.env.example`); `app/main.py` ya hace el cambio automaticamente.

- `docker compose --profile mcp up --build` levanta el servicio `mcp` (puerto 8020) y el API
  recibe `MCP_SERVER_URL=http://mcp:8080/mcp`.
- Pendiente (no bloquea la demo local): agregar un paso en `deploy/cloudbuild.yaml` y un
  `gcloud run deploy compratech-mcp` en `deploy/desplegar_cloudrun.ps1` para Cloud Run (los
  pasos generales están en [deploy/README.md](../deploy/README.md)).

### Variables de entorno

Cada variable nueva va en **tres lugares**:

1. `.env.example`, con un comentario (sin el valor real).
2. `app/config.py` → `Settings`, si la usa el API.
3. `deploy/desplegar_cloudrun.ps1`: `--set-env-vars` si no es secreta, `--set-secrets` si lo es.

---

## 5. Mapa de archivos: quién es dueño de qué

| Archivo | Dueño | ¿Pueden tocarlo? |
|---|---|---|
| `app/agent.py` | A | Sí. Mantengan `AgentResult` y el modo mock (lo usan las pruebas y la demo sin Internet) |
| `app/tools.py` | A/B | Sí |
| `app/schemas.py` | C (contrato) | Solo de acuerdo con C: cada cambio afecta `render.js` |
| `app/main.py` | B/C | Sí, con cuidado en `current_user`, `memory_key` y el guardado de historial |
| `app/config.py` | Todos | Sí, agregando variables (ver sección 4) |
| `app/supabase_client.py` | C | Auth e historial; el catálogo va en otro módulo |
| `app/memory.py` | A | Sí |
| `frontend/*` | C | Avisen a C antes de cambiar la interfaz |
| `docker/`, `docker-compose.yml`, `deploy/` | C | B agrega el servicio MCP |
| `supabase/migrations/` | B/C | Agreguen archivos nuevos; no editen los ya aplicados |
| `tests/test_api.py` | Todos | Agreguen pruebas para sus tools y agentes |

---

## 6. Cosas que se rompen fácil

- **Caché del navegador:** si cambian algo en `frontend/`, suban el número de versión
  (`?v=4` → `?v=5`) en `index.html` y en los `import` de `app.js`, o el navegador seguirá usando
  los archivos anteriores.
- **Voz:** `frontend/voice.js` lee por frases. Así funciona la pausa y Chrome no corta las
  respuestas largas. Al pausar se detiene la frase actual y al continuar se repite desde su inicio.
- **Scripts `.sh` y finales de línea:** `docker/web/40-compratech-config.sh` debe tener finales
  LF (lo asegura `.gitattributes`). Con CRLF el contenedor web no arranca.
- **`config.js` es público:** cualquiera puede leerlo en el navegador. Solo lleva la URL del API,
  la URL de Supabase y la clave anon.
- **CORS:** en Cloud Run la interfaz y el API tienen dominios distintos. Si cambia la URL de la
  interfaz, actualicen `CORS_ORIGINS` del API (el script lo hace solo).
- **Una instancia del API:** Cloud Run usa `--max-instances 1` porque la memoria corta vive en RAM.
  Si suben a más instancias, la memoria tiene que pasar a Supabase o Redis.
- **Nunca suban `.env`.** Ya está en `.gitignore`; revisen `git status` antes de cada commit.

---

## 7. Checklist de integración

- [x] **Semana 1:** A, B y C acuerdan el contrato de `/chat` y las entradas/salidas de cada tool.
- [x] B: catálogo en Supabase (migración + script `cargar_catalogo.py`) y script de embeddings
      (`generar_embeddings.py`, TF-IDF + SVD). Faltan imágenes reales (`imagen_url`) por producto.
- [x] B: servidor MCP en `mcp_server/` con su Dockerfile.
- [x] A: coordinador devolviendo `AgentResult`; `app/main.py` ya usa `Coordinador`.
- [x] A: el comparador llena `comparison`.
- [x] Todos: `python -m pytest -q` en verde; agregar pruebas de sus tools.
- [ ] C: ejecutar la migración del historial y configurar Auth en Supabase ([deploy/README.md](../deploy/README.md)).
- [ ] C: desplegar en Cloud Run y correr `scripts/probar_casos_demo.py --url <api>`.
- [ ] Todos: ensayar con [docs/demo/guion_demo.md](demo/guion_demo.md).

Cualquier duda sobre la interfaz, el contrato o el despliegue: Persona C.
