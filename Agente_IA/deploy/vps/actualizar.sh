#!/bin/sh
# Actualiza CompraTech en el VPS con lo ultimo de main y reinicia los contenedores.
# Uso (dentro del VPS):  sh deploy/vps/actualizar.sh
set -eu

cd "$(dirname "$0")/../.."

if [ ! -f .env ]; then
  echo "Falta .env. Copia .env.example a .env y llena las claves." >&2
  exit 1
fi
if ! grep -q '^DOMINIO=.\+' .env; then
  echo "Falta DOMINIO en .env (ejemplo: DOMINIO=compratech.tudominio.com)." >&2
  exit 1
fi

git pull --ff-only
docker compose -f docker-compose.vps.yml up -d --build
docker image prune -f >/dev/null
docker compose -f docker-compose.vps.yml ps
echo "Listo. Revisa: https://$(grep '^DOMINIO=' .env | cut -d= -f2)/health"
