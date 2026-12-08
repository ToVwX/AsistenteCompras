# Asistente inteligente de compras de perifericos

Asistente de compras de perifericos con un sistema multiagente en LangChain (Entregas 3 y 4):
un coordinador que interpreta la peticion con PLN basado en reglas, decide la ruta con Bayes y
planifica con busqueda en espacio de estados (BFS/DFS), y tres agentes especializados (buscador,
recomendador y comparador) que consultan las tools del servidor MCP. Se expone con FastAPI y una
interfaz web con tarjetas, comparacion, Supabase Auth, historial, bot animado y lectura por voz,
desplegable en contenedores.

El sistema no realiza compras, no procesa pagos y no consulta precios o existencias en tiempo
real. Los precios del catalogo de ejemplo son de referencia.

> **¿Vas a integrar tu parte (agentes, MCP, catálogo)?** Empieza por
> [docs/GUIA_EQUIPO.md](docs/GUIA_EQUIPO.md).

## Estructura

```text
Agente_IA/
|-- app/
|   |-- agent.py            # Agente conversacional, AgentResult y modo mock
|   |-- config.py           # Variables de entorno (LLM, Supabase, CORS)
|   |-- main.py             # Microservicio FastAPI: /chat, historial y /config.js
|   |-- memory.py           # Memoria temporal por session_id
|   |-- schemas.py          # Contrato de /chat: tarjetas, comparacion, agentes y tools
|   |-- supabase_client.py  # Supabase Auth e historial de conversaciones
|   |-- tools.py            # Verificacion orientativa de compatibilidad
|   |-- fixtures/productos_ejemplo.json
|   |-- nlp/
|   |   |-- extractor.py    # Requisitos con regex y listas
|   |   `-- sentimiento.py  # Sentimiento de resenas con diccionario
|   `-- multiagente/
|       |-- coordinador.py    # Flujo, Bayes, planificacion y respuesta
|       |-- buscador.py       # Agente buscador
|       |-- recomendador.py   # Reglas de presupuesto y compatibilidad
|       |-- comparador.py     # Agente comparador
|       |-- agente_base.py    # Agente como RunnableLambda de LangChain
|       |-- estado.py         # Estado compartido entre agentes
|       |-- bayes.py          # Naive Bayes: comparar o buscar
|       |-- planificador.py   # Espacio de estados, BFS y DFS
|       |-- contratos.py      # Entrada/salida de las tools MCP (acuerdo A-B)
|       |-- herramientas_comunes.py  # Logica de analizar_peticion/filtrar_presupuesto/comparar_productos
|       |-- servidor_local.py # Tools locales (catalogo.json) para pruebas y respaldo sin red
|       `-- catalogo.json     # Catalogo de ejemplo (tambien usado por mcp_server/ y los scripts)
|-- mcp_server/              # Servidor MCP real (Persona B): RAG, PLN, Supabase, cache y log
|   |-- server.py             # Servidor MCP (streamable-http) con las tools del contrato
|   |-- herramientas.py       # Implementacion real de cada tool (Supabase o catalogo local)
|   |-- cliente.py            # Cliente MCP para el Coordinador (con reintentos y respaldo)
|   |-- embeddings.py         # Embeddings TF-IDF + SVD para la busqueda semantica (RAG)
|   |-- supabase_repo.py      # Acceso a Supabase con la clave service_role
|   |-- cache.py / retry.py / logging_tools.py  # Cache, reintentos y log de tools
|   `-- Dockerfile
|-- scripts/
|   |-- cargar_catalogo.py      # Sube app/multiagente/catalogo.json a Supabase
|   |-- generar_embeddings.py   # Ajusta y sube los embeddings del catalogo
|   `-- probar_casos_demo.py
|-- frontend/
|   |-- index.html          # Interfaz del chat, inicio de sesion e historial
|   |-- app.js              # Conexion con el API, voz e historial
|   |-- render.js           # Tarjetas, comparacion y traza de agentes/tools
|   |-- auth.js             # Supabase Auth en el navegador
|   |-- styles.css
|   `-- bot-compratech.png
|-- docker/                 # Dockerfile del API y de la interfaz (nginx)
|-- deploy/                 # Cloud Build y script de Cloud Run (ver deploy/README.md)
|-- supabase/migrations/    # Historial (C), catalogo+pgvector y log de tools (B), con RLS
|-- docs/
|   |-- entrega-3/contrato_chat.md   # Formato de /chat acordado con A y B
|   `-- demo/                        # Casos de prueba y guion de la demo
|-- scripts/
|   |-- cargar_catalogo.py
|   |-- generar_embeddings.py
|   `-- probar_casos_demo.py
|-- tests/
|   |-- test_api.py
|   |-- test_multiagente.py
|   `-- test_mcp_tools.py
|-- docker-compose.yml
|-- cli.py
|-- requirements.txt / requirements-dev.txt
`-- .env.example
```

## Sistema multiagente

Flujo de una peticion en `POST /chat`:

1. **PLN con reglas** (`app/nlp/extractor.py`): obtiene categoria, presupuesto, marcas, conexion,
   plataforma, uso, caracteristicas deseadas y excluidas ("sin RGB") y modelos a comparar.
2. **Bayes** (`bayes.py`): un Naive Bayes multinomial clasifica la peticion como `comparar` o
   `buscar` y devuelve las probabilidades.
3. **Planificacion** (`planificador.py`): el coordinador arma un problema de espacio de estados
   (hechos + acciones con precondiciones y efectos). Si la peticion pide comparar, la meta es
   `comparacion` y entra el comparador; si no, la meta es `recomendacion` y el plan pasa por
   buscador y recomendador. El plan se obtiene con BFS (por defecto, plan mas corto) o DFS.
4. **Ejecucion**: el coordinador llama a cada agente como funcion con un `EstadoCompartido`
   (peticion, requisitos, productos, resenas, compatibilidad, resultados). Si una accion falla
   se replanifica: modelos no encontrados -> busqueda por categoria; nada compatible con la
   conexion pedida -> alternativas con otra conexion.
5. **Respuesta**: con Groq, el LLM redacta usando solo los datos del estado; en modo mock se usa
   una plantilla. Saludos y preguntas sin producto concreto pasan al agente conversacional.

Planes que produce BFS:

```text
buscar:   buscador.buscar_productos -> coordinador.obtener_resenas
          -> recomendador.verificar_compatibilidad -> recomendador.recomendar
comparar: comparador.obtener_productos_nombrados -> coordinador.obtener_resenas
          -> comparador.comparar
```

El recomendador aplica reglas duras (presupuesto con 15 % de tolerancia, compatibilidad con la
plataforma y conexion, caracteristicas excluidas) y reglas de preferencia (caracteristicas, uso,
marca, sentimiento de resenas y precio).

### Contrato de tools del servidor MCP (Persona B)

Definido en `app/multiagente/contratos.py`. Valores canonicos de categoria, conexion y
plataforma documentados en ese archivo.

| Tool | Entrada | Salida |
| --- | --- | --- |
| `buscar_productos` | `categoria`, `precio_min`, `precio_max`, `marcas[]`, `conexion[]`, `caracteristicas[]`, `consulta_semantica`, `limite` | `productos[]`, `total` |
| `obtener_producto` | `consulta` (id o nombre del modelo) | `producto` o `null` |
| `obtener_resenas` | `producto_id` | `producto_id`, `resenas[]` (`texto`, `calificacion` 1-5) |
| `verificar_compatibilidad` | `producto_id`, `plataforma`, `conexion[]` | `producto_id`, `compatible`, `motivo` |
| `analizar_peticion` | `texto` | categoria, presupuesto, marcas, conexion, plataforma, usos, caracteristicas... (PLN) |
| `filtrar_presupuesto` | `productos[]`, `presupuesto_min`, `presupuesto_max`, `estricto`, `tolerancia` | `dentro[]`, `con_tolerancia[]`, `descartados[]` |
| `comparar_productos` | `producto_ids[]` (2 o mas) | `filas[]`, `ganador_por_criterio`, `ganador_id`, `resumen` |

`ServidorToolsLocal` (`app/multiagente/servidor_local.py`) implementa las mismas tools sobre
`catalogo.json`, sin red: es el respaldo que usan Persona A y las pruebas. El servidor MCP
real vive en [`mcp_server/`](mcp_server/README.md): con `consulta_semantica`, `buscar_productos`
hace busqueda semantica (RAG, pgvector) sobre el catalogo en Supabase; sin Supabase configurado
cae al mismo `catalogo.json`. Para que el Coordinador use el servidor real en vez del catalogo
local basta con definir `MCP_SERVER_URL` (ver `.env.example`): `app/main.py` pasa entonces un
`ClienteMCP` (con reintentos y respaldo automatico al catalogo local) en vez de
`ServidorToolsLocal`.

## Instalacion en Windows PowerShell

```powershell
cd "C:\Users\edgar\Documents\AgentesIA\Sistema_ayuda_videojuego\Agente_IA"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

En este workspace el proyecto puede reutilizar `API_KEY_GROQ` del agente anterior. Para una
instalacion independiente, completa `GROQ_API_KEY` en el archivo `.env`.

## Probar por terminal

```powershell
python cli.py
```

Ejemplo de conversacion:

```text
Tu: Busco audifonos inalambricos para jugar en Xbox y tengo 1500 pesos.
CompraTech: ...
Tu: Prefiero comodidad y no me importa que no tengan RGB. ¿Cual elegirias?
CompraTech: ...
```

## Probar el microservicio

```powershell
python -m uvicorn app.main:app --reload --port 8010
```

Abre `http://127.0.0.1:8010` para usar el chat web. La documentacion interactiva de la API esta
en `http://127.0.0.1:8010/docs`. Tambien puedes enviar una solicitud desde otra terminal:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8010/chat `
  -ContentType 'application/json' `
  -Body '{"message":"Busco un teclado mecanico silencioso para programar, presupuesto 1800 pesos","session_id":"comprador-01"}'
```

Conserva el mismo `session_id` para que el agente recuerde presupuesto y preferencias durante la
conversacion.

Endpoints disponibles:

- `GET /health`: comprueba el estado del servicio.
- `POST /chat`: envia una solicitud y devuelve texto, tarjetas, comparacion, agentes y tools.
  El formato completo esta en [docs/entrega-3/contrato_chat.md](docs/entrega-3/contrato_chat.md).
- `DELETE /sessions/{session_id}`: borra la memoria temporal de esa conversacion.
- `GET /conversations`, `GET /conversations/{id}/messages`, `DELETE /conversations/{id}`:
  historial del usuario (requieren sesion de Supabase).
- `GET /config.js`: configuracion publica de la interfaz.

Para ver las tarjetas y la comparacion sin gastar tokens, arranca con `AGENT_PROVIDER=mock` y
escribe, por ejemplo, "Busco audifonos para Xbox" o "Compara dos teclados". Esos productos son de
ejemplo y aparecen marcados asi en la interfaz.

## Inicio de sesion, Docker y Cloud Run

- Supabase Auth e historial: completa `SUPABASE_URL` y `SUPABASE_ANON_KEY` en `.env` y ejecuta la
  migracion de `supabase/migrations/`. Sin esas variables la app funciona sin cuentas.
- Docker local: `docker compose up --build` (interfaz en 8080, API en 8010).
- Cloud Run: `.\deploy\desplegar_cloudrun.ps1 -ProjectId TU_PROYECTO`.

Los pasos completos estan en [deploy/README.md](deploy/README.md). El guion y los casos de la
demo estan en [docs/demo/guion_demo.md](docs/demo/guion_demo.md).

## Configuracion de Groq

```dotenv
AGENT_PROVIDER=groq
GROQ_API_KEY=tu_clave
GROQ_MODEL=qwen/qwen3.8-27b
GROQ_MAX_OUTPUT_TOKENS=500
MAX_HISTORY_MESSAGES=12
PLANIFICADOR=bfs   # o dfs
```

El limite de salida evita exceder la cuota por minuto del prototipo. Nunca publiques el archivo
`.env` ni solicites al usuario datos bancarios.

## Ejecutar pruebas

```powershell
pytest -q
```

Las pruebas usan el modo `mock` y un Supabase simulado, por lo que no consumen tokens ni
necesitan red. Este modo solo valida el contrato
de la API; las recomendaciones naturales se generan con `AGENT_PROVIDER=groq`.

## Alcance de las recomendaciones

El agente puede orientar sobre audifonos, teclados, ratones, monitores, webcams, microfonos,
controles, bocinas y accesorios. Las recomendaciones salen del catalogo que entregan las tools
(por ahora el catalogo de ejemplo); el usuario debe confirmar precio, existencia, garantia,
compatibilidad y especificaciones en la ficha oficial antes de comprar.

El dominio esta restringido a perifericos. Si el usuario pregunta por cocina, noticias, tareas
escolares, videojuegos u otro tema ajeno, el servicio no responde esa consulta y lo invita a
retomar la eleccion, comparacion, compatibilidad o uso de perifericos.
