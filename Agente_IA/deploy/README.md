# Despliegue: Supabase, Docker y Google Cloud Run

## Servicios

| Servicio | Dockerfile | Puerto local | Cloud Run |
|---|---|---|---|
| API (FastAPI + agentes) | `docker/api.Dockerfile` | 8010 | `compratech-api` |
| Interfaz (nginx) | `docker/web.Dockerfile` | 8080 | `compratech-web` |
| Servidor MCP (Persona B) | `mcp_server/Dockerfile` | 8020 | por agregar al script |

El API también sirve la interfaz en `/`. En Cloud Run se usa el servicio `web` aparte, que llama
al API por su URL pública (`API_BASE_URL`). El API solo acepta peticiones desde esa URL
(`CORS_ORIGINS`).

## 1. Supabase: inicio de sesión e historial

1. En el proyecto de Supabase, abre **SQL Editor**, pega el contenido de
   `supabase/migrations/20261207000000_historial_conversaciones.sql` y ejecútalo. Crea las tablas
   `conversations` y `messages` con RLS: cada usuario solo ve lo suyo.
2. En **Authentication → Providers**, deja activo **Email**. Para la demo puedes desactivar
   "Confirm email" y así crear cuentas sin esperar el correo.
3. En **Project Settings → API**, copia la **Project URL** y la clave **anon public** a tu `.env`:
   ```dotenv
   SUPABASE_URL=https://xxxx.supabase.co
   SUPABASE_ANON_KEY=eyJ...
   ```
   La clave `service_role` no se usa en este proyecto. Nunca la pongas en `.env`, en el frontend
   ni en el repositorio.
4. Cuando tengas la URL pública de la interfaz, agrégala en **Authentication → URL Configuration**
   (Site URL y Redirect URLs).

Sin `SUPABASE_URL` ni `SUPABASE_ANON_KEY` la app funciona igual, pero sin el botón "Entrar" ni el
historial.

## 2. Probar en local con Docker

Necesitas Docker Desktop abierto.

```powershell
docker compose up --build
```

- Interfaz: http://localhost:8080
- API: http://localhost:8010/docs

Para levantar también el servidor MCP cuando exista la carpeta `mcp_server/`:

```powershell
docker compose --profile mcp up --build
```

Las claves se leen de `.env` al arrancar el contenedor. `.dockerignore` evita que `.env` se copie
dentro de las imágenes.

## 3. Publicar en Google Cloud Run

Requisitos: [gcloud CLI](https://cloud.google.com/sdk/docs/install), un proyecto de Google Cloud
con facturación activa y permisos de Owner o Editor.

### Una sola vez: guardar la clave del LLM en Secret Manager

La clave no se pasa como parámetro ni queda en el historial de la terminal: se lee de un archivo
temporal que borras al terminar.

```powershell
gcloud auth login
gcloud config set project TU_PROYECTO
gcloud services enable secretmanager.googleapis.com
gcloud secrets create groq-api-key --replication-policy=automatic
notepad groq_key.txt
gcloud secrets versions add groq-api-key --data-file=groq_key.txt
Remove-Item groq_key.txt
```

Para cambiar la clave después, repite solo el `versions add`. Cloud Run toma la versión `latest`
en el siguiente despliegue.

Opcional, voz de ElevenLabs (mismo procedimiento con otro secreto):

```powershell
gcloud secrets create elevenlabs-api-key --replication-policy=automatic
notepad elevenlabs_key.txt
gcloud secrets versions add elevenlabs-api-key --data-file=elevenlabs_key.txt
Remove-Item elevenlabs_key.txt
```

Y agrega `-ElevenLabsSecret elevenlabs-api-key` al desplegar. Para subir la interfaz a Hostinger
en vez de Cloud Run, ver [HOSTINGER.md](HOSTINGER.md).

### Desplegar

```powershell
.\deploy\desplegar_cloudrun.ps1 -ProjectId TU_PROYECTO -SupabaseUrl https://xxxx.supabase.co -SupabaseAnonKey eyJ...
```

Opcionales: `-Region us-central1`, `-AuthRequired` (obliga a iniciar sesión) y
`-GroqModel qwen/qwen3.8-27b`.

El script:

1. Habilita Cloud Run, Cloud Build, Artifact Registry y Secret Manager.
2. Crea el repositorio de imágenes `compratech` si no existe.
3. Le da permiso a Cloud Run para leer el secreto `groq-api-key`.
4. Construye las dos imágenes con `deploy/cloudbuild.yaml`.
5. Despliega `compratech-api` con la clave como secreto y `compratech-web` con la URL del API.
6. Configura `CORS_ORIGINS` del API con la URL de la interfaz.
7. Muestra las URLs públicas.

`--allow-unauthenticated` hace públicas las dos URLs, que es lo que pide la entrega. El API usa
`--max-instances 1` porque la memoria corta del agente vive en RAM. El historial de usuarios con
sesión sí se recupera de Supabase.

### Servidor MCP (cuando B lo tenga listo)

Agregar a `deploy/cloudbuild.yaml` un paso que construya `mcp_server/` y, en el script, un
`gcloud run deploy compratech-mcp`. Después, pasar su URL al API con
`--update-env-vars MCP_SERVER_URL=https://compratech-mcp-xxxx.run.app/mcp`. Si el MCP no debe ser
público, despliégalo sin `--allow-unauthenticated` y da permiso de invocación a la cuenta de
servicio del API.

## Variables de entorno

| Variable | Servicio | Secreto | Descripción |
|---|---|---|---|
| `GROQ_API_KEY` | api | **Sí** (Secret Manager) | Clave del LLM |
| `AGENT_PROVIDER` | api | No | `groq` o `mock` |
| `GROQ_MODEL`, `GROQ_MAX_OUTPUT_TOKENS` | api | No | Modelo y límite de salida |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | api, web | No (la anon key es pública; RLS protege los datos) | Auth e historial |
| `AUTH_REQUIRED` | api, web | No | `true` obliga a iniciar sesión |
| `CORS_ORIGINS` | api | No | URL de la interfaz |
| `API_BASE_URL` | web | No | URL pública del API |
| `MCP_SERVER_URL` | api | No | URL del servidor MCP (Personas A/B) |
| `ELEVENLABS_API_KEY` | api | **Sí** (Secret Manager) | Voz de ElevenLabs; vacía = voz del navegador |
| `ELEVENLABS_VOICE_ID`, `ELEVENLABS_MODEL`, `TTS_MAX_CHARS` | api | No | Voz (`OTSj1sNdhDt4uHjiInem`), modelo y límite de caracteres |
| `TTS_ENABLED` | web | No | `true` si el API tiene la clave de ElevenLabs |
| `PLANIFICADOR` | api, web | No | `bfs` o `dfs` |
