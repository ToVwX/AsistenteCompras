# Publicar CompraTech en un VPS de Hostinger

En el VPS corre todo junto: FastAPI sirve la interfaz y el API en el mismo dominio, y Caddy pone
el HTTPS automático. No hace falta Cloud Run ni configurar CORS.

```
Internet ──https──> Caddy (80/443) ──> api (FastAPI + agentes + interfaz)
```

Archivos usados: `docker-compose.vps.yml`, `deploy/vps/Caddyfile`, `deploy/vps/actualizar.sh`.

## 1. Preparar el dominio (hPanel)

1. hPanel → **VPS** → copia la **IP** del servidor.
2. hPanel → **Dominios → DNS** del dominio que vas a usar → agrega un registro:
   - Tipo `A`, nombre `compratech` (o `@` para el dominio principal), apunta a la IP del VPS.
3. Espera unos minutos y comprueba desde tu PC:

   ```powershell
   Resolve-DnsName compratech.tudominio.com
   ```

## 2. Entrar al VPS

Desde PowerShell (la contraseña root está en hPanel → VPS → Acceso SSH):

```powershell
ssh root@IP_DEL_VPS
```

## 3. Instalar Docker (una sola vez)

Si elegiste la plantilla "Ubuntu con Docker" en Hostinger, salta este paso.

```bash
apt update && apt install -y git ca-certificates curl
curl -fsSL https://get.docker.com | sh
docker compose version
```

Abre los puertos web si el firewall está activo:

```bash
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
```

En hPanel → VPS → **Firewall**, revisa también que 80 y 443 estén permitidos.

## 4. Descargar el proyecto y poner las claves

```bash
cd /opt
git clone https://github.com/ToVwX/AsistenteCompras.git
cd AsistenteCompras/Agente_IA
cp .env.example .env
nano .env
```

Llena en `.env` (se queda solo en el VPS, nunca en GitHub):

```
AGENT_PROVIDER=groq
GROQ_API_KEY=tu_clave_de_groq
DOMINIO=compratech.tudominio.com
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_ANON_KEY=eyJ...
ELEVENLABS_API_KEY=tu_clave        # opcional; la voz de biblioteca requiere plan de pago
```

Guarda con `Ctrl+O`, `Enter`, `Ctrl+X`. Protege el archivo:

```bash
chmod 600 .env
```

## 5. Levantar

```bash
docker compose -f docker-compose.vps.yml up -d --build
docker compose -f docker-compose.vps.yml logs -f caddy   # Ctrl+C para salir
```

Cuando Caddy diga `certificate obtained successfully`, abre `https://compratech.tudominio.com`.

Comprobaciones:

```bash
curl -s https://compratech.tudominio.com/health
curl -s https://compratech.tudominio.com/config.js
```

`/health` debe decir `"provider":"groq"`; `config.js` muestra `"ttsEnabled": true` si la clave de
ElevenLabs está puesta.

## 6. Supabase (si usas inicio de sesión)

Supabase → **Authentication → URL Configuration** → agrega `https://compratech.tudominio.com`
en *Site URL* y *Redirect URLs*.

## Actualizar después de un `git push`

```bash
cd /opt/AsistenteCompras/Agente_IA
sh deploy/vps/actualizar.sh
```

Hace `git pull`, reconstruye y reinicia. El historial de usuarios vive en Supabase, así que no se pierde.

## Comandos útiles

| Para | Comando |
|---|---|
| Ver estado | `docker compose -f docker-compose.vps.yml ps` |
| Ver errores del API | `docker compose -f docker-compose.vps.yml logs --tail 100 api` |
| Reiniciar tras cambiar `.env` | `docker compose -f docker-compose.vps.yml up -d --force-recreate api` |
| Apagar | `docker compose -f docker-compose.vps.yml down` |

## Problemas comunes

| Síntoma | Causa | Solución |
|---|---|---|
| Caddy no obtiene el certificado | El DNS aún no apunta a la IP, o 80/443 cerrados | Paso 1 y firewall del paso 3 |
| `Define DOMINIO en .env` | Falta `DOMINIO` | Agrégalo al `.env` |
| `/health` dice `mock` | Falta `GROQ_API_KEY` | Revisa `.env` y recrea `api` |
| La voz es la del navegador | Sin clave de ElevenLabs, sin créditos, o cuenta gratis con voz de biblioteca | Revisa `logs api`; la página sigue funcionando |
| Puerto 80 ocupado | Hay Apache/Nginx instalado en el VPS | `systemctl disable --now apache2 nginx` |
