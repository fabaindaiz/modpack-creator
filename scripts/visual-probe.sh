#!/bin/bash
# La sonda visual: UNA página en UN contexto del barrido, con sus medidas. Corre fuera del sandbox, como
# visual-sweep.sh, así que sus argumentos NO son de confianza: se validan en Python contra las listas fijas
# del barrido (visual_sweep.py, `probe_args`) antes de arrancar nada, y nunca se interpolan en un comando
# ni en una ruta.
# Uso: ./scripts/visual-probe.sh <página> [<contexto>]   (contexto por defecto: light-desktop-1280)
# Escribe `redesign-<contexto>-<página>.png`, `probe.json` (las medidas, con details.layout_shift) y app.log en un
# directorio nuevo de `mktemp -d` bajo $TMPDIR; su ruta es la ÚLTIMA línea impresa. Nunca lee `.env.yaml` ni
# escribe dentro del repositorio; apaga MongoDB y la app al salir, también si falla.
# Primera vez: `hatch run visual:playwright install chromium` (o PLAYWRIGHT_CHROMIUM=<ruta>).
set -euo pipefail
cd "$(dirname "$0")/.."
repo="$PWD"
command -v hatch >/dev/null || { echo "visual-probe.sh: falta hatch (https://hatch.pypa.io)" >&2; exit 1; }
work="$(mktemp -d "${TMPDIR:-/tmp}/visual-probe-work.XXXXXX")"
name="modpack-probe-mongo-$$"
cleanup() {
  docker stop "$name" >/dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

py="$(hatch run visual:python -c 'import sys; print(sys.executable)' | tail -n 1)"
# 1. Los argumentos, antes que nada: sale 2 e imprime los nombres válidos si alguno no es exacto.
cd "$work"
MONGODB_URI="mongodb://127.0.0.1:1" PYTHONPATH="$repo" "$py" "$repo/scripts/visual_sweep.py" --probe-check "$@" || exit $?
cd "$repo"

# 2. La carpeta de salida, nueva, bajo $TMPDIR.
out="$(mktemp -d "${TMPDIR:-/tmp}/visual-probe.XXXXXX")"

npm run build >&2
port="$("$py" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"
docker run -d --rm --name "$name" -p "127.0.0.1:$port:27017" docker.io/library/mongo:8.0 --wiredTigerCacheSizeGB 0.25 >/dev/null
ready=0
for _ in $(seq 1 60); do
  if docker exec "$name" mongosh --quiet --eval 'db.adminCommand("ping")' >/dev/null 2>&1; then ready=1; break; fi
  if [ "$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null || echo false)" != "true" ]; then
    echo "visual-probe.sh: el contenedor de MongoDB terminó antes de responder" >&2; exit 1
  fi
  sleep 1
done
[ "$ready" = 1 ] || { echo "visual-probe.sh: MongoDB no respondió en 60 s" >&2; exit 1; }

cd "$work"
status=0
MONGODB_URI="mongodb://127.0.0.1:$port" PYTHONPATH="$repo" "$py" "$repo/scripts/visual_sweep.py" --probe "mongodb://127.0.0.1:$port" "$out" "$@" >&2 || status=$?
echo "$out"
exit "$status"
