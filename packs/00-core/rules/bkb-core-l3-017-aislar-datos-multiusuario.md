---
id: BKB-CORE-L3-017
title: Aísla los datos multiusuario antes de mutarlos
pack: CORE
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.ID, bpy.types.Object, bpy.types.Mesh]
requires: [BKB-CORE-L1-004]
conflicts_with: []
superseded_by: ""
tags: [multiuser, data, destructive]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.ID.html
  - https://docs.blender.org/api/current/bpy.types.BlendData.html
  - https://docs.blender.org/manual/en/latest/scene_layout/object/editing/apply.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
---

# Comprobar `users` antes de mutar data

## Norma
Antes de modificar `obj.data`, materiales, acciones o cualquier ID compartido, comprueba `users`; si es
mayor que 1 y el cambio no debe propagarse, copia primero (`obj.data = obj.data.copy()`) o usa
`isolate_users=True` en el operador correspondiente.

## Motivo
`ID.users` es el número de usuarios del data-block. Un `Mesh` con dos objetos usuarios se edita una vez
y cambia los dos objetos: el manual de "Apply" avisa de que los datos multiusuario deben convertirse en
usuario único antes de aplicar transformaciones, y `bpy.ops.object.transform_apply` expone
`isolate_users` (por defecto `False`) exactamente por eso. `bpy.data.user_map(subset=[...])` dice quién
referencia a quién, lo que evita romper objetos ajenos a la tarea.

## Procedimiento
```python
import bpy

def isolate(obj):
    if obj.data is not None and obj.data.users > 1:
        shared = [o.name for o in bpy.data.objects if o is not obj and o.data is obj.data]
        obj.data = obj.data.copy()
        return {"isolated": True, "was_shared_with": shared}
    return {"isolated": False, "was_shared_with": []}

obj = bpy.data.objects["BKB_Plate"]
info = isolate(obj)
obj.data.transform(obj.matrix_basis)   # ahora la mutación es local
obj.data.update()
```

## Verificación
```python
assert obj.data.users == 1, "data still shared; mutation would affect other objects"
assert all(bpy.data.objects[n].data is not obj.data for n in info["was_shared_with"])
```
