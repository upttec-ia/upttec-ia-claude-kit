#!/usr/bin/env bash
set -euo pipefail
sin_hook=0
case "${1:-}" in
  --sin-hook) sin_hook=1 ;;
  '') ;;
  *) echo 'Uso: ./install.sh [--sin-hook]' >&2; exit 1 ;;
esac
if [ "$#" -gt 1 ]; then echo 'Demasiados argumentos.' >&2; exit 1; fi
origen="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
destino="$HOME/.local/share/upttec-ia/kit"
enlace="$HOME/.local/bin/delegar"
command -v python3 >/dev/null
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else "Necesitas Python 3.9+.")'
if [ -e "$enlace" ] || [ -L "$enlace" ]; then
  if [ ! -L "$enlace" ] || [ "$(readlink "$enlace")" != "$destino/bin/delegar.py" ]; then
    echo 'Ya existe ~/.local/bin/delegar y no pertenece al kit.' >&2
    exit 1
  fi
fi
mkdir -p "$destino/hooks" "$destino/bin" "$HOME/.local/bin"
cp "$origen"/hooks/*.py "$destino/hooks/"
cp "$origen"/bin/*.py "$destino/bin/"
chmod +x "$destino/bin/delegar.py"
ln -sfn "$destino/bin/delegar.py" "$enlace"
if [ "$sin_hook" -eq 0 ]; then python3 "$destino/bin/configurar_hook.py" instalar; fi
echo 'Kit instalado. Incluye ~/.local/bin en PATH y reinicia Claude Code.'
