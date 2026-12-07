# Asistente inteligente de compras de perifericos

Prototipo iniciado en el Entregable 1 y ampliado en la Entrega 3 con la interfaz de tarjetas,
comparacion, Supabase Auth, historial y despliegue en contenedores. Incluye un agente
conversacional con LangChain, memoria corta por sesion, una tool de compatibilidad y un
microservicio FastAPI con interfaz web. Su finalidad es orientar al usuario para elegir perifericos
de acuerdo con su categoria, presupuesto, uso, plataforma y preferencias. La interfaz incluye un
bot animado, indicador de respuesta y lectura por voz desde el navegador.

El sistema no realiza compras, no procesa pagos y no consulta precios o existencias en tiempo
real. Tampoco incluye RAG, base vectorial, Django ni arquitectura multiagente, porque corresponden
a etapas posteriores.

> **¿Vas a integrar tu parte (agentes, MCP, catálogo)?** Empieza por
> [docs/GUIA_EQUIPO.md](docs/GUIA_EQUIPO.md).

## Estructura

```text
Agente_IA/
|-- app/
|   |-- agent.py            # Agente LangChain, AgentResult y modo mock con productos de ejemplo
|   |-- config.py           # Variables de entorno (LLM, Supabase, CORS)
|   |-- main.py             # Microservicio FastAPI: /chat, historial y /config.js
|   |-- memory.py           # Memoria temporal por session_id
|   |-- schemas.py          # Contrato de /chat: tarjetas, comparacion, agentes y tools
|   |-- supabase_client.py  # Supabase Auth e historial de conversaciones
|   |-- tools.py            # Verificacion orientativa de compatibilidad
|   `-- fixtures/productos_ejemplo.json
|-- frontend/
|   |-- index.html          # Interfaz del chat, inicio de sesion e historial
|   |-- app.js              # Conexion con el API, voz e historial
|   |-- render.js           # Tarjetas, comparacion y traza de agentes/tools
|   |-- auth.js             # Supabase Auth en el navegador
|   |-- styles.css
|   `-- bot-compratech.png
|-- docker/                 # Dockerfile del API y de la interfaz (nginx)
|-- deploy/                 # Cloud Build y script de Cloud Run (ver deploy/README.md)
|-- supabase/migrations/    # Tablas del historial con RLS
|-- docs/
|   |-- entrega-3/contrato_chat.md   # Formato de /chat acordado con A y B
|   `-- demo/                        # Casos de prueba y guion de la demo
|-- scripts/probar_casos_demo.py
|-- tests/test_api.py
|-- docker-compose.yml
|-- cli.py
|-- requirements.txt / requirements-dev.txt
`-- .env.example
```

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
controles, bocinas y accesorios. Las recomendaciones se basan en conocimiento general del LLM.
Como esta entrega no incorpora catalogo ni RAG, el usuario debe confirmar precio, existencia,
garantia, compatibilidad y especificaciones en la ficha oficial antes de comprar.

El dominio esta restringido a perifericos. Si el usuario pregunta por cocina, noticias, tareas
escolares, videojuegos u otro tema ajeno, el servicio no responde esa consulta y lo invita a
retomar la eleccion, comparacion, compatibilidad o uso de perifericos.
