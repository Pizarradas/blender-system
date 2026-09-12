---
id: BKB-CORE-L3-011
title: No conserves referencias a datos evaluados ni a instancias entre pasos
pack: CORE
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.Depsgraph, bpy.types.ID, bpy.types.Context]
requires: [BKB-CORE-L1-002]
conflicts_with: []
superseded_by: ""
tags: [depsgraph, references, lifetime]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html
  - https://docs.blender.org/api/current/bpy.types.Depsgraph.html
  - https://docs.blender.org/api/current/bpy.types.Context.html
---

# Los datos evaluados son de un solo uso

## Norma
Obtén el depsgraph y los objetos evaluados justo antes de usarlos, copia los valores que necesites
(matrices, conteos, nombres) y descarta las referencias; itera `depsgraph.object_instances` sin guardar
sus elementos.

## Motivo
Los envoltorios Python "tienen una vida limitada" y Blender puede liberar los datos internos, lo que
puede provocar "accesos a memoria inválidos". `Context.evaluated_depsgraph_get()` y `Depsgraph.update()`
"invalidan todas las referencias a data-blocks evaluados". Sobre `object_instances`, la API es literal:
"úsalo solo como iterador, nunca como secuencia, y no conserves referencias a sus elementos". El
síntoma habitual es `ReferenceError: StructRNA ... has been removed`, y en el peor caso un crash.

## Procedimiento
```python
import bpy

def instance_matrices():
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for inst in dg.object_instances:               # solo iterar
        out.append({
            "name": inst.object.name,              # copia de valores, no de referencias
            "is_instance": inst.is_instance,
            "matrix": [list(row) for row in inst.matrix_world],
        })
    return out

snapshot = instance_matrices()

def safe(obj, uid):
    try:
        _ = obj.name
        return obj
    except ReferenceError:
        return next(o for o in bpy.data.objects if o.session_uid == uid)
```

## Verificación
```python
assert all(isinstance(row["matrix"][0][0], float) for row in snapshot)
assert all(set(row) == {"name", "is_instance", "matrix"} for row in snapshot), "snapshot holds live references"
```
