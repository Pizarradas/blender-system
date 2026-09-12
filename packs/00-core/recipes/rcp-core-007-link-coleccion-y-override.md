---
id: RCP-CORE-007
kind: recipe
title: Colección enlazada de una librería y su library override
pack: CORE
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
inputs: [ruta_libreria, nombre_coleccion]
outputs: [linked_collection, override_root]
idempotent: true
destructive: false
cost: medium
requires: [BKB-CORE-L1-002, BKB-CORE-L4-015]
tags: [libraries, link, overrides, pipeline]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.BlendDataLibraries.html
  - https://docs.blender.org/api/current/bpy.types.ID.html
  - https://docs.blender.org/manual/en/latest/files/linked_libraries/library_overrides.html
  - https://docs.blender.org/api/current/bpy.types.Collection.html
---

# Enlazar una colección y crear su override

## Objetivo
Enlazar una colección concreta de un `.blend` externo, instanciarla en la escena y crear su library
override editable, sin duplicar el enlace si ya existe.

## Criterio de aceptación
- `linked.library is not None` y su `filepath` apunta a la librería solicitada.
- Existe un override cuya `override_library.reference` es la colección enlazada.
- Segunda ejecución no crea una segunda instancia ni un segundo override.
- No se intenta escribir en ningún ID con `library is not None`.

## Precondiciones
- La librería existe y contiene una colección con ese nombre exacto.
- La jerarquía a enlazar tiene una **colección raíz** que contiene todo lo necesario: con jerarquías poco
  claras algunos datos pueden no sobrescribirse correctamente.
- Object Mode; escena y view layer activos disponibles (necesarios para `override_hierarchy_create`).

## Procedimiento
```python
import bpy, os

def link_collection(lib_path, coll_name):
    # 1. PROBE — ¿ya está enlazada esta colección desde esta librería?
    abs_lib = bpy.path.abspath(lib_path)
    assert os.path.isfile(abs_lib), f"library not found: {abs_lib}"
    existing = bpy.data.collections.get((coll_name, lib_path))
    if existing is not None:
        return existing

    # 2. ACT — enlace por API de datos, sin operadores de file browser
    with bpy.data.libraries.load(lib_path, link=True) as (src, dst):
        assert coll_name in src.collections, f"{coll_name} not in {lib_path}"
        dst.collections = [coll_name]
    linked = dst.collections[0]
    assert linked is not None, "library load returned None"
    return linked

def instance_collection(linked):
    inst_name = f"BKB_{linked.name}_inst"
    inst = bpy.data.objects.get((inst_name, None))
    if inst is None:
        inst = bpy.data.objects.new(inst_name, None)
        inst.instance_type = 'COLLECTION'
        inst.instance_collection = linked
        inst["BKB_created_by"] = "bkb-agent"
        bpy.context.scene.collection.objects.link(inst)
    return inst

def ensure_override(linked):
    for coll in bpy.data.collections:
        ov = coll.override_library
        if ov is not None and ov.reference is linked:
            return coll                                    # idempotente
    return linked.override_hierarchy_create(
        bpy.context.scene, bpy.context.view_layer, reference=None, do_fully_editable=False)

linked = link_collection("//lib/chars.blend", "CHAR_Hero")
inst = instance_collection(linked)
override = ensure_override(linked)
bpy.context.view_layer.update()
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Enlace real | V-GEO | `linked.library is not None` |
| Override correcto | V-GEO | `override.override_library.reference is linked` |
| Idempotencia | V-GEO | Repetir devuelve los mismos IDs |
| Nada escrito en la librería | V-GEO | Ningún ID con `library is not None` mutado |

```python
assert linked.library is not None
assert override is not None and override.override_library is not None
assert override.override_library.reference is linked
again_linked = link_collection("//lib/chars.blend", "CHAR_Hero")
assert again_linked is linked and ensure_override(linked) is override
```

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| `AttributeError` al editar | El ID es enlazado y de solo lectura (PIT-CORE-022) | Editar el override, no la referencia |
| El nombre resuelve al ID equivocado | Colisión entre local y enlazado (PIT-CORE-021) | Buscar por par `(nombre, ruta)`, como hace la receta |
| Parte de la jerarquía no queda sobrescrita | La raíz no contiene todo lo necesario | Reestructurar la librería con una colección raíz completa |
| Los keyframes del override no se pueden editar | Las `Action` enlazadas permiten edición muy limitada | Reemplazar por una `Action` local |
| Enlace fallido con nombres largos | Enlazar desde 5.x hacia 4.5 con nombres de ID largos | Mantener nombres cortos o igualar versiones |

## Reversión
```python
lib = linked.library
bpy.data.objects.remove(inst, do_unlink=True)
bpy.data.libraries.remove(lib, do_unlink=True)   # elimina la librería y sus IDs enlazados
```
