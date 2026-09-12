---
id: BKB-CORE-L2-006
title: Coloca objetos con matrix_world y reserva location/rotation/scale para objetos sin padre
pack: CORE
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.Object]
requires: [BKB-CORE-L3-009]
conflicts_with: []
superseded_by: ""
tags: [transform, matrices, parenting]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.Object.html
  - https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html
---

# Posición final se escribe en `matrix_world`

## Norma
Para fijar la posición final de un objeto escribe `matrix_world`; usa `location`, `rotation_*` y `scale`
solo cuando el objeto no tiene padre, ni constraints, ni delta transforms distintos de identidad.

## Motivo
`matrix_basis` es la matriz de loc/rot/scale **incluyendo los deltas**, y se aplica antes que
constraints y parenting. `matrix_local` es relativa al padre y solo tiene sentido con parenting de
objeto. `matrix_world` es el resultado final, e incorpora padre, `matrix_parent_inverse`, deltas y
constraints. Escribir `location` en un objeto con padre mueve el objeto en su espacio local, no al punto
del mundo que pediste. Además la escritura es diferida: hay que actualizar antes de volver a leer.

## Procedimiento
```python
import bpy
from mathutils import Matrix, Vector

obj = bpy.data.objects["BKB_Plate"]
target = Matrix.Translation(Vector((1.0, 2.0, 0.5)))

obj.matrix_world = target            # válido con o sin padre
bpy.context.view_layer.update()      # obligatorio antes de leer

# Variante equivalente calculando la base a mano (útil si necesitas matrix_basis explícita)
if obj.parent is not None:
    obj.matrix_basis = (obj.parent.matrix_world @ obj.matrix_parent_inverse).inverted_safe() @ target
else:
    obj.matrix_basis = target
bpy.context.view_layer.update()
```

## Verificación
```python
assert (obj.matrix_world.translation - Vector((1.0, 2.0, 0.5))).length < 1e-6
```
