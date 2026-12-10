#!/usr/bin/env bash
set -euo pipefail
raiz="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
temporal="$(mktemp -d)"
trap 'rm -rf -- "$temporal"' EXIT
export HOME="$temporal/hogar con espacios"
mkdir -p "$HOME/.claude"
cat > "$HOME/.claude/settings.json" <<'JSON'
{"idioma":"es","hooks":{"UserPromptSubmit":[{"matcher":"","hooks":[{"type":"command","command":"echo existente"}]}],"Stop":[{"hooks":[{"type":"command","command":"echo fin"}]}]}}
JSON
cp "$HOME/.claude/settings.json" "$temporal/original.json"
bash "$raiz/install.sh"
bash "$raiz/install.sh"
test -L "$HOME/.local/bin/delegar"
"$HOME/.local/bin/delegar" --help >/dev/null
python3 - <<'PY'
import json
from pathlib import Path
p = Path.home() / '.claude/settings.json'
d = json.loads(p.read_text())
assert d['idioma'] == 'es'
comandos = [h['command'] for g in d['hooks']['UserPromptSubmit'] for h in g['hooks']]
assert len(comandos) == 2
assert comandos.count('echo existente') == 1
assert len(d['hooks']['Stop']) == 1
p.with_name('instalado.json').write_text(json.dumps(d))
# Verifica que el comando registrado funciona incluso con espacios en HOME.
import os
import subprocess
comando = next(c for c in comandos if 'protocolo_pm.py' in c)
r = subprocess.run(['sh', '-c', comando], input='{"prompt":"Mejora mi-app","session_id":"demo"}',
                   text=True, capture_output=True)
assert r.returncode == 0, r.stderr
assert json.loads(r.stdout)['hookSpecificOutput']['hookEventName'] == 'UserPromptSubmit'
PY
cmp "$temporal/original.json" "$HOME/.claude/settings.json.bak"
bash "$raiz/uninstall.sh"
test ! -e "$HOME/.local/bin/delegar"
test ! -L "$HOME/.local/bin/delegar"
test ! -d "$HOME/.local/share/upttec-ia/kit"
python3 - <<'PY'
import json
from pathlib import Path
p = Path.home() / '.claude/settings.json'
d = json.loads(p.read_text())
assert d['idioma'] == 'es'
assert d['hooks']['UserPromptSubmit'][0]['hooks'][0]['command'] == 'echo existente'
assert len(d['hooks']['UserPromptSubmit']) == 1
assert 'Stop' in d['hooks']
PY
bash "$raiz/uninstall.sh"
bash "$raiz/install.sh" --sin-hook
python3 - <<'PY'
import json
from pathlib import Path
p = Path.home() / '.claude/settings.json'
assert 'protocolo_pm.py' not in p.read_text()
PY
bash "$raiz/uninstall.sh"
# Un JSON roto se conserva: el instalador falla sin sobrescribirlo.
printf '{roto' > "$HOME/.claude/settings.json"
if bash "$raiz/install.sh"; then
  echo 'El instalador debería rechazar JSON inválido.' >&2
  exit 1
fi
test "$(cat "$HOME/.claude/settings.json")" = '{roto'
# --sin-hook también funciona en un hogar vacío y no crea settings.json.
export HOME="$temporal/hogar limpio"
bash "$raiz/install.sh" --sin-hook
test ! -e "$HOME/.claude/settings.json"
bash "$raiz/uninstall.sh"
echo 'Pruebas de instalación: correctas.'
