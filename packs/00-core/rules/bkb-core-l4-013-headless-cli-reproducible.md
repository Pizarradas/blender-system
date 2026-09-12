---
id: BKB-CORE-L4-013
title: Ejecuta en headless con --factory-startup y --python-exit-code, en el orden correcto de argumentos
pack: CORE
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.app, bpy.ops]
requires: [BKB-CORE-L1-001]
conflicts_with: []
superseded_by: ""
tags: [headless, cli, reproducibility, batch]
verification: [V-PERF]
sources:
  - https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html
  - https://docs.blender.org/api/current/bpy.app.html
  - https://docs.blender.org/api/current/info_advanced_blender_as_bpy.html
---

# Invocación headless reproducible

## Norma
Toda ejecución automatizada usa `blender --background --factory-startup <fichero.blend>
--python-exit-code 1 --python <script.py> -- <args>`, en ese orden, y el script termina con
`sys.exit(code)` tras emitir un REPORT JSON marcado.

## Motivo
Sin `--factory-startup` se cargan el fichero de arranque, las preferencias y los add-ons del usuario, y
el resultado deja de ser reproducible. Sin `--python-exit-code <0..255>` una excepción del script no
cambia el código de salida y el proceso padre cree que todo fue bien. El manual también advierte de que
"los argumentos se ejecutan en el orden en que se dan": cargar el `.blend` después de fijar ajustes los
sobrescribe. Los argumentos posteriores a `--` llegan a `sys.argv`. La ejecución de scripts automáticos
está deshabilitada por defecto (`--disable-autoexec`), lo que afecta a drivers con expresiones Python.

## Procedimiento
```python
# task.py
import bpy, json, sys, traceback

REPORT = {"version": bpy.app.version_string, "version_file": bpy.app.version_file,
          "background": bpy.app.background, "changes": [], "asserts": 0}

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    assert bpy.app.version[:2] >= (4, 5), f"unsupported {bpy.app.version_string}"
    REPORT["argv"] = argv
    return 0

if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        REPORT["error"] = traceback.format_exc()
        code = 2
    print("BKB_REPORT " + json.dumps(REPORT, default=str))
    sys.exit(code)
```

```bash
blender --background --factory-startup scene.blend \
        --python-exit-code 1 --python task.py -- --target BKB_Plate
```

## Verificación
```python
# En el proceso padre, tras subprocess.run(...):
assert proc.returncode == 0, f"blender failed rc={proc.returncode}"
line = next(l for l in proc.stdout.splitlines() if l.startswith("BKB_REPORT "))
report = json.loads(line[len("BKB_REPORT "):])
assert report["background"] is True and "error" not in report
```
