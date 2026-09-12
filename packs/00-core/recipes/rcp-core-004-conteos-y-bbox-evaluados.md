---
id: RCP-CORE-004
kind: recipe
title: Conteos y bounding box de la geometría evaluada
pack: CORE
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
inputs: [objeto, flag_all_data_layers]
outputs: [stats_dict]
idempotent: true
destructive: false
cost: low
requires: [BKB-CORE-L3-009, BKB-CORE-L3-010, BKB-CORE-L3-011]
tags: [depsgraph, measure, geometry, memory]
verification: [V-GEO, V-PERF]
sources:
  - https://docs.blender.org/api/current/bpy.types.Object.html
  - https://docs.blender.org/api/current/bpy.types.Depsgraph.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.ViewLayer.html
---

# Medir geometría evaluada y liberar

## Objetivo
Obtener conteos (vértices, aristas, polígonos, triángulos) y bounding box en espacio mundo de la
geometría **con modificadores aplicados**, liberando toda malla temporal.

## Criterio de aceptación
- Las cifras corresponden al objeto evaluado, no al original.
- Se llama a `to_mesh_clear()` exactamente una vez por cada `to_mesh()`.
- Repetir la medición N veces no incrementa el número de mallas en `bpy.data`.
- Ninguna referencia a datos evaluados sobrevive al retorno de la función.

## Precondiciones
- El objeto está presente en el view layer usado (no excluido).
- Depsgraph en modo `VIEWPORT`: si el criterio es de render, declárese la desviación.

## Procedimiento
```python
import bpy
from mathutils import Vector

def evaluated_stats(obj, all_data_layers=False, view_layer=None):
    view_layer = view_layer or bpy.context.view_layer
    assert obj.name in view_layer.objects, f"{obj.name} not in view layer {view_layer.name}"

    # 1. PROBE — actualizar y re-obtener depsgraph y evaluado
    view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ob_eval = obj.evaluated_get(dg)
    mw = ob_eval.matrix_world.copy()

    me = None
    try:
        if all_data_layers:
            me = ob_eval.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
            src = me
        else:
            src = ob_eval.data
        src.calc_loop_triangles()
        corners = [mw @ Vector(c) for c in ob_eval.bound_box]
        stats = {
            "object": obj.name,
            "depsgraph_mode": dg.mode,
            "verts": len(src.vertices), "edges": len(src.edges),
            "polys": len(src.polygons), "tris": len(src.loop_triangles),
            "uv_layers": len(src.uv_layers),
            "bbox_world_min": [min(c[i] for c in corners) for i in range(3)],
            "bbox_world_max": [max(c[i] for c in corners) for i in range(3)],
        }
    finally:
        if me is not None:
            ob_eval.to_mesh_clear()

    stats["dimensions_world"] = [stats["bbox_world_max"][i] - stats["bbox_world_min"][i]
                                 for i in range(3)]
    return stats     # solo valores: ninguna referencia evaluada sale de aquí

before_meshes = len(bpy.data.meshes)
stats = evaluated_stats(bpy.data.objects["BKB_Plate"], all_data_layers=True)
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Evaluado, no original | V-GEO | `stats["verts"]` refleja los modificadores activos |
| Sin fuga de mallas | V-PERF | `len(bpy.data.meshes) == before_meshes` |
| Triángulos coherentes | V-GEO | `stats["tris"] >= stats["polys"]` |
| Bbox válido | V-GEO | Cada componente de `dimensions_world` es `>= 0` |

```python
assert len(bpy.data.meshes) == before_meshes, "temporary mesh leaked (missing to_mesh_clear)"
assert stats["tris"] >= stats["polys"] and all(d >= 0 for d in stats["dimensions_world"])
assert bpy.data.objects["BKB_Plate"].is_evaluated is False
```

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| Los conteos ignoran modificadores | Se leyó `obj.data` (PIT-CORE-006) | Usar el evaluado, como hace la receta |
| Memoria creciente en bucle | Falta `to_mesh_clear()` (PIT-CORE-007) | `try/finally`, ya presente |
| `RuntimeError` en `to_mesh` | `preserve_all_data_layers=True` sin `depsgraph=` | Pasar el depsgraph, obligatorio en ese caso |
| Cifras del frame anterior | `dg`/`ob_eval` reutilizados fuera del bucle | Re-obtener en cada iteración (`BKB-CORE-L3-011`) |
| Objeto sin evaluado | `LayerCollection.exclude` (PIT-CORE-015) | La aserción inicial lo detecta |

## Reversión
No aplica: receta de solo lectura. `to_mesh_clear()` deja el objeto como estaba.
