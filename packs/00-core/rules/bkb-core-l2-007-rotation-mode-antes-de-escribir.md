---
id: BKB-CORE-L2-007
title: Fija rotation_mode antes de escribir cualquier canal de rotación
pack: CORE
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.Object]
requires: []
conflicts_with: []
superseded_by: ""
tags: [transform, rotation, enums]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.Object.html
  - https://docs.blender.org/api/current/bpy_types_enum_items/object_rotation_mode_items.html
---

# `rotation_mode` primero, rotación después

## Norma
Lee o fija `obj.rotation_mode` antes de escribir `rotation_euler`, `rotation_quaternion` o
`rotation_axis_angle`, y escribe únicamente el canal que corresponde a ese modo.

## Motivo
La API es explícita: `rotation_mode` (por defecto `'XYZ'`) determina qué canal se usa y "los valores de
los otros modos de rotación no se utilizan". Escribir `rotation_euler` con `rotation_mode ==
'QUATERNION'` no produce ningún error y no rota nada: fallo silencioso. Los valores válidos son
`QUATERNION`, `XYZ`, `XZY`, `YXZ`, `YZX`, `ZXY`, `ZYX` y `AXIS_ANGLE`, y el orden Euler cambia el
resultado.

## Procedimiento
```python
import bpy
from math import radians

obj = bpy.data.objects["BKB_Plate"]

VALID = {'QUATERNION', 'XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX', 'AXIS_ANGLE'}

def set_euler(obj, xyz_degrees, order='XYZ'):
    assert order in VALID and order not in {'QUATERNION', 'AXIS_ANGLE'}
    obj.rotation_mode = order
    obj.rotation_euler = tuple(radians(a) for a in xyz_degrees)

def set_quat(obj, quat):
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = quat

set_euler(obj, (0.0, 0.0, 45.0), order='XYZ')
bpy.context.view_layer.update()
```

## Verificación
```python
from math import degrees
assert obj.rotation_mode == 'XYZ'
assert abs(degrees(obj.rotation_euler.z) - 45.0) < 1e-4
```
