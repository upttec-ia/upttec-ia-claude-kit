#!/usr/bin/env bash
set -euo pipefail
origen="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
destino="$HOME/.local/share/upttec-ia/kit"
enlace="$HOME/.local/bin/delegar"
python3 "$origen/bin/configurar_hook.py" desinstalar
if [ -L "$enlace" ] && [ "$(readlink "$enlace")" = "$destino/bin/delegar.py" ]; then
  rm "$enlace"
fi
rm -rf -- "$destino"
echo 'Kit desinstalado. Se conservan tus tareas, configuración, caché y respaldo.'
