---
id: BKB-CORE-L1-004
title: Borra data-blocks comprobando usuarios y cierra la tarea sin huérfanos nuevos
pack: CORE
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.ID, bpy.types.BlendData]
requires: [BKB-CORE-L1-002]
conflicts_with: []
superseded_by: ""
tags: [orphans, purge, lifecycle, destructive]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.BlendData.html
  - https://docs.blender.org/api/current/bpy.types.ID.html
  - https://docs.blender.org/api/current/bpy.types.BlendDataObjects.html
---

# Borrado seguro y cero huérfanos nuevos

## Norma
Antes de borrar un ID, comprueba `users` y quién lo referencia con `bpy.data.user_map`; borra con
`<collection>.remove(id, do_unlink=True)` y verifica al cerrar que el número de huérfanos no ha
aumentado respecto al censo inicial.

## Motivo
`objects.remove(object, *, do_unlink=True, ...)` borra el `Object` pero no su `Mesh`, que queda con
`users == 0` y sobrevive en el fichero. `BlendData.orphans_purge(do_local_ids=True,
do_linked_ids=True, do_recursive=False)` hace una sola pasada por defecto, así que la data que queda
huérfana *como consecuencia* del borrado no se elimina; devuelve el número de IDs borrados, que sirve
de aserción. `batch_remove` existe pero la propia API lo describe como "menos seguro y versátil (puede
romper Blender)". `use_fake_user` mantiene vivo un ID sin usuarios reales y hace que un purge parezca
no funcionar.

## Procedimiento
```python
import bpy

def orphan_count():
    total = 0
    for attr in ("objects", "meshes", "materials", "images", "actions", "node_groups", "collections"):
        total += sum(1 for i in getattr(bpy.data, attr) if i.users == 0 and not i.use_fake_user)
    return total

before = orphan_count()

users = bpy.data.user_map(subset=[obj])          # quién referencia al objeto
data = obj.data
bpy.data.objects.remove(obj, do_unlink=True)
if data is not None and data.users == 0 and not data.use_fake_user:
    bpy.data.meshes.remove(data)                 # solo si es tuyo y del tipo correcto

after = orphan_count()
```

## Verificación
```python
assert after <= before, f"orphans increased: {before} -> {after}"
purged = bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=False, do_recursive=True)
assert isinstance(purged, int)   # registra `purged` en el REPORT
```
