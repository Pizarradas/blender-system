---
id: BKB-CORE-L1-003
title: Enlaza todo objeto creado a una colección en el mismo paso de creación
pack: CORE
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.Object, bpy.types.Collection, bpy.types.ViewLayer]
requires: [BKB-CORE-L1-002]
conflicts_with: []
superseded_by: ""
tags: [collections, scene, view-layer]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.BlendDataObjects.html
  - https://docs.blender.org/api/current/bpy.types.CollectionObjects.html
  - https://docs.blender.org/api/current/bpy.types.LayerCollection.html
---

# Crear implica enlazar

## Norma
Tras `bpy.data.objects.new(...)`, enlaza el objeto con `collection.objects.link(obj)` antes de cualquier
otra operación, y comprueba que la colección destino no está excluida del view layer con el que vas a
trabajar.

## Motivo
`BlendDataObjects.new(name, object_data)` añade el objeto a `bpy.data` pero no a ninguna escena: el
objeto existe, no está en el grafo de la escena, no aparece en el outliner y no tiene contrapartida
evaluada. El enlace lo hace `CollectionObjects.link(object)`. Además la visibilidad tiene dos capas: la
del data-block (`Collection.hide_viewport`, `hide_render`) y la del view layer
(`LayerCollection.exclude`, `hide_viewport`, `is_visible`); con `exclude = True` el objeto no forma
parte de ese view layer aunque esté enlazado.

## Procedimiento
```python
import bpy

def ensure_collection(name, parent=None):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
    parent = parent or bpy.context.scene.collection
    if coll.name not in parent.children:
        parent.children.link(coll)
    return coll

target = ensure_collection("BKB_Work")
obj = bpy.data.objects.new("BKB_Plate", bpy.data.meshes.new("BKB_Plate"))
target.objects.link(obj)
```

## Verificación
```python
assert target.name in {c.name for c in obj.users_collection}
assert obj.name in bpy.context.view_layer.objects, "collection excluded from this view layer"
```
