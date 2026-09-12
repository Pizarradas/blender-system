---
id: RCP-ANM-004
kind: recipe
title: Driver tipado TRANSFORMS sin expresión Python
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
inputs: ["driven_object: str", "driven_path: str", "control_object: str", "transform_type: str"]
outputs: ["bpy.types.FCurve (driver)", "bpy.types.DriverVariable"]
idempotent: true
destructive: false
cost: low
requires: ["BKB-ANM-L2-011"]
tags: ["drivers", "transforms", "auto-run", "portability"]
verification: ["V-ANIM"]
sources:
  - https://docs.blender.org/api/current/bpy.types.Driver.html
  - https://docs.blender.org/api/current/bpy.types.DriverTarget.html
  - https://docs.blender.org/api/current/bpy.types.bpy_struct.html
  - https://docs.blender.org/manual/en/latest/editors/preferences/save_load.html
---

# Driver tipado `TRANSFORMS` sin expresión Python

## Objetivo
Controlar una propiedad con la transformación de otro objeto usando un driver tipado, que no depende
de *Auto Run Python Scripts*.

## Criterio de aceptación
- El driver existe en el `data_path` pedido y `driver.is_valid == True`.
- `driver.type != 'SCRIPTED'`: no hay expresión Python que evaluar.
- Hay exactamente una variable, de tipo `'TRANSFORMS'`, con `targets[0].id` rellenado.
- Mover el objeto de control cambia el valor evaluado de la propiedad.

## Precondiciones
- Existen el objeto controlado y el de control.
- El `data_path` es escribible y animable (no una propiedad read-only).

## Procedimiento
```python
import bpy

DRIVEN, DRIVEN_PATH = "BKB_Cube", 'modifiers["BKB_Bevel"].width'
CONTROL, TRANSFORM = "BKB_Ctrl", 'LOC_Z'

# 1. PROBE
obj = bpy.data.objects.get(DRIVEN)
ctrl = bpy.data.objects.get(CONTROL)
if obj is None or ctrl is None:
    raise LookupError(f"expected objects {DRIVEN} and {CONTROL}")
ad = obj.animation_data
existing = next((fc for fc in (ad.drivers if ad else []) if fc.data_path == DRIVEN_PATH), None)
print(f"PROBE driven={obj.name} path={DRIVEN_PATH} existing_driver={existing is not None}")

# 2. ACT — idempotente: reutiliza el driver si ya existe
if existing is not None:
    fc = existing
else:
    result = obj.driver_add(DRIVEN_PATH)
    fc = result[0] if isinstance(result, list) else result

drv = fc.driver
drv.type = 'AVERAGE'                      # tipado, sin Python
while len(drv.variables):                 # idempotencia: partir de cero
    drv.variables.remove(drv.variables[0])

var = drv.variables.new()
var.name = "ctrl_value"
var.type = 'TRANSFORMS'
tgt = var.targets[0]
tgt.id = ctrl
tgt.bone_target = ""
tgt.transform_type = TRANSFORM
tgt.transform_space = 'LOCAL_SPACE'
tgt.rotation_mode = 'AUTO'
tgt.use_fallback_value = True
tgt.fallback_value = 0.0

# 3. VERIFY
scene = bpy.context.scene
scene.frame_set(scene.frame_current)
assert drv.is_valid, "driver could not be evaluated"
assert drv.type != 'SCRIPTED', drv.type
assert len(drv.variables) == 1 and drv.variables[0].type == 'TRANSFORMS'
assert drv.variables[0].targets[0].id is ctrl
assert not drv.variables[0].targets[0].is_fallback_used, "data_path did not resolve"

dg = bpy.context.evaluated_depsgraph_get()
before = obj.evaluated_get(dg).path_resolve(DRIVEN_PATH)
ctrl.location.z += 0.25
scene.frame_set(scene.frame_current)
dg = bpy.context.evaluated_depsgraph_get()
after = obj.evaluated_get(dg).path_resolve(DRIVEN_PATH)
assert abs(before - after) > 1e-6, "control has no effect on the driven property"
ctrl.location.z -= 0.25
print(f"REPORT driver on {DRIVEN_PATH} type={drv.type} var={var.type} auto_run_required=False")
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| `driver.is_valid` | V-ANIM | `True` |
| `driver.type` | V-ANIM | distinto de `'SCRIPTED'` |
| Nº y tipo de variables | V-ANIM | 1, `'TRANSFORMS'` |
| `targets[0].id` | V-ANIM | el objeto de control |
| `is_fallback_used` | V-ANIM | `False` |
| Efecto medible | V-ANIM | el valor evaluado cambia |
| Dependencia de *Auto Run* | GOV-005 §5 | ninguna |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| El driver funciona aquí y no en el fichero entregado | driver `SCRIPTED` no simple + *Auto Run* desactivado | pasar a driver tipado, como en esta receta |
| `driver_add` devuelve una lista | `index == -1` en propiedades vectoriales | tomar `result[0]` o pasar `index=` |
| Valor congelado en 0 | `targets[0].id` sin rellenar | asignar el ID; comprobar `is_fallback_used` |
| Se acumulan variables al re-ejecutar | no se limpiaron | el bucle `variables.remove(...)` de la receta |

## Reversión
```python
obj.driver_remove(DRIVEN_PATH)
```
