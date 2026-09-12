---
id: BKB-MOD-L2-004
title: Verifica manifold en los dos operandos y elige el solver de Boolean según la versión
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: [BKB-MOD-L2-001]
conflicts_with: []
superseded_by: ""
tags: [boolean, manifold, solver, version-branch]
verification: [V-GEO, V-MOD, V-PERF]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/booleans.html
  - https://docs.blender.org/api/current/bpy.types.BooleanModifier.html
  - https://docs.blender.org/api/4.5/bpy.types.BooleanModifier.html
  - https://docs.blender.org/api/5.2/bpy.types.BooleanModifier.html
---

# Boolean: manifold y solver

## Norma

Antes de añadir un `BOOLEAN`, comprueba que ambos operandos no tienen aristas non-manifold y que sus
bounding boxes se solapan en espacio mundo; usa `solver='EXACT'` por defecto, reserva `'MANIFOLD'` para
operandos cerrados verificados, y obtén el identificador del solver rápido por versión
(`'FAST'` en 4.5, `'FLOAT'` en 5.x).

## Motivo

El manual es explícito: "Only Manifold meshes are guaranteed to give proper results. Non-manifold ones
(especially meshes with holes) will usually work well, but might give odd glitches and artifacts. However,
the Manifold Solver will not work at all on non-manifold meshes". Es decir, `'MANIFOLD'` no degrada:
falla. Y el identificador del solver rápido **cambió de nombre entre ramas**: la RNA de 4.5 lista
`FAST`, `EXACT`, `MANIFOLD`, y la de 5.2 lista `FLOAT`, `EXACT`, `MANIFOLD`, con default `EXACT` en ambas.
Escribir el identificador de la otra rama produce `TypeError`. A esto se suma que un boolean cuyos
operandos no se intersecan, o cuyo `object` está sin asignar, no lanza ningún error: simplemente no
cambia nada, lo que se confunde con un fallo del solver.

## Procedimiento

```python
import bpy
import bmesh
import mathutils


def bkb_non_manifold_edges(obj):
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        return sum(1 for e in bm.edges if not e.is_manifold)
    finally:
        bm.free()


def bkb_bbox_overlap(a, b):
    pa = [a.matrix_world @ mathutils.Vector(c) for c in a.bound_box]
    pb = [b.matrix_world @ mathutils.Vector(c) for c in b.bound_box]
    for i in range(3):
        if max(p[i] for p in pa) < min(p[i] for p in pb):
            return False
        if max(p[i] for p in pb) < min(p[i] for p in pa):
            return False
    return True


def bkb_boolean(obj, cutter, operation="DIFFERENCE", prefer_manifold=False):
    assert operation in {"INTERSECT", "UNION", "DIFFERENCE"}
    nm_a = bkb_non_manifold_edges(obj)
    nm_b = bkb_non_manifold_edges(cutter)
    if not bkb_bbox_overlap(obj, cutter):
        raise RuntimeError(f"{obj.name} y {cutter.name} no se solapan: el boolean sería no-op")

    if prefer_manifold and nm_a == 0 and nm_b == 0:
        solver = "MANIFOLD"
    else:
        solver = "EXACT"      # existe en 4.5 y en 5.x; default en ambas

    mod = obj.modifiers.get("BKB_Boolean") or obj.modifiers.new("BKB_Boolean", "BOOLEAN")
    mod.operand_type = "OBJECT"
    mod.object = cutter
    mod.operation = operation
    mod.solver = solver
    return mod, {"non_manifold_base": nm_a, "non_manifold_cutter": nm_b, "solver": solver}


# Identificador del solver rápido, si se necesita explícitamente.
FAST_SOLVER = "FAST" if bpy.app.version < (5, 0) else "FLOAT"

mod, probe = bkb_boolean(obj, cutter, operation="DIFFERENCE", prefer_manifold=True)
```

## Verificación

```python
import bpy

# 1. El identificador usado existe en esta build: se comprueba contra la RNA, no de memoria.
valid = set(mod.bl_rna.properties["solver"].enum_items.keys())
assert mod.solver in valid, f"{mod.solver!r} no está en {sorted(valid)}"
assert FAST_SOLVER in valid, f"la rama de versión es incorrecta: {sorted(valid)}"

# 2. MANIFOLD solo con operandos limpios.
if mod.solver == "MANIFOLD":
    assert probe["non_manifold_base"] == 0 and probe["non_manifold_cutter"] == 0

# 3. Operando asignado y modificador activo.
assert mod.object is not None and mod.show_viewport and mod.show_render

# 4. El boolean hizo algo: el conteo evaluado difiere del data-block.
dg = bpy.context.evaluated_depsgraph_get()
me_eval = obj.evaluated_get(dg).to_mesh()
try:
    assert len(me_eval.polygons) != len(obj.data.polygons), "boolean no-op"
    assert all(p.area > 1e-8 for p in me_eval.polygons), "caras degeneradas tras el boolean"
finally:
    obj.evaluated_get(dg).to_mesh_clear()
```
