#!/bin/sh
# Genera config.js con la configuracion publica de la interfaz.
# Solo debe recibir la clave anon de Supabase, nunca la service_role ni la del LLM.
set -eu

escape() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'; }

case "$(printf '%s' "${AUTH_REQUIRED:-false}" | tr 'A-Z' 'a-z')" in
  true|1|si|yes) auth_required=true ;;
  *) auth_required=false ;;
esac

# true = el API tiene clave de ElevenLabs y la interfaz pide el audio a /tts.
case "$(printf '%s' "${TTS_ENABLED:-false}" | tr 'A-Z' 'a-z')" in
  true|1|si|yes) tts_enabled=true ;;
  *) tts_enabled=false ;;
esac

cat > /usr/share/nginx/html/config.js <<CONFIG
window.COMPRATECH_CONFIG = {"apiBaseUrl": "$(escape "${API_BASE_URL:-}")", "supabaseUrl": "$(escape "${SUPABASE_URL:-}")", "supabaseAnonKey": "$(escape "${SUPABASE_ANON_KEY:-}")", "authRequired": ${auth_required}, "planner": "$(escape "${PLANIFICADOR:-bfs}")", "ttsEnabled": ${tts_enabled}};
CONFIG
