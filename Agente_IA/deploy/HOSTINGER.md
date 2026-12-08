# Subir CompraTech a Hostinger

CompraTech tiene dos partes:

| Parte | Qué es | Dónde puede vivir |
|---|---|---|
| Interfaz | `frontend/` (HTML, CSS, JS) | Hostinger compartido (`public_html`) |
| API | FastAPI + agentes + Groq + ElevenLabs | Cloud Run o un **VPS** de Hostinger |

El hosting compartido de Hostinger (planes Premium/Business) **no ejecuta Python de forma
permanente**, así que ahí solo va la interfaz. El API debe estar en otro servidor con HTTPS.

## Opción A: interfaz en Hostinger + API en Cloud Run (recomendada)

1. Despliega el API en Cloud Run (ver `deploy/README.md`) y agrega tu dominio a CORS:

   ```powershell
   .\deploy\desplegar_cloudrun.ps1 -ProjectId mi-proyecto -SupabaseUrl https://xxxx.supabase.co -SupabaseAnonKey eyJ... -ElevenLabsSecret elevenlabs-api-key -CorsOrigins https://tudominio.com
   ```

   Si ya está desplegado, solo actualiza CORS:

   ```powershell
   gcloud run services update compratech-api --region us-central1 --update-env-vars "^|^CORS_ORIGINS=https://compratech-web-xxxx.a.run.app,https://tudominio.com,https://www.tudominio.com"
   ```

2. Genera el paquete de la interfaz con la URL del API:

   ```powershell
   .\deploy\empaquetar_hostinger.ps1 -ApiUrl https://compratech-api-xxxx.a.run.app -SupabaseUrl https://xxxx.supabase.co -SupabaseAnonKey eyJ... -TtsEnabled
   ```

   Usa `-TtsEnabled` solo si el API tiene la clave de ElevenLabs. Resultado: `dist/compratech-hostinger.zip`.

3. En hPanel → **Sitios web → Administrar → Administrador de archivos**:
   - Entra a `public_html` y borra el `default.php` de Hostinger si existe.
   - **Subir** → `compratech-hostinger.zip` → clic derecho → **Extraer** aquí.
   - Debe quedar así:

     ```
     public_html/
       .htaccess
       config.js
       index.html
       static/app.js, styles.css, voice.js, bot-compratech.png, ...
     ```

4. En hPanel → **Seguridad → SSL**, activa el certificado gratuito (la página debe abrir con `https://`).

5. Si usas inicio de sesión: Supabase → **Authentication → URL Configuration** → agrega
   `https://tudominio.com` en *Site URL* y *Redirect URLs*.

6. Abre `https://tudominio.com`, escribe una pregunta y revisa en F12 → Network que `/chat`
   vaya a la URL de Cloud Run y responda 200.

### Actualizar la interfaz después

Cada vez que cambie `frontend/`, sube el `?v=` en `index.html` y `app.js` (por ejemplo `?v=5` → `?v=6`),
vuelve a correr `empaquetar_hostinger.ps1` y reemplaza los archivos en `public_html`.

## Opción B: todo en un VPS de Hostinger

Con un plan **VPS** (KVM) corre todo junto (interfaz + API + HTTPS) y no necesitas este paquete.
Sigue [VPS_HOSTINGER.md](VPS_HOSTINGER.md).

## Problemas comunes

| Síntoma | Causa | Solución |
|---|---|---|
| Página en blanco, error de `type="module"` | Archivos fuera de `static/` | Respeta la estructura del paso 3 |
| `blocked by CORS policy` en la consola | El API no conoce tu dominio | Agrega `https://tudominio.com` a `CORS_ORIGINS` |
| `Mixed Content` | API con `http://` | El API debe usar `https://` |
| Responde pero sin voz de ElevenLabs | Falta la clave o se acabaron los créditos | Revisa `ELEVENLABS_API_KEY` en el API; mientras tanto usa la voz del navegador |
| El login regresa a otra URL | Falta el dominio en Supabase | Paso 5 |

## Seguridad

- `config.js` es público: solo lleva la URL del API y la clave **anon** de Supabase.
- Las claves de Groq, ElevenLabs y la `service_role` de Supabase **nunca** se suben a Hostinger.
