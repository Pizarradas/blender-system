---
id: BKB-CORE-L1-001
title: Lee y escribe datos por bpy.data; usa bpy.context solo para saber qué mira el usuario
pack: CORE
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.data, bpy.context]
requires: []
conflicts_with: []
superseded_by: ""
tags: [context, data, headless]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.context.html
  - https://docs.blender.org/api/current/bpy.types.Context.html
  - https://docs.blender.org/api/current/bpy.app.html
---

# Lee y escribe datos por `bpy.data`, no por `bpy.context`

## Norma
Resuelve todo data-block por `bpy.data` y escribe siempre sobre el data-block; usa `bpy.context` solo
para leer estado de sesión (modo, view layer, activo, selección) y nunca como destino de escritura.

## Motivo
Todos los valores de `bpy.context` son de solo lectura: la documentación de `bpy.context` lo declara
explícitamente, y sus miembros dependen del área de la interfaz. En `--background` no hay área ni
región, así que gran parte del contexto es `None` (`bpy.app.background` es `True`). Un script que
depende de `bpy.context.object` funciona en el visor del usuario y falla en headless, y esa diferencia
es la causa raíz de la mayoría de fallos "no reproducibles".

## Procedimiento
```python
import bpy

# MAL: depende de qué tenga seleccionado el usuario
# obj = bpy.context.object

# BIEN: resolución explícita y verificable
obj = bpy.data.objects.get(("BKB_Plate", None))
if obj is None:
    raise LookupError("BKB_Plate not found in local data")

scene = bpy.data.scenes.get("Scene") or bpy.context.scene   # contexto solo como fallback de lectura
scene.frame_current = 10        # escritura sobre el data-block, nunca sobre el contexto
view_layer = bpy.context.view_layer     # lectura legítima de estado de sesión
```

## Verificación
```python
assert obj.name in bpy.data.objects, "object no longer resolvable in bpy.data"
assert bpy.data.scenes[scene.name].frame_current == 10
# el contexto no es escribible: esto debe fallar
try:
    bpy.context.object = obj
    raise AssertionError("context should be read-only")
except AttributeError:
    pass
```
