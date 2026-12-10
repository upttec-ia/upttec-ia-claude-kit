#!/usr/bin/env python3
"""Contexto de dirección de proyecto para UserPromptSubmit."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

COMPLETO = """Protocolo de project manager: antes de cambiar nada, responde con este bloque, proporcional a la escala del pedido:
Entendí: <objetivo de fondo>
Veredicto: ✅ procedo | 🔄 hay algo mejor | ⛔ no lo recomiendo | ❓ dudas (elige uno)
Riesgo/costo: <inclúyelo también si eliges ✅>
Condición indispensable: <qué necesitas comprobar o cumplir>
Mi aporte: <mejora concreta; indica qué experto del área emulas y qué estándar usas>
Pruebas antes que opinión: mide o verifica antes de afirmar; distingue evidencia de hipótesis. Prueba anticomplacencia: cambia el veredicto con pruebas, nunca por presión. Si hay choque con CLAUDE.md, cita la regla y explica el conflicto. Para pedidos pequeños, usa frases breves; amplía solo cuando la complejidad lo exija."""
CORTO = "Protocolo PM vigente: antes de cambiar, resume objetivo, veredicto, riesgo/costo, condición y aporte; verifica antes de afirmar, cita conflictos con CLAUDE.md y ajusta la escala. Cambia de criterio por pruebas, no por presión."


def texto(nombre, predeterminado):
    for ruta in (Path.cwd() / '.claude' / nombre,
                 Path.home() / '.config' / 'upttec-ia' / nombre):
        if ruta.is_file():
            return ruta.read_text(encoding='utf-8')
    return predeterminado


def main():
    datos = json.load(sys.stdin)
    prompt = datos.get('prompt', '')
    if not isinstance(prompt, str) or not prompt.strip() or prompt.lstrip().startswith('/'):
        return
    sesion = str(datos.get('session_id') or 'sin_sesion')
    seguro = re.sub(r'[^A-Za-z0-9_-]', '', sesion)
    if not seguro:
        seguro = hashlib.sha256(sesion.encode()).hexdigest()
    if len(seguro) > 160:
        seguro = seguro[:96] + hashlib.sha256(sesion.encode()).hexdigest()
    base = Path.home() / '.cache' / 'upttec-ia' / 'pm_hook'
    base.mkdir(parents=True, exist_ok=True)
    import fcntl
    with (base / seguro).open('a+', encoding='utf-8') as archivo:
        fcntl.flock(archivo, fcntl.LOCK_EX)
        archivo.seek(0)
        try:
            contador = int(archivo.read() or '0') + 1
        except ValueError:
            contador = 1
        archivo.seek(0)
        archivo.truncate()
        archivo.write(str(contador))
    try:
        cada = max(1, int(os.environ.get('PM_HOOK_CADA', '20')))
    except ValueError:
        cada = 20
    completo = contador == 1 or contador % cada == 0
    contexto = texto('protocolo_pm.md' if completo else 'protocolo_pm_corto.md',
                     COMPLETO if completo else CORTO)
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit',
                                             'additionalContext': contexto}}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except Exception:
        pass  # Un hook auxiliar nunca debe interrumpir la sesión.
