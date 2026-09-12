---
id: BKB-CORE-L3-012
title: Comprueba por introspección que la propiedad, el enum o el operador existen antes de usarlos
pack: CORE
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.bpy_struct, bpy.ops, bpy.app]
requires: []
conflicts_with: []
superseded_by: ""
tags: [introspection, versioning, enums]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.bpy_struct.html
  - https://docs.blender.org/api/current/bpy.app.html
  - https://docs.blender.org/api/current/bpy.ops.html
  - https://developer.blender.org/docs/release_notes/compatibility/
---

# Introspección antes de asumir

## Norma
Antes de escribir una propiedad, un valor de enum o de invocar un operador que no hayas verificado en la
versión objetivo, comprueba su existencia por introspección y ramifica por `bpy.app.version`.

## Motivo
Los nombres cambian entre versiones (por ejemplo `bpy.types.Sequence` pasó a `Strip` en 4.4, y los
identificadores de `*_tool` de brushes pasaron a `*_brush_type` en 5.0). Escribir un valor de enum
inexistente lanza `TypeError` con el conjunto válido en el mensaje, lo que solo descubres en ejecución.
`bpy_struct` ofrece `is_property_set`, `is_property_readonly`, `path_resolve` y `keys()`, y las
colecciones de `bpy.ops` permiten comprobar la existencia del módulo y del operador antes de llamarlo.

## Procedimiento
```python
import bpy

def has_prop(struct, name):
    return name in struct.bl_rna.properties

def enum_values(struct, prop):
    return [item.identifier for item in struct.bl_rna.properties[prop].enum_items]

def has_operator(module, name):
    return hasattr(bpy.ops, module) and name in dir(getattr(bpy.ops, module))

obj = bpy.data.objects["BKB_Plate"]
assert has_prop(obj, "rotation_mode")
assert 'XYZ' in enum_values(obj, "rotation_mode")
assert not obj.is_property_readonly("location")

if bpy.app.version >= (5, 0, 0):
    system_props = obj.bl_system_properties_get()     # solo 5.0+
else:
    system_props = None
```

## Verificación
```python
assert has_operator("object", "transform_apply")
assert bpy.app.version[:2] >= (4, 5), f"unsupported Blender {bpy.app.version_string}"
```
