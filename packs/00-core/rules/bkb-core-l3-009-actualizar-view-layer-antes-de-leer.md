---
id: BKB-CORE-L3-009
title: Actualiza el view layer antes de leer cualquier dato derivado de una escritura
pack: CORE
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.ViewLayer, bpy.types.Depsgraph, bpy.types.Object]
requires: []
conflicts_with: []
superseded_by: ""
tags: [depsgraph, evaluation, transform]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html
  - https://docs.blender.org/api/current/bpy.types.ViewLayer.html
  - https://docs.blender.org/api/current/bpy.types.Depsgraph.html
---

# Escribir, actualizar, leer

## Norma
Después de escribir transformaciones, parenting, valores animados o cualquier entrada del depsgraph,
llama a `bpy.context.view_layer.update()` antes de leer `matrix_world`, `dimensions` o datos evaluados.

## Motivo
Los gotchas oficiales lo describen así: "para evitar recálculos costosos cada vez que se modifica una
propiedad, Blender aplaza la evaluación hasta que se necesitan los resultados", con el ejemplo de
asignar `location` y llamar después a `bpy.context.view_layer.update()`. Sin esa llamada leerás el valor
anterior sin ningún error. El caso más traicionero es `dimensions`: la API advierte que asignarlo
repetidamente no funciona porque necesita datos evaluados al día.

## Procedimiento
```python
import bpy
from mathutils import Vector

obj = bpy.data.objects["BKB_Plate"]
obj.location = Vector((1.0, 2.0, 3.0))
# aquí obj.matrix_world sigue siendo el valor antiguo
bpy.context.view_layer.update()
world = obj.matrix_world.copy()

for frame in range(1, 11):
    bpy.context.scene.frame_set(frame)               # dispara evaluación de animación
    dg = bpy.context.evaluated_depsgraph_get()       # re-obtener en cada iteración
    sample = obj.evaluated_get(dg).matrix_world.translation.copy()
```

## Verificación
```python
assert (world.translation - Vector((1.0, 2.0, 3.0))).length < 1e-6, "read stale matrix_world"
```
