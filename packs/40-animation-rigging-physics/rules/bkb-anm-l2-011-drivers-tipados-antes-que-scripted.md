---
id: BKB-ANM-L2-011
title: Prefiere drivers tipados a expresiones SCRIPTED y declara la dependencia de Auto Run
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.Driver", "bpy.types.DriverVariable", "bpy.types.DriverTarget", "bpy.app.driver_namespace"]
requires: ["BKB-ANM-L1-001"]
conflicts_with: []
superseded_by: ""
tags: ["drivers", "auto-run", "security", "portability"]
verification: ["V-ANIM"]
sources:
  - https://docs.blender.org/api/current/bpy.types.Driver.html
  - https://docs.blender.org/api/current/bpy.types.DriverVariable.html
  - https://docs.blender.org/api/current/bpy.types.DriverTarget.html
  - https://docs.blender.org/manual/en/latest/editors/preferences/save_load.html
  - https://docs.blender.org/manual/en/latest/animation/drivers/introduction.html
---

# Prefiere drivers tipados a expresiones `SCRIPTED` y declara la dependencia de *Auto Run*

## Norma
Usa `Driver.type` en `{AVERAGE, SUM, MIN, MAX}` con variables tipadas (`TRANSFORMS`, `LOC_DIFF`,
`ROTATION_DIFF`, `SINGLE_PROP`, `CONTEXT_PROP`) siempre que sea posible; si necesitas `SCRIPTED`,
verifica `is_simple_expression` y declara en el REPORT que el resultado depende de *Auto Run Python
Scripts*. Nunca habilites esa preferencia desde un script.

## Motivo
Las expresiones de driver son scripts Python, y Blender **no ejecuta scripts al abrir un fichero por
defecto** por seguridad: *Auto Run Python Scripts* está desactivado y tiene una lista de *Excluded
Paths*. Un rig con drivers `SCRIPTED` no simples aparece congelado en el equipo de otra persona sin
error visible. Las expresiones "simples" (aritmética y funciones built-in) se evalúan sin el
intérprete Python completo, así que son más rápidas y no dependen de la preferencia;
`Driver.is_simple_expression` dice de qué lado está cada driver. Un driver tipado no evalúa Python en
ningún caso.

Si además usas `bpy.app.driver_namespace`, el rig deja de ser autocontenido: el namespace se resetea
al cargar un fichero y solo se puede repoblar desde un handler `load_post` marcado `@persistent`.

## Procedimiento
```python
import bpy

obj = bpy.data.objects["BKB_Cube"]
ctrl = bpy.data.objects["BKB_Ctrl"]

fcs = obj.driver_add('modifiers["BKB_Bevel"].width')   # lista si index == -1
fc = fcs[0] if isinstance(fcs, list) else fcs
drv = fc.driver
drv.type = 'AVERAGE'                       # tipado: sin Python

var = drv.variables.new()                  # new() no toma argumentos
var.name, var.type = "ctrl_z", 'TRANSFORMS'
tgt = var.targets[0]
tgt.id = ctrl
tgt.transform_type, tgt.transform_space = 'LOC_Z', 'LOCAL_SPACE'
tgt.use_fallback_value, tgt.fallback_value = True, 0.0
```

## Verificación
```python
assert fc.driver is not None and fc.driver.is_valid, "driver could not be evaluated"
assert len(fc.driver.variables) >= 1
for var in fc.driver.variables:
    assert var.is_name_valid, var.name
    for tgt in var.targets:
        if var.type != 'CONTEXT_PROP':
            assert tgt.id is not None, f"{var.name}: target without id"
        assert not tgt.is_fallback_used, f"{var.name}: data_path did not resolve"
if fc.driver.type == 'SCRIPTED':
    assert fc.driver.is_simple_expression, \
        "non-simple SCRIPTED driver: requires Auto Run Python Scripts, declare it in the REPORT"
```
