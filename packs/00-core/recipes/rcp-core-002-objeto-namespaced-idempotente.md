---
id: RCP-CORE-002
kind: recipe
title: Objeto namespaced, idempotente, en su colección BKB_
pack: CORE
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
inputs: [nombre_base, tipo_de_data, coleccion_destino]
outputs: [object_reference, session_uid]
idempotent: true
destructive: false
cost: low
requires: [BKB-CORE-L1-002, BKB-CORE-L1-003, BKB-CORE-L4-014]
tags: [create, namespacing, collections, idempotence]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.BlendDataObjects.html
  - https://docs.blender.org/api/current/bpy.types.BlendDataCollections.html
  - https://docs.blender.org/api/current/bpy.types.CollectionObjects.html
  - https://docs.blender.org/api/current/bpy.types.ID.html
  - https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html
---

# Creación idempotente con namespace `BKB_`

## Objetivo
Garantizar la existencia de un objeto propiedad del agente, con nombre prefijado, enlazado a una
colección `BKB_` y sellado con custom properties de trazabilidad, sin duplicarlo si ya existe.

## Criterio de aceptación
- Tras dos ejecuciones consecutivas, `len(bpy.data.objects)` aumenta exactamente en 1 respecto al inicio.
- El objeto pertenece a la colección destino y está presente en `view_layer.objects`.
- `obj["BKB_created_by"] == "bkb-agent"` y el nombre empieza por `BKB_`.
- No se crean huérfanos: la data asignada tiene al menos un usuario.

## Precondiciones
- Blender >= 4.5, Object Mode, escena activa con `scene.collection` accesible.
- El nombre base no debe superar el límite de nombres de ID (63 bytes hasta 4.5; 255 en 5.0+).

## Procedimiento
```python
import bpy, time

PREFIX = "BKB_"

def ensure_collection(name, parent=None):
    name = name if name.startswith(PREFIX) else PREFIX + name
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
    parent = parent or bpy.context.scene.collection
    if coll.name not in parent.children:
        parent.children.link(coll)
    return coll

def ensure_mesh_object(base_name, collection_name="Work"):
    name = base_name if base_name.startswith(PREFIX) else PREFIX + base_name
    coll = ensure_collection(collection_name)

    # 1. PROBE — ¿ya existe y es mío?
    obj = bpy.data.objects.get((name, None))
    if obj is not None:
        assert obj.get("BKB_created_by") == "bkb-agent", f"{name} exists and is not agent-owned"
        if coll.name not in {c.name for c in obj.users_collection}:
            coll.objects.link(obj)
        return obj, obj.session_uid

    # 2. ACT — mutación mínima por API de datos
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)          # el nombre real puede llevar sufijo
    coll.objects.link(obj)
    obj["BKB_created_by"] = "bkb-agent"
    obj["BKB_rules"] = "BKB-CORE-L1-003,BKB-CORE-L4-014"
    obj["BKB_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    obj["BKB_blender"] = bpy.app.version_string
    return obj, obj.session_uid

obj, uid = ensure_mesh_object("Plate")
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Enlazado | V-GEO | La colección destino está en `obj.users_collection` |
| Visible al view layer | V-GEO | `obj.name in bpy.context.view_layer.objects` |
| Idempotencia | V-GEO | Segunda llamada devuelve el mismo `session_uid` |
| Sin huérfanos | V-GEO | `obj.data.users >= 1` |

```python
obj2, uid2 = ensure_mesh_object("Plate")
assert uid2 == uid and obj2 is obj, "recipe is not idempotent"
assert obj.name.startswith("BKB_") and obj.library is None
assert "BKB_Work" in {c.name for c in obj.users_collection}
assert obj.name in bpy.context.view_layer.objects
assert obj.data.users >= 1
```

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| Se crea `BKB_Plate.001` | Ya existía un objeto homónimo ajeno al agente | La aserción de propiedad lo detiene antes; elige otro nombre base |
| El objeto no aparece en el outliner | Falta el `link` (PIT-CORE-003) | La receta lo enlaza; revisa que no se haya editado |
| Está en `bpy.data` pero no en `view_layer.objects` | `LayerCollection.exclude` activo (PIT-CORE-015) | Desexcluir la colección o usar otra |
| El nombre se recorta | Excede el límite de bytes del ID | Nombres cortos; nunca reconstruyas la cadena (`BKB-CORE-L1-002`) |

## Reversión
```python
data = obj.data
bpy.data.objects.remove(obj, do_unlink=True)
if data.users == 0 and not data.use_fake_user:
    bpy.data.meshes.remove(data)
```
