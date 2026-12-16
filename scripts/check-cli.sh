#!/bin/bash
# El gate del CLI (d-7985ee-b2857f): typecheck y tests de clients/modpack, sin MongoDB ni el resto del servidor.
# Un cambio que toca algo fuera de clients/modpack/ y de tests/test_cli_* pasa por ./scripts/check.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v hatch >/dev/null || { echo "check-cli.sh: falta hatch (https://hatch.pypa.io)" >&2; exit 1; }
exec hatch run gate-cli
