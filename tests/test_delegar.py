import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / 'bin/delegar.py'


class DelegarTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = self.base / 'mi-app'
        self.repo.mkdir()
        self.env = dict(os.environ, HOME=str(self.base), DELEGAR_HOME=str(self.base / 'datos'),
                        DELEGAR_CONFIG=str(self.base / 'motores.json'), GIT_CONFIG_NOSYSTEM='1')
        for nombre in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_CONFIG_GLOBAL'):
            self.env.pop(nombre, None)
        self.git('init')
        self.git('config', 'user.name', 'UPTTEC IA')
        self.git('config', 'user.email', 'UPTTEC-IA')
        (self.repo / 'README.md').write_text('mi-app\n', encoding='utf-8')
        self.git('add', '.')
        self.git('commit', '-m', 'Inicio')
        self.motor = self.base / 'motor.py'
        self.motor.write_text("from pathlib import Path\nPath('nuevo.txt').write_text('cambio\\n')\n", encoding='utf-8')
        self.config = {'falso': [sys.executable, str(self.motor), '{prompt}'],
                       'roto': [sys.executable, '-c', 'raise SystemExit(7)'],
                       'default': 'falso', 'respaldo': None, 'timeout': 10}
        self.configurar()

    def configurar(self):
        Path(self.env['DELEGAR_CONFIG']).write_text(json.dumps(self.config), encoding='utf-8')

    def git(self, *args):
        resultado = subprocess.run(['git', *args], cwd=self.repo, env=self.env, text=True, capture_output=True)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        return resultado.stdout.strip()

    def cli(self, *args, codigo=0):
        resultado = subprocess.run([sys.executable, str(CLI), *map(str, args)], env=self.env,
                                   text=True, capture_output=True)
        self.assertEqual(resultado.returncode, codigo, resultado.stdout + resultado.stderr)
        return resultado.stdout + resultado.stderr

    def crear(self, *args, codigo=0):
        salida = self.cli('tarea', self.repo, 'Crea un archivo para tu proyecto', *args, codigo=codigo)
        identificador = salida.split()[0]
        return identificador, self.estado(identificador)

    def estado(self, identificador):
        return json.loads((Path(self.env['DELEGAR_HOME']) / 'delegar/tareas' / (identificador + '.json')).read_text())

    def test_tarea_ver_merge(self):
        identificador, estado = self.crear('--test', 'python3 -c "from pathlib import Path; assert Path(\'nuevo.txt\').read_text() == \'cambio\\n\'"')
        self.assertEqual(estado['estado'], 'listo')
        self.assertEqual(estado['test']['codigo'], 0)
        self.assertFalse((self.repo / 'nuevo.txt').exists())
        self.assertIn('+cambio', self.cli('ver', identificador))
        self.assertIn(identificador, self.cli('lista'))
        self.cli('merge', identificador)
        self.assertTrue((self.repo / 'nuevo.txt').exists())
        self.assertEqual(len(self.git('rev-list', '--parents', '-n', '1', 'HEAD').split()), 3)
        self.assertEqual(self.estado(identificador)['estado'], 'mergeada')
        self.assertFalse(Path(estado['worktree']).exists())
        self.assertNotIn(estado['rama'], self.git('branch', '--list'))
        self.assertNotIn(identificador, self.cli('lista'))

    def test_motor_crea_sus_commits(self):
        self.motor.write_text(
            "from pathlib import Path\nimport subprocess\n"
            "Path('nuevo.txt').write_text('cambio\\n')\n"
            "subprocess.run(['git', 'add', '.'], check=True)\n"
            "subprocess.run(['git', 'commit', '-m', 'Cambio del motor'], check=True)\n",
            encoding='utf-8')
        identificador, estado = self.crear()
        self.assertEqual(estado['estado'], 'listo')
        self.assertIn('+cambio', self.cli('ver', identificador))
        self.cli('merge', identificador)
        self.assertTrue((self.repo / 'nuevo.txt').exists())

    def test_descartar(self):
        identificador, estado = self.crear()
        self.cli('descartar', identificador)
        self.assertEqual(self.estado(identificador)['estado'], 'descartada')
        self.assertFalse(Path(estado['worktree']).exists())
        self.assertNotIn(estado['rama'], self.git('branch', '--list'))
        self.assertFalse((self.repo / 'nuevo.txt').exists())

    def test_respaldo(self):
        self.config.update(default='roto', respaldo='falso')
        self.configurar()
        identificador, estado = self.crear()
        self.assertEqual(estado['estado'], 'listo')
        self.assertEqual([x['codigo'] for x in estado['intentos']], [7, 0])
        self.assertIn('Motor: roto', estado['log'])
        self.cli('descartar', identificador)

    def test_merge_rechaza_cambios(self):
        identificador, _ = self.crear()
        (self.repo / 'sin_commit').write_text('pendiente')
        self.assertIn('cambios sin commit', self.cli('merge', identificador, codigo=1))
        self.assertEqual(self.estado(identificador)['estado'], 'listo')
        self.cli('descartar', identificador)

    def test_fallo_test_impide_merge(self):
        identificador, estado = self.crear('--test', 'exit 3', codigo=1)
        self.assertEqual(estado['estado'], 'fallo')
        self.assertEqual(estado['test']['codigo'], 3)
        self.assertIn('+cambio', self.cli('ver', identificador))
        self.cli('merge', identificador, codigo=1)
        self.cli('descartar', identificador)

    def test_sin_cambios(self):
        self.motor.write_text('pass\n')
        identificador, estado = self.crear()
        self.assertEqual(estado['estado'], 'sin_cambios')
        self.cli('descartar', identificador)

    def test_timeout_y_respaldo_unico(self):
        self.config.update(default='lento', respaldo='roto', timeout=0.1)
        self.config['lento'] = [sys.executable, '-c', 'import time; time.sleep(30)']
        self.configurar()
        identificador, estado = self.crear(codigo=1)
        self.assertEqual([x['codigo'] for x in estado['intentos']], [124, 7])
        self.cli('descartar', identificador)


if __name__ == '__main__':
    unittest.main()
