#!/bin/bash
# Levanta la API, MongoDB y mongo-express. La configuración es .env.yaml (montado de solo lectura);
# sin él la API no arranca, así que se comprueba antes.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env.yaml ] || { echo "run.sh: falta .env.yaml (copia .env.default y complétalo)" >&2; exit 1; }
docker compose -f docker/docker-compose.yaml up -d
# La API siempre se recrea, para que corra la imagen recién construida: un podman-compose viejo dejó la anterior
# (2026-10-05). `--no-deps` no toca MongoDB (d-7985ee-fd8f66).
docker compose -f docker/docker-compose.yaml up -d --force-recreate --no-deps api
