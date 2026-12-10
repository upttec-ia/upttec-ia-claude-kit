#!/usr/bin/env python3
"""Fusiona únicamente el registro de hook propiedad de este kit."""
import json
from pathlib import Path
import shutil
import sys

COMANDO = 'python3 "$HOME/.local/share/upttec-ia/kit/hooks/protocolo_pm.py"'


def configurar(instalar):
    ruta = Path.home() / '.claude' / 'settings.json'
    if not instalar and not ruta.exists():
        return
    datos = json.loads(ruta.read_text(encoding='utf-8')) if ruta.exists() else {}
    if not isinstance(datos, dict):
        raise ValueError('settings.json debe contener un objeto JSON.')
    hooks = datos.get('hooks', {})
    if not isinstance(hooks, dict):
        raise ValueError('hooks debe contener un objeto JSON.')
    grupos = hooks.get('UserPromptSubmit', [])
    if not isinstance(grupos, list):
        raise ValueError('UserPromptSubmit debe ser una lista.')
    existe = any(h.get('command') == COMANDO for grupo in grupos for h in grupo.get('hooks', []))
    if instalar:
        if existe:
            return
        hooks.setdefault('UserPromptSubmit', []).append({'hooks': [{'type': 'command', 'command': COMANDO}]})
        datos['hooks'] = hooks
    else:
        if not existe:
            return
        nuevos = []
        for grupo in grupos:
            restantes = [h for h in grupo.get('hooks', []) if h.get('command') != COMANDO]
            if restantes or not grupo.get('hooks'):
                nuevos.append(dict(grupo, hooks=restantes))
        if nuevos:
            hooks['UserPromptSubmit'] = nuevos
        else:
            hooks.pop('UserPromptSubmit', None)
        if not hooks:
            datos.pop('hooks', None)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    respaldo = ruta.with_name('settings.json.bak')
    if ruta.exists() and not respaldo.exists():
        shutil.copy2(ruta, respaldo)
    temporal = ruta.with_name('settings.json.tmp')
    temporal.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    if ruta.exists():
        shutil.copymode(ruta, temporal)
    temporal.replace(ruta)


if __name__ == '__main__':
    try:
        configurar(sys.argv[1] == 'instalar')
    except (OSError, ValueError, TypeError, AttributeError) as error:
        sys.exit('No se pudo actualizar el hook: ' + str(error))
