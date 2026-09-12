---
id: BKB-CORE-L4-015
title: No edites datos enlazados; crea un library override o hazlos locales de forma explícita
pack: CORE
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.ID, bpy.types.BlendDataLibraries]
requires: [BKB-CORE-L1-002]
conflicts_with: []
superseded_by: ""
tags: [libraries, link, append, overrides, destructive]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.BlendDataLibraries.html
  - https://docs.blender.org/api/current/bpy.types.ID.html
  - https://docs.blender.org/manual/en/latest/files/linked_libraries/library_overrides.html
---

# Enlazado es de solo lectura

## Norma
Si `id.library is not None`, no intentes escribir en él: crea un override con `id.override_create()` u
`override_hierarchy_create(scene, view_layer)`, o hazlo local con `make_local()` solo si el vínculo debe
romperse, declarándolo como cambio destructivo.

## Motivo
Los IDs enlazados pertenecen a otro fichero y son de solo lectura; `ID.library` los identifica y
`is_library_indirect` distingue el enlace indirecto. Los library overrides existen para "editar datos
enlazados manteniéndolos sincronizados con el fichero original", funcionan mejor cuando la raíz de la
jerarquía es una colección enlazada e instanciada, y admiten overrides recursivos. `make_local()` puede
devolver una copia del original y elimina la sincronía con la librería. Con librerías presentes, los
nombres pueden colisionar y hay que resolver por el par `(nombre, ruta)`.

## Procedimiento
```python
import bpy

def link_collection(lib_path, coll_name, instance=True):
    with bpy.data.libraries.load(lib_path, link=True) as (src, dst):
        assert coll_name in src.collections, f"{coll_name} not in {lib_path}"
        dst.collections = [coll_name]
    linked = dst.collections[0]
    if instance:
        inst = bpy.data.objects.new(f"BKB_{coll_name}_inst", None)
        inst.instance_type = 'COLLECTION'
        inst.instance_collection = linked
        bpy.context.scene.collection.objects.link(inst)
    return linked

linked = link_collection("//lib/chars.blend", "CHAR_Hero")
override = linked.override_hierarchy_create(bpy.context.scene, bpy.context.view_layer)
```

## Verificación
```python
assert linked.library is not None, "collection is not linked"
assert override is not None and override.override_library is not None
assert override.override_library.reference is linked
```
