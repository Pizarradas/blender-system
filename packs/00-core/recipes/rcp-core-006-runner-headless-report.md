---
id: RCP-CORE-006
kind: recipe
title: Ejecución headless con código de salida y REPORT en JSON
pack: CORE
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
inputs: [ruta_blend, ruta_script, argumentos_extra]
outputs: [returncode, report_json]
idempotent: true
destructive: false
cost: low
requires: [BKB-CORE-L4-013, RCP-CORE-001]
tags: [headless, cli, batch, report, reproducibility]
verification: [V-PERF]
sources:
  - https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html
  - https://docs.blender.org/api/current/bpy.app.html
  - https://docs.blender.org/api/current/info_advanced_blender_as_bpy.html
---

# Runner headless reproducible

## Objetivo
Ejecutar una tarea de Blender en un proceso aislado, de forma reproducible, y recuperar en el proceso
padre un código de salida fiable y un REPORT JSON con el censo antes/después.

## Criterio de aceptación
- El proceso usa `--background --factory-startup` y `--python-exit-code 1`, en el orden fichero → ajustes → acción.
- Un fallo del script produce `returncode != 0`.
- El `stdout` contiene exactamente una línea `BKB_REPORT <json>` parseable.
- El REPORT incluye versión, censo inicial, censo final y lista de cambios.
- Repetir la ejecución sobre el mismo `.blend` de entrada no altera el fichero de entrada.

## Precondiciones
- Ejecutable `blender` >= 4.5 en el `PATH` (o ruta absoluta conocida).
- El script de tarea no depende de área, región ni selección previa (`BKB-CORE-L1-001`).
- Si la tarea necesita drivers con expresiones Python, declararlo: la autoejecución está desactivada por defecto.

## Procedimiento
```python
# ---------- task.py (se ejecuta dentro de Blender) ----------
import bpy, json, sys, traceback

def census():
    attrs = ("objects", "meshes", "materials", "collections", "actions", "images")
    return {a: len(getattr(bpy.data, a)) for a in attrs}

REPORT = {"version": bpy.app.version_string, "version_file": list(bpy.app.version_file),
          "background": bpy.app.background, "changes": [], "asserts": 0, "deviations": []}

def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    REPORT["asserts"] += 1

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    check(bpy.app.version[:2] >= (4, 5), f"unsupported Blender {bpy.app.version_string}")
    check(bpy.app.background is True, "expected background mode")
    REPORT["argv"] = argv
    REPORT["census_before"] = census()

    # ACT — tarea real aquí; ejemplo: garantizar la colección de trabajo
    coll = bpy.data.collections.get("BKB_Work") or bpy.data.collections.new("BKB_Work")
    if coll.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(coll)
        REPORT["changes"].append("linked BKB_Work to scene collection")

    REPORT["census_after"] = census()
    check("BKB_Work" in bpy.data.collections, "BKB_Work missing after ACT")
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

```python
# ---------- runner.py (proceso padre, Python normal) ----------
import json, shutil, subprocess

MARKER = "BKB_REPORT "

def run(blend, script, extra=(), blender=None, timeout=1800):
    exe = blender or shutil.which("blender")
    assert exe, "blender executable not found in PATH"
    cmd = [exe, "--background", "--factory-startup", str(blend),
           "--python-exit-code", "1", "--python", str(script), "--", *map(str, extra)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    lines = [l for l in proc.stdout.splitlines() if l.startswith(MARKER)]
    report = json.loads(lines[-1][len(MARKER):]) if lines else None
    return {"cmd": cmd, "returncode": proc.returncode, "report": report,
            "stderr_tail": proc.stderr[-2000:]}

result = run("scene.blend", "task.py", extra=["--target", "BKB_Plate"])
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Código de salida | V-PERF | `result["returncode"] == 0` |
| REPORT presente y único | V-PERF | Exactamente una línea con el marcador |
| Modo correcto | V-PERF | `report["background"] is True` |
| Sin errores silenciosos | V-PERF | `"error" not in report` y `report["asserts"] > 0` |

```python
assert result["returncode"] == 0, f"blender failed: {result['stderr_tail']}"
r = result["report"]
assert r is not None and r["background"] is True
assert "error" not in r and r["asserts"] >= 2
```

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| `returncode == 0` con el script roto | Falta `--python-exit-code` (PIT-CORE-018) | Añadirlo, y `sys.exit(code)` en el script |
| Ajustes ignorados | Orden de argumentos (PIT-CORE-029) | Fichero primero, ajustes después, acción al final |
| Resultado distinto en CI | Add-ons y preferencias del usuario (PIT-CORE-023) | `--factory-startup` |
| `poll() failed` solo en headless | El script usa operadores dependientes de área (PIT-CORE-001) | Reescribir con API de datos o `temp_override` |
| El proceso no termina | Simulación o render pesado | `timeout` en `subprocess.run`, ya presente |
| Sin línea de REPORT | El proceso murió antes del `print` | Revisar `stderr_tail`; tratar como fallo |

## Reversión
El runner no modifica el `.blend` de entrada. Si la tarea guarda, debe hacerlo en una ruta nueva; para
volver atrás, descartar el fichero de salida.
