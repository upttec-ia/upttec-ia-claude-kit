#!/usr/bin/env python3
"""Delegación local de código en worktrees. Python 3.9+, solo stdlib."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import uuid

BASE = Path(os.environ.get('DELEGAR_HOME', '~/.local/share/upttec-ia')).expanduser().resolve() / 'delegar'
CONFIG = Path(os.environ.get('DELEGAR_CONFIG', '~/.config/upttec-ia/motores.json')).expanduser()
PREDETERMINADO = {'codex': ['codex', 'exec', '--full-auto', '{prompt}'],
                  'gemini': ['gemini', '-p', '{prompt}', '--yolo'],
                  'default': 'codex', 'respaldo': 'gemini', 'timeout': 1800}


def ejecutar(args, cwd, timeout=None, shell=False):
    """Captura la salida y termina también los procesos hijos al vencer el plazo."""
    try:
        with subprocess.Popen(args, cwd=str(cwd), shell=shell, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors='replace',
                              start_new_session=True) as proceso:
            try:
                salida, _ = proceso.communicate(timeout=timeout)
                return proceso.returncode, salida
            except subprocess.TimeoutExpired:
                os.killpg(proceso.pid, signal.SIGKILL)
                salida, _ = proceso.communicate()
                return 124, salida + '\nTiempo de espera agotado.\n'
    except OSError as error:
        return 127, str(error)


def git(repo, *args):
    codigo, salida = ejecutar(['git', *args], repo)
    if codigo:
        raise RuntimeError(salida.strip())
    return salida.strip()


def guardar(datos):
    carpeta = BASE / 'tareas'
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / (datos['id'] + '.json')
    temporal = destino.with_suffix('.tmp')
    temporal.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    temporal.replace(destino)


def cargar(identificador):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', identificador):
        raise ValueError('Identificador inválido.')
    return json.loads((BASE / 'tareas' / (identificador + '.json')).read_text(encoding='utf-8'))


def tarea(args):
    config = dict(PREDETERMINADO)
    if CONFIG.exists():
        config.update(json.loads(CONFIG.read_text(encoding='utf-8')))
    motor = args.motor or config['default']
    respaldo = config.get('respaldo')
    for nombre in (motor, respaldo):
        if nombre is None:
            continue
        comando = config.get(nombre)
        if not isinstance(comando, list) or not comando or not all(isinstance(x, str) for x in comando):
            raise ValueError('Configura el motor como lista de argumentos: ' + str(nombre))
    repo = Path(git(Path(args.repo).expanduser(), 'rev-parse', '--show-toplevel'))
    base = git(repo, 'rev-parse', 'HEAD')
    identificador = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f') + '-' + uuid.uuid4().hex[:6]
    rama = 'delegar/' + identificador
    wt = BASE / 'wt' / identificador
    wt.parent.mkdir(parents=True, exist_ok=True)
    datos = dict(id=identificador, repo=str(repo), rama=rama, base=base,
                 worktree=str(wt), motor=motor, estado='fallo', test=None,
                 intentos=[], log='')
    git(repo, 'worktree', 'add', '-b', rama, str(wt), base)
    guardar(datos)
    try:
        for nombre in [motor] + ([respaldo] if respaldo else []):
            comando = [parte.replace('{prompt}', args.instruccion) for parte in config[nombre]]
            plazo = float(config.get('timeouts', {}).get(nombre, config.get('timeout', 1800)))
            codigo, salida = ejecutar(comando, wt, timeout=plazo)
            datos['intentos'].append(dict(motor=nombre, codigo=codigo))
            datos['log'] += '\n=== Motor: ' + nombre + ' ===\n' + salida
            datos['motor_final'] = nombre
            if codigo == 0:
                break
        fallo = codigo != 0
        if args.test:
            # --test es una orden de shell explícitamente proporcionada por ti.
            retorno, salida = ejecutar(args.test, wt, timeout=float(config.get('timeout', 1800)), shell=True)
            datos['test'] = dict(comando=args.test, codigo=retorno, salida=salida)
            datos['log'] += '\n=== Pruebas ===\n' + salida
            fallo = fallo or retorno != 0
        git(wt, 'add', '--all')
        cambios = bool(git(wt, 'diff', '--cached', '--name-only'))
        if cambios:
            git(wt, '-c', 'user.name=UPTTEC IA', '-c', 'user.email=UPTTEC-IA',
                'commit', '-m', 'Tarea delegada ' + identificador)
        cambios = git(wt, 'rev-parse', 'HEAD') != base
        datos['estado'] = 'fallo' if fallo else ('listo' if cambios else 'sin_cambios')
    except Exception as error:
        datos['log'] += '\nError: ' + str(error)
        datos['estado'] = 'fallo'
    guardar(datos)
    print(identificador + ' ' + datos['estado'])
    return 1 if datos['estado'] == 'fallo' else 0


def ver(datos):
    print(json.dumps(datos, indent=2, ensure_ascii=False))
    print(git(datos['repo'], 'diff', datos['base'] + '...' + datos['rama']))


def cerrar(datos, fusionar):
    if datos['estado'] in ('mergeada', 'descartada'):
        raise ValueError('La tarea ya está cerrada.')
    repo = datos['repo']
    wt = Path(datos['worktree'])
    if fusionar and not datos.get('merge_realizado'):
        if datos['estado'] != 'listo':
            raise ValueError('Solo puedes fusionar una tarea lista; revisa el estado y el log.')
        if git(repo, 'status', '--porcelain', '--untracked-files=all'):
            raise ValueError('El repositorio tiene cambios sin commit.')
        if git(repo, 'symbolic-ref', '--quiet', '--short', 'HEAD') == datos['rama']:
            raise ValueError('Selecciona una rama de destino distinta de la tarea.')
        if wt.exists() and git(wt, 'status', '--porcelain', '--untracked-files=all'):
            raise ValueError('El worktree tiene cambios sin commit; revísalos antes de fusionar.')
        git(repo, 'merge', '--no-ff', datos['rama'], '-m', 'Integrar tarea ' + datos['id'])
        datos['merge_realizado'] = True
        guardar(datos)
    if wt.exists():
        git(repo, 'worktree', 'remove', '--force', str(wt))
    git(repo, 'branch', '-D', datos['rama'])
    datos['estado'] = 'mergeada' if datos.get('merge_realizado') else 'descartada'
    guardar(datos)
    print(datos['id'] + ' ' + datos['estado'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='accion', required=True)
    nuevo = subs.add_parser('tarea', help='Delega en un worktree aislado')
    nuevo.add_argument('repo')
    nuevo.add_argument('instruccion')
    nuevo.add_argument('--motor')
    nuevo.add_argument('--test', help='Orden ejecutada por el shell; usa solo órdenes de confianza')
    for nombre in ('ver', 'merge', 'descartar'):
        subs.add_parser(nombre).add_argument('id')
    subs.add_parser('lista')
    args = parser.parse_args()
    try:
        if args.accion == 'tarea':
            return tarea(args)
        if args.accion == 'lista':
            for archivo in sorted((BASE / 'tareas').glob('*.json')):
                datos = json.loads(archivo.read_text(encoding='utf-8'))
                if datos['estado'] not in ('mergeada', 'descartada'):
                    print(datos['id'], datos['estado'], datos['motor'])
        else:
            datos = cargar(args.id)
            if args.accion == 'ver':
                ver(datos)
            else:
                cerrar(datos, args.accion == 'merge')
        return 0
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        print('Error: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
