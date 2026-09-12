---
id: BKB-CORE-L2-008
title: Al emparentar por API de datos, fija matrix_parent_inverse para conservar la transformación
pack: CORE
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.Object]
requires: [BKB-CORE-L2-006, BKB-CORE-L3-009]
conflicts_with: []
superseded_by: ""
tags: [parenting, transform, matrices]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.Object.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
---

# Parenting sin saltos

## Norma
Al asignar `child.parent`, guarda antes `child.matrix_world`, fija
`child.matrix_parent_inverse = parent.matrix_world.inverted()` y restaura la `matrix_world` guardada.

## Motivo
`matrix_parent_inverse` es "la inversa de la matriz del padre en el momento del emparentado": es lo que
el operador `bpy.ops.object.parent_set(type='OBJECT', keep_transform=...)` calcula por dentro. Asignar
`child.parent` por API de datos deja esa matriz en identidad, con lo que la transformación del padre se
aplica encima de la del hijo y el hijo salta. Si el padre tiene escala 0 en algún eje, `inverted()`
lanza `ValueError`, de ahí `inverted_safe()`.

## Procedimiento
```python
import bpy

def parent_keep_transform(child, parent, parent_type='OBJECT'):
    assert parent_type in {'OBJECT', 'ARMATURE', 'LATTICE', 'VERTEX', 'VERTEX_3', 'BONE'}
    world = child.matrix_world.copy()
    child.parent = parent
    child.parent_type = parent_type
    child.matrix_parent_inverse = parent.matrix_world.inverted_safe()
    child.matrix_world = world
    bpy.context.view_layer.update()
    return world

child = bpy.data.objects["BKB_Bolt"]
parent = bpy.data.objects["BKB_Plate"]
expected = parent_keep_transform(child, parent)
```

## Verificación
```python
delta = max(abs(a - b) for ra, rb in zip(child.matrix_world, expected) for a, b in zip(ra, rb))
assert child.parent is parent and delta < 1e-5, f"child moved on parenting (delta={delta})"
```
