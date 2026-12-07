# Plan completo: publicar CompraTech (página + IA) en el VPS de Hostinger

Este documento explica, de principio a fin, cómo dejar CompraTech funcionando en internet con
`https://tu-dominio`, usando el VPS de Hostinger. Síguelo en orden; cada fase termina con una
comprobación para saber que puedes pasar a la siguiente.

---

## 0. Qué se va a montar

```
Usuario (navegador)
      │  https://compratech.tudominio.com
      ▼
┌──────────────────────── VPS de Hostinger (Ubuntu + Docker) ────────────────────────┐
│                                                                                    │
│  Caddy (puertos 80/443)  ── certificado HTTPS automático (Let's Encrypt)            │
│      │                                                                             │
│      ▼                                                                             │
│  Contenedor "api" (FastAPI, puerto interno 8080)                                   │
│    • Sirve la página: index.html, app.js, styles.css, voz, ejemplos                │
│    • /chat  → Coordinador multiagente (Bayes, plan BFS/DFS, buscador, recomendador)│
│    • /tts   → voz de ElevenLabs (opcional)                                         │
│    • /conversations → historial                                                    │
└────────────────────────────────────────────────────────────────────────────────────┘
      │                         │                          │
      ▼                         ▼                          ▼
   Groq (LLM)            Supabase (login e          ElevenLabs (voz,
                          historial de chats)        opcional, de pago)
```

- **La página y la IA viven en el mismo dominio**, así que no hay que configurar CORS ni `API_BASE_URL`.
- **Las claves secretas** (Groq, ElevenLabs) solo existen en el archivo `.env` del VPS. Nunca en GitHub.
- Archivos del repositorio que se usan:

| Archivo | Para qué sirve |
|---|---|
| `docker-compose.vps.yml` | Levanta el contenedor `api` y Caddy |
| `docker/api.Dockerfile` | Construye la imagen de FastAPI + agentes + interfaz |
| `deploy/vps/Caddyfile` | HTTPS y proxy hacia el API |
| `deploy/vps/actualizar.sh` | Actualiza el servidor después de cada `git push` |
| `.env.example` | Plantilla de variables; en el VPS se copia a `.env` |

---

## 1. Lo que necesitas antes de empezar

| Qué | Dónde se consigue | Obligatorio |
|---|---|---|
| VPS de Hostinger con Ubuntu 22.04/24.04 | hPanel → VPS | Sí |
| Un dominio o subdominio | Hostinger u otro registrador | Sí (para HTTPS) |
| Clave de Groq (`GROQ_API_KEY`) | console.groq.com → API Keys | Sí (sin ella responde en modo `mock`) |
| Proyecto de Supabase (URL + clave **anon**) | supabase.com → Project Settings → API | Solo si quieres login e historial |
| Clave de ElevenLabs | elevenlabs.io → Developers → API Keys | Opcional. La voz `OTSj1sNdhDt4uHjiInem` es de la biblioteca y **requiere plan de pago**; sin ella se usa la voz del navegador |
| Acceso a GitHub del repo | `https://github.com/ToVwX/AsistenteCompras` | Sí |

Ten estas claves a mano en un bloc de notas temporal; al terminar, bórralo.

---

## 2. Fase 1 — Dejar el código listo en GitHub (en tu PC)

El VPS descarga el código desde la rama `main`, así que todo lo que quieras publicar debe estar subido.

**Paso 1.1.** Abre PowerShell en la carpeta del proyecto y corre las pruebas:

```powershell
cd C:\Users\edgar\Documents\AgentesIA\Sistema_ayuda_videojuego\Agente_IA
.\.venv\Scripts\python.exe -m pytest -q
```

Deben pasar todas (40 o más).

**Paso 1.2.** Revisa que ninguna clave se vaya a subir:

```powershell
git status
git diff -- .env.example
```

`.env` **no** debe aparecer en la lista, y en `.env.example` todas las claves deben estar vacías
(`GROQ_API_KEY=`, `ELEVENLABS_API_KEY=`).

**Paso 1.3.** Sube los cambios:

```powershell
cd ..
git add .gitignore Agente_IA
git reset -q Agente_IA/.claude   # configuración local de Claude, no se sube
git status                        # revisa la lista antes de confirmar
git commit -m "Despliegue en VPS, voz de ElevenLabs y plan visible"
git pull --rebase
git push origin main
```

✅ **Comprobación:** en GitHub, la rama `main` tiene `Agente_IA/docker-compose.vps.yml` y la carpeta `Agente_IA/deploy/vps/`.

---

## 3. Fase 2 — Apuntar el dominio al VPS (hPanel)

**Paso 2.1.** hPanel → **VPS** → copia la **dirección IP** del servidor (ejemplo `82.25.10.20`).

**Paso 2.2.** hPanel → **Dominios** → tu dominio → **DNS / Nameservers** → **Agregar registro**:

| Tipo | Nombre | Apunta a | TTL |
|---|---|---|---|
| A | `compratech` | IP del VPS | 300 |

Con eso la dirección será `compratech.tudominio.com`. Si quieres usar el dominio principal,
pon `@` como nombre (y otro registro `A` con `www`).

**Paso 2.3.** Espera 5–30 minutos y comprueba desde tu PC:

```powershell
Resolve-DnsName compratech.tudominio.com
```

✅ **Comprobación:** la respuesta muestra la IP del VPS. No sigas a la Fase 5 hasta que esto funcione
(Caddy necesita el DNS para sacar el certificado).

---

## 4. Fase 3 — Preparar el VPS (una sola vez)

**Paso 3.1.** Entra por SSH. La contraseña de `root` está en hPanel → VPS → **Acceso SSH**.

```powershell
ssh root@IP_DEL_VPS
```

**Paso 3.2.** Actualiza el sistema e instala Git y Docker.
(Si al crear el VPS elegiste la plantilla *Ubuntu con Docker*, Docker ya está; igual corre la primera línea.)

```bash
apt update && apt upgrade -y
apt install -y git ca-certificates curl nano ufw
curl -fsSL https://get.docker.com | sh
docker --version
docker compose version
```

**Paso 3.3.** Abre solo los puertos necesarios:

```bash
ufw allow OpenSSH
ufw allow 80
ufw allow 443
ufw --force enable
ufw status
```

En hPanel → VPS → **Firewall**, si hay reglas activas, permite también 22, 80 y 443.

**Paso 3.4.** Si el VPS trae Apache o Nginx instalados, apágalos (ocupan el puerto 80):

```bash
systemctl disable --now apache2 nginx 2>/dev/null || true
```

✅ **Comprobación:** `docker compose version` muestra una versión 2.x.

---

## 5. Fase 4 — Descargar el proyecto y poner las claves

**Paso 4.1.** Clona el repositorio:

```bash
cd /opt
git clone https://github.com/ToVwX/AsistenteCompras.git
cd /opt/AsistenteCompras/Agente_IA
```

(Si el repositorio es privado, GitHub pedirá usuario y un *Personal Access Token* en lugar de contraseña.)

**Paso 4.2.** Crea el `.env` del servidor a partir de la plantilla:

```bash
cp .env.example .env
nano .env
```

**Paso 4.3.** Llena estos valores (los demás se pueden dejar como vienen):

```ini
# IA
AGENT_PROVIDER=groq
GROQ_API_KEY=gsk_tu_clave_de_groq
GROQ_MODEL=qwen/qwen3.8-27b
PLANIFICADOR=bfs

# Dominio para HTTPS (sin https:// y sin / al final)
DOMINIO=compratech.tudominio.com

# Login e historial (opcional). Solo la clave "anon", NUNCA la service_role.
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_ANON_KEY=eyJ...
AUTH_REQUIRED=false

# Voz (opcional, requiere plan de pago para esta voz)
ELEVENLABS_API_KEY=
ELEVENLABS_VOICE_ID=OTSj1sNdhDt4uHjiInem
ELEVENLABS_MODEL=eleven_flash_v2_5

# Mismo dominio: dejar vacíos
CORS_ORIGINS=
API_BASE_URL=
```

Guarda con `Ctrl+O`, `Enter` y sal con `Ctrl+X`.

**Paso 4.4.** Protege el archivo para que solo root lo lea:

```bash
chmod 600 .env
```

✅ **Comprobación:** `grep -c "^DOMINIO=" .env` devuelve `1`.

---

## 6. Fase 5 — Levantar la página y la IA

**Paso 5.1.** Construye y arranca los contenedores (la primera vez tarda 2–5 minutos):

```bash
docker compose -f docker-compose.vps.yml up -d --build
```

**Paso 5.2.** Mira cómo Caddy obtiene el certificado:

```bash
docker compose -f docker-compose.vps.yml logs -f caddy
```

Espera la línea `certificate obtained successfully` y sal con `Ctrl+C`.

**Paso 5.3.** Verifica que ambos contenedores estén `running`:

```bash
docker compose -f docker-compose.vps.yml ps
```

✅ **Comprobación:** `api` y `caddy` aparecen como `running` / `Up`.

---

## 7. Fase 6 — Probar que todo funciona

**Paso 6.1.** Desde el VPS o tu PC:

```bash
curl -s https://compratech.tudominio.com/health
curl -s https://compratech.tudominio.com/config.js
```

| Resultado esperado | Significa |
|---|---|
| `/health` → `"status":"ok","provider":"groq"` | La IA real está activa |
| `/health` → `"provider":"mock"` | Falta o está mal `GROQ_API_KEY` |
| `config.js` → `"ttsEnabled": true` | Hay clave de ElevenLabs |
| `config.js` → `"planner": "bfs"` | Planificador configurado |

**Paso 6.2.** Abre `https://compratech.tudominio.com` en el navegador y prueba:

1. Toca un ejemplo (por ejemplo *Recomendación con productos*): se ve la respuesta con tarjetas.
2. Escribe: `Quiero un control inalámbrico para Xbox de 1500 pesos`.
   - Responde por secciones (Qué buscar, Opciones, Mi recomendación…).
   - Abajo aparecen **Intención**, **Plan BFS** (pasos sin repetirse), agentes y herramientas.
3. Pulsa **Escuchar**: debe leer la respuesta y poder **Pausar / Continuar / Detener**.
4. Si configuraste Supabase: inicia sesión, manda un mensaje y revisa que aparezca en el historial.
5. Prueba desde el celular.

**Paso 6.3.** Si algo falla, revisa los registros del API:

```bash
docker compose -f docker-compose.vps.yml logs --tail 100 api
```

✅ **Comprobación:** las 5 pruebas del paso 6.2 funcionan.

---

## 8. Fase 7 — Configurar Supabase (solo si usas login)

**Paso 7.1.** Supabase → **Authentication → URL Configuration**:
- *Site URL*: `https://compratech.tudominio.com`
- *Redirect URLs*: agrega `https://compratech.tudominio.com/**`

**Paso 7.2.** Comprueba que la migración del historial ya está aplicada
(`supabase/migrations/20261207000000_historial_conversaciones.sql`). Si no, ábrela y córrela en
Supabase → **SQL Editor**.

**Paso 7.3.** Si quieres obligar a iniciar sesión, cambia en el `.env` del VPS `AUTH_REQUIRED=true` y recrea:

```bash
docker compose -f docker-compose.vps.yml up -d --force-recreate api
```

---

## 9. Cómo actualizar después (cada vez que el equipo suba cambios)

1. En tu PC: pruebas pasan → `git push origin main`.
2. En el VPS:

   ```bash
   ssh root@IP_DEL_VPS
   cd /opt/AsistenteCompras/Agente_IA
   sh deploy/vps/actualizar.sh
   ```

   El script hace `git pull`, reconstruye, reinicia y limpia imágenes viejas.
3. Si cambiaste archivos de `frontend/`, sube el número `?v=` en `index.html` y `app.js`
   (por ejemplo `?v=5` → `?v=6`) para que los navegadores no usen la versión vieja.

**Si cambias una clave en `.env`:**

```bash
docker compose -f docker-compose.vps.yml up -d --force-recreate api
```

**Si una actualización sale mal (volver a la versión anterior):**

```bash
cd /opt/AsistenteCompras/Agente_IA
git log --oneline -5              # elige el commit bueno
git checkout <commit_bueno>
docker compose -f docker-compose.vps.yml up -d --build
# cuando se arregle main:  git checkout main && sh deploy/vps/actualizar.sh
```

---

## 10. Comandos útiles

| Para | Comando |
|---|---|
| Estado | `docker compose -f docker-compose.vps.yml ps` |
| Registros del API | `docker compose -f docker-compose.vps.yml logs --tail 100 api` |
| Registros de Caddy | `docker compose -f docker-compose.vps.yml logs --tail 100 caddy` |
| Reiniciar todo | `docker compose -f docker-compose.vps.yml restart` |
| Apagar | `docker compose -f docker-compose.vps.yml down` |
| Espacio en disco | `df -h` y `docker system df` |

Los contenedores tienen `restart: unless-stopped`: si el VPS se reinicia, vuelven a arrancar solos.

---

## 11. Problemas comunes

| Síntoma | Causa | Solución |
|---|---|---|
| Caddy no obtiene el certificado | El DNS aún no apunta al VPS o 80/443 cerrados | Fase 2 y Paso 3.3 |
| Error `Define DOMINIO en .env` | Falta `DOMINIO` | Agrégalo al `.env` (Paso 4.3) |
| `/health` dice `mock` | Falta `GROQ_API_KEY` | Corrige `.env` y recrea `api` |
| “El agente no pudo procesar la solicitud” | Groq sin créditos, clave inválida o modelo inexistente | `logs api`; revisa `GROQ_MODEL` |
| La voz es la del navegador | Sin clave de ElevenLabs, sin créditos o cuenta gratis con voz de biblioteca | `logs api`; la página funciona igual |
| `address already in use` en el puerto 80 | Apache/Nginx del VPS | Paso 3.4 |
| El login regresa a otra página | Falta el dominio en Supabase | Fase 7 |
| Se ve el diseño viejo | Caché del navegador | Sube el `?v=` y recarga con `Ctrl+F5` |

---

## 12. Seguridad (revisar antes de entregar)

- [ ] `.env` existe solo en el VPS (`chmod 600`) y **no** está en GitHub.
- [ ] `.env.example` tiene todas las claves vacías.
- [ ] En el `.env` solo está la clave **anon** de Supabase, nunca la `service_role`.
- [ ] Las claves que se hayan mostrado en chats o capturas se regeneraron.
- [ ] El firewall solo deja pasar 22, 80 y 443; el API (8080) no está expuesto directamente.
- [ ] La página abre con `https://` y el candado aparece.
- [ ] `/tts` tiene límite de caracteres y de uso por usuario para no gastar créditos de ElevenLabs.

---

## 13. Lista final de verificación

| # | Paso | Hecho |
|---|---|---|
| 1 | Pruebas pasan y cambios subidos a `main` | ☐ |
| 2 | Registro `A` del dominio apunta a la IP del VPS | ☐ |
| 3 | Docker instalado y firewall con 22/80/443 | ☐ |
| 4 | Repo clonado en `/opt/AsistenteCompras` | ☐ |
| 5 | `.env` del VPS con `GROQ_API_KEY` y `DOMINIO` | ☐ |
| 6 | `docker compose -f docker-compose.vps.yml up -d --build` sin errores | ☐ |
| 7 | Certificado HTTPS obtenido | ☐ |
| 8 | `/health` responde `provider: groq` | ☐ |
| 9 | Chat responde con secciones, tarjetas, intención y plan | ☐ |
| 10 | Voz: Escuchar / Pausar / Continuar funcionan | ☐ |
| 11 | (Opcional) Login e historial con Supabase | ☐ |
| 12 | Probado desde el celular | ☐ |
