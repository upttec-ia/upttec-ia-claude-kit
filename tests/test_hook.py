import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).resolve().parents[1] / 'hooks' / 'protocolo_pm.py'


class HookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.env = dict(os.environ, HOME=str(self.home), PM_HOOK_CADA='20')

    def ejecutar(self, datos, **env):
        resultado = subprocess.run([sys.executable, str(HOOK)], input=datos, text=True,
                                   capture_output=True, cwd=self.home, env=dict(self.env, **env))
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        return resultado.stdout

    def mensaje(self, **env):
        salida = self.ejecutar(json.dumps({'prompt': 'Mejora mi-app', 'session_id': 'una/sesion'}), **env)
        return json.loads(salida)['hookSpecificOutput']['additionalContext']

    def test_omite_comando_y_vacio(self):
        for prompt in ('/ayuda', '  /ayuda', '', '   '):
            self.assertEqual(self.ejecutar(json.dumps({'prompt': prompt})), '')
        self.assertFalse((self.home / '.cache').exists())

    def test_completo_y_corto(self):
        self.assertIn('Entendí:', self.mensaje())
        self.assertNotIn('\n', self.mensaje())
        self.assertTrue((self.home / '.cache/upttec-ia/pm_hook/unasesion').is_file())

    def test_periodicidad(self):
        for n in range(1, 5):
            texto = self.mensaje(PM_HOOK_CADA='3')
            self.assertEqual('Entendí:' in texto, n in (1, 3))

    def test_override_y_prioridad(self):
        config = self.home / '.config/upttec-ia'
        config.mkdir(parents=True)
        (config / 'protocolo_pm.md').write_text('Personalizado global', encoding='utf-8')
        self.assertEqual(self.mensaje(), 'Personalizado global')
        proyecto = self.home / '.claude'
        proyecto.mkdir()
        (proyecto / 'protocolo_pm.md').write_text('Personalizado local', encoding='utf-8')
        (proyecto / 'protocolo_pm_corto.md').write_text('Corto local', encoding='utf-8')
        self.assertEqual(self.mensaje(), 'Corto local')
        self.assertEqual(self.mensaje(PM_HOOK_CADA='1'), 'Personalizado local')

    def test_stdin_roto_no_falla(self):
        for entrada in ('{', '', 'null', '[]'):
            self.assertEqual(self.ejecutar(entrada), '')


if __name__ == '__main__':
    unittest.main()
