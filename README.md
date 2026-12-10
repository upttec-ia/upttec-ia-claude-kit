# upttec-ia-claude-kit

[![Licencia MIT](docs/licencia-mit.png)](LICENSE)

Kit open source de **UPTTEC IA** para trabajar con Claude Code en español neutro. Requiere Python 3.9+ (solo biblioteca estándar), Git, Bash y un entorno Unix, como Linux, macOS o WSL. Instala y autentica por separado los agentes CLI que quieras usar.

## Qué hace y por qué

El **protocolo PM** pide que Claude actúe como jefe de proyecto antes que como ejecutor: entiende el objetivo, emite un veredicto con riesgos y aporta criterio con pruebas. Un acuerdo también declara riesgos. El criterio cambia ante evidencia, no ante presión. El hook aporta contexto; la calidad de la respuesta depende de que Claude siga estas instrucciones.

La **delegación** permite ahorrar cuota de Claude al encargar implementación a otros agentes. Cada tarea parte del último commit en un worktree y una rama propios. Después, tú y la sesión de Claude revisan el diff y deciden si integrarlo en la rama actual. El worktree separa archivos de trabajo; el agente mantiene los permisos de tu usuario y puede consumir su propia cuota.

## Instalación en 3 pasos

1. Clona el repositorio:

   ```bash
   git clone https://github.com/upttec-ia/upttec-ia-claude-kit.git
   cd upttec-ia-claude-kit
   ```

2. Ejecuta el instalador:

   ```bash
   ./install.sh
   ```

3. Reinicia Claude Code para cargar el hook.

Si tu terminal todavía no encuentra `delegar`, añade `export PATH="$HOME/.local/bin:$PATH"` a la configuración de tu shell. Para instalar solo la delegación, usa `./install.sh --sin-hook`; esta opción no retira un hook instalado antes.

El instalador respeta `$HOME`, copia `hooks/` y `bin/` a `~/.local/share/upttec-ia/kit`, crea el enlace `~/.local/bin/delegar` y fusiona el registro en `~/.claude/settings.json`. Conserva otros ajustes y hooks. Repetir la instalación no duplica el hook. Guarda el primer respaldo en `settings.json.bak` y no lo sobrescribe. Un JSON inválido se conserva y produce un error; los archivos del kit pueden haberse copiado antes de ese error.

## Demo del protocolo PM

Al pedir «Añade validación a tu proyecto», Claude recibe contexto para responder, antes de modificar archivos, con algo como:

```text
Entendí: evitar entradas inválidas en tu proyecto.
Veredicto: ✅ procedo
Riesgo/costo: algunas entradas antes aceptadas podrían rechazarse.
Condición indispensable: revisar CLAUDE.md y comprobar el comportamiento actual.
Mi aporte: emulo a un especialista en calidad; uso las reglas de validación
acordadas y pruebas de frontera como estándar de aceptación.
```

El hook no escribe esa respuesta por Claude: emite JSON de contexto, por ejemplo:

```json
{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"Protocolo PM vigente: ..."}}
```

Omite mensajes vacíos y comandos que empiezan con `/`. Ante cualquier excepción, termina con código cero para no romper la sesión.

## Demo de delegación

Desde la sesión de Claude puedes solicitar que ejecute estas órdenes y revise el resultado contigo:

```bash
delegar tarea ./mi-app "Añade validación de entradas y sus pruebas" --motor codex --test "python3 -m unittest discover -s tests"
# Ejemplo de salida: 20261210-120000-000001-abc123 listo
delegar ver 20261210-120000-000001-abc123
# Revisa el estado, los intentos, la salida de pruebas y el diff.
delegar merge 20261210-120000-000001-abc123
```

Sustituye el identificador del ejemplo por el que recibas. También puedes ejecutar:

```bash
delegar lista
delegar descartar 20261210-120000-000001-abc123
```

`tarea` toma `HEAD` como base; los cambios locales sin commit no se copian. Invoca el motor dentro del worktree, ejecuta `--test` si lo indicas y crea un commit con los cambios pendientes, incluidos archivos nuevos no ignorados. También reconoce commits creados por el agente. Usa la identidad de marca UPTTEC IA para su commit sin modificar tu configuración de Git.

Si el motor devuelve un código distinto de cero, incluida la falta del ejecutable o un timeout, intenta el respaldo **una sola vez**. El respaldo ve los cambios parciales del primer intento. El registro conserva ambos códigos y sus salidas. Un fallo de las pruebas no dispara otro motor.

Los estados son `listo`, `fallo`, `sin_cambios`, `mergeada` y `descartada`. Los dos últimos son cerrados y no aparecen en `lista`. Un motor o test fallido deja estado `fallo` y código de salida 1, conservando los cambios para revisarlos. `ver` muestra el JSON completo y `git diff base...rama`.

`merge` solo admite tareas `listo`, requiere repositorio y worktree sin cambios pendientes, integra mediante `--no-ff` y elimina worktree y rama. Git utiliza tu identidad configurada para el merge. Si hay conflicto, resuélvelo con Git o usa `git merge --abort` antes de volver a intentarlo. `descartar` elimina la rama y el worktree, **incluidos cambios pendientes dentro de él**; conserva el JSON de la tarea.

## Configuración

### Contexto del hook

El bloque completo aparece en el mensaje 1 y en los múltiplos de 20 (20, 40, etc.). El resto recibe una línea corta. Los comandos omitidos no cuentan. Cambia la frecuencia con `PM_HOOK_CADA`, un entero positivo exportado en el entorno que inicia Claude Code; `1` envía siempre el bloque completo.

El contador de cada sesión se guarda en `~/.cache/upttec-ia/pm_hook/<session_id>`. El identificador se sanea para aceptar solo letras ASCII, números, guion y guion bajo. Para reiniciar los contadores puedes borrar esa carpeta.

Personaliza cada texto con un archivo UTF-8, con esta prioridad independiente para cada variante:

1. `.claude/protocolo_pm.md` y `.claude/protocolo_pm_corto.md` en el directorio del proyecto desde el que se ejecuta el hook.
2. `~/.config/upttec-ia/protocolo_pm.md` y `~/.config/upttec-ia/protocolo_pm_corto.md`.
3. Texto incluido en el kit.

### Motores

```bash
mkdir -p ~/.config/upttec-ia
cp motores.example.json ~/.config/upttec-ia/motores.json
```

El ejemplo incluye:

```json
{
  "codex": ["codex", "exec", "--full-auto", "{prompt}"],
  "gemini": ["gemini", "-p", "{prompt}", "--yolo"],
  "default": "codex",
  "respaldo": "gemini",
  "timeout": 1800,
  "timeouts": {"codex": 1800, "gemini": 1800}
}
```

Añade otro nombre con una lista de argumentos y selecciónalo mediante `--motor nombre`. `{prompt}` se sustituye dentro de cada argumento; no pasa por un shell. Los valores del archivo se combinan con los predeterminados. Puedes usar `"respaldo": null` para desactivarlo. `timeout` fija el plazo general en segundos y `timeouts` lo ajusta por motor. Las pruebas usan el plazo general.

**Solo `--test` usa un shell**, porque acepta una orden proporcionada por ti. Revisa esa orden antes de ejecutarla. Los argumentos de motores se ejecutan como listas, sin `shell=True`.

Los worktrees están en `~/.local/share/upttec-ia/delegar/wt/<id>` y los estados, logs y resultados de pruebas en `~/.local/share/upttec-ia/delegar/tareas/<id>.json`. Los registros guardan las rutas reales necesarias para operar y la salida de los agentes; revísalos antes de compartirlos.

Para pruebas o instalaciones aisladas, `DELEGAR_HOME` cambia la base `~/.local/share/upttec-ia` (se añade `delegar/` dentro) y `DELEGAR_CONFIG` indica el archivo de motores. No afectan al instalador, que utiliza `$HOME`.

## Pruebas

```bash
python3 -m unittest discover -s tests -v
bash tests/test_install.sh
```

Usan repositorios temporales y motores falsos; no requieren agentes reales ni credenciales. La integración continua las ejecuta en Ubuntu con Python 3.11.

## Desinstalar

Desde el clon:

```bash
./uninstall.sh
```

Retira el hook del kit, su enlace y los archivos instalados. Mantiene los demás hooks y ajustes; conserva tareas, configuración, caché y respaldo para que puedas revisarlos. No restaura todo el respaldo sobre tus ajustes actuales. Descarta o integra tus tareas antes de desinstalar si quieres eliminar sus worktrees desde el CLI.

## Licencia y créditos

Licencia [MIT](LICENSE). Copyright UPTTEC IA.

Hecho por UPTTEC IA.
