---
id: BKB-CORE-L3-010
title: Mide geometría sobre el objeto evaluado y libera siempre con to_mesh_clear
pack: CORE
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.Object, bpy.types.Depsgraph, bpy.types.ID]
requires: [BKB-CORE-L3-009]
conflicts_with: []
superseded_by: ""
tags: [depsgraph, geometry, memory]
verification: [V-GEO, V-PERF]
sources:
  - https://docs.blender.org/api/current/bpy.types.Object.html
  - https://docs.blender.org/api/current/bpy.types.Depsgraph.html
  - https://docs.blender.org/api/current/bpy.types.ID.html
---

# Evaluado para medir, `to_mesh_clear` para cerrar

## Norma
Toda medición de geometría (conteos, bounding box, triángulos) se hace sobre
`obj.evaluated_get(depsgraph)`; si usas `to_mesh()`, llama a `to_mesh_clear()` en un `finally`, y pasa
`depsgraph=` cuando pidas `preserve_all_data_layers=True`.

## Motivo
El original en `bpy.data` no tiene modificadores, shape keys ni constraints aplicados. La API del
depsgraph indica que el objeto evaluado tiene animación, drivers, constraints y modificadores aplicados,
y que para mallas `object_eval.data` ya incluye los modificadores. `to_mesh()` devuelve una malla
temporal propiedad del objeto: sin `to_mesh_clear()` sigue viva y la memoria crece por iteración. Por
defecto solo se calculan los data layers necesarios para viewport y render; para conservar todos hace
falta `preserve_all_data_layers=True`, y entonces `depsgraph` es obligatorio.

## Procedimiento
```python
import bpy

def evaluated_counts(obj, all_layers=False):
    dg = bpy.context.evaluated_depsgraph_get()
    ob_eval = obj.evaluated_get(dg)
    if not all_layers:
        return {"verts": len(ob_eval.data.vertices), "polys": len(ob_eval.data.polygons)}
    me = ob_eval.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
    try:
        me.calc_loop_triangles()
        return {"verts": len(me.vertices), "polys": len(me.polygons),
                "tris": len(me.loop_triangles), "uv_layers": len(me.uv_layers)}
    finally:
        ob_eval.to_mesh_clear()

stats = evaluated_counts(bpy.data.objects["BKB_Plate"], all_layers=True)
```

## Verificación
```python
assert stats["verts"] > 0 and stats["tris"] >= stats["polys"]
assert bpy.data.objects["BKB_Plate"].is_evaluated is False, "measuring the original, not the evaluated copy"
```
