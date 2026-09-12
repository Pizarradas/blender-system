---
id: RCP-MOD-004
kind: recipe
title: Boolean con validación previa de manifold y selección de solver por versión
pack: MOD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: ["objeto base MESH", "objeto cortador MESH", "operación INTERSECT|UNION|DIFFERENCE", "preferencia de solver"]
outputs: ["modificador BKB_Boolean configurado", "reporte con solver elegido, manifold y deltas evaluados"]
idempotent: true
destructive: false
cost: medium
requires: [BKB-MOD-L2-004, BKB-MOD-L2-006, BKB-MOD-L2-005]
tags: [boolean, manifold, solver, version-branch, diagnostico]
verification: [V-GEO, V-MOD, V-PERF]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/booleans.html
  - https://docs.blender.org/api/current/bpy.types.BooleanModifier.html
  - https://docs.blender.org/api/4.5/bpy.types.BooleanModifier.html
  - https://docs.blender.org/api/5.2/bpy.types.BooleanModifier.html
---

# Boolean validado

## Objetivo

Añadir un modificador `BOOLEAN` que funcione en 4.5 y en 5.x, con el solver elegido a partir del estado
real de manifold de los dos operandos y con evidencia de que la operación produjo el efecto esperado.

## Criterio de aceptación

- `mod.solver` está en `mod.bl_rna.properties["solver"].enum_items.keys()` de la build en curso.
- `solver == 'MANIFOLD'` solo si ambos operandos tienen `non_manifold_edges == 0`.
- Los bounding boxes de base y cortador se solapan en espacio mundo.
- El conteo de caras del mesh evaluado difiere del conteo del data-block.
- El evaluado no tiene caras con área menor que `1e-8`.
- En una `DIFFERENCE` sobre operandos cerrados, el volumen firmado del evaluado es menor que el del base.
- `obj.data` no cambia.

## Precondiciones

- Base y cortador de tipo `MESH`, ambos en Object Mode, con escala uniforme y no nula.
- El cortador debe intersecar al base; si no, la receta aborta en lugar de dejar un no-op.
- Blender 4.5 LTS o superior.

## Procedimiento

```python
import bpy
import bmesh
import mathutils

# El identificador del solver rápido cambió de nombre entre ramas.
FAST_SOLVER = "FAST" if bpy.app.version < (5, 0) else "FLOAT"


def _non_manifold(obj):
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        return sum(1 for e in bm.edges if not e.is_manifold)
    finally:
        bm.free()


def _bbox_overlap(a, b):
    pa = [a.matrix_world @ mathutils.Vector(c) for c in a.bound_box]
    pb = [b.matrix_world @ mathutils.Vector(c) for c in b.bound_box]
    for i in range(3):
        if max(p[i] for p in pa) < min(p[i] for p in pb):
            return False
        if max(p[i] for p in pb) < min(p[i] for p in pa):
            return False
    return True


def _eval_stats(obj):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj.evaluated_get(dg)
    me = obj_eval.to_mesh()
    try:
        bm = bmesh.new()
        try:
            bm.from_mesh(me)
            return {"verts": len(me.vertices), "faces": len(me.polygons),
                    "degenerate": sum(1 for p in me.polygons if p.area < 1e-8),
                    "volume": bm.calc_volume(signed=True),
                    "non_manifold": sum(1 for e in bm.edges if not e.is_manifold)}
        finally:
            bm.free()
    finally:
        obj_eval.to_mesh_clear()


def rcp_mod_004(obj, cutter, operation="DIFFERENCE", prefer="EXACT"):
    # 1. PROBE
    assert obj.type == "MESH" and cutter.type == "MESH"
    assert obj.mode == "OBJECT"
    assert operation in {"INTERSECT", "UNION", "DIFFERENCE"}
    if not _bbox_overlap(obj, cutter):
        raise RuntimeError(f"{obj.name} y {cutter.name} no se solapan: el boolean sería no-op")

    nm_base, nm_cut = _non_manifold(obj), _non_manifold(cutter)
    valid_before = _eval_stats(obj)

    # Selección de solver: MANIFOLD solo si la precondición del manual se cumple.
    if prefer == "MANIFOLD" and nm_base == 0 and nm_cut == 0:
        solver = "MANIFOLD"
    elif prefer == "FAST":
        solver = FAST_SOLVER
    else:
        solver = "EXACT"

    # 2. ACT
    mod = obj.modifiers.get("BKB_Boolean") or obj.modifiers.new("BKB_Boolean", "BOOLEAN")
    assert mod.type == "BOOLEAN"
    valid = set(mod.bl_rna.properties["solver"].enum_items.keys())
    if solver not in valid:
        raise RuntimeError(f"{solver!r} no existe en esta build; válidos: {sorted(valid)}")
    mod.operand_type = "OBJECT"      # OBJECT | COLLECTION
    mod.object = cutter
    mod.collection = None
    mod.operation = operation
    mod.solver = solver
    mod.use_self = False
    mod.use_hole_tolerant = False
    mod.show_viewport = True
    mod.show_render = True

    # 3. VERIFY
    after = _eval_stats(obj)
    report = {"solver": solver, "solver_valid": sorted(valid),
              "non_manifold_base": nm_base, "non_manifold_cutter": nm_cut,
              "operation": operation, "before": valid_before, "after": after,
              "delta_faces": after["faces"] - valid_before["faces"]}

    assert after["faces"] != len(obj.data.polygons), "boolean no-op: el evaluado no cambió"
    assert after["degenerate"] == 0, f"{after['degenerate']} caras degeneradas tras el boolean"
    if operation == "DIFFERENCE" and nm_base == 0 and nm_cut == 0:
        assert after["volume"] < valid_before["volume"], "DIFFERENCE no redujo el volumen"
    return mod, report


mod, report = rcp_mod_004(obj, cutter, operation="DIFFERENCE", prefer="MANIFOLD")
print(f"solver={report['solver']} delta_faces={report['delta_faces']}")
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| `mod.solver in mod.bl_rna.properties["solver"].enum_items.keys()` | V-MOD | `True` |
| `FAST_SOLVER in enum_items` | V-MOD | `True` (rama de versión correcta) |
| `MANIFOLD` usado | V-GEO | solo con `non_manifold == 0` en ambos operandos |
| `mod.object is not None` | V-MOD | `True` |
| caras del evaluado vs `obj.data` | V-MOD | distintas |
| caras con `area < 1e-8` en el evaluado | V-GEO | `0` |
| volumen firmado en `DIFFERENCE` | V-GEO | menor que antes |
| conteo de `obj.data` | V-GEO | sin cambios |
| tiempo/coste del solver `EXACT` | V-PERF | dentro del límite declarado |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| `TypeError` al asignar `solver` | se usó `'FAST'` en 5.x o `'FLOAT'` en 4.5 | usar `FAST_SOLVER` derivado de `bpy.app.version`, o `'EXACT'` |
| El resultado es idéntico al original | operandos que no se intersecan, `object` sin asignar, o `show_viewport=False` | la receta aborta en el primer caso; comprobar los otros dos en el reporte |
| `MANIFOLD` no produce nada | el manual: "the Manifold Solver will not work at all on non-manifold meshes" | limpiar los operandos o caer a `EXACT` |
| Caras finas o agujeros en el corte | superficies exactamente coplanares entre operandos | desplazar el cortador por encima de la tolerancia, o ajustar `double_threshold` (default `1e-06`) |
| El solver `EXACT` no termina | densidad alta o muchos n-gons casi coplanares | reducir el cortador, no poner `SUBSURF` por encima, evaluar `FAST_SOLVER` |
| `operand_type='COLLECTION'` no hace nada | la colección está vacía, o se asignó `object` en lugar de `collection` | asignar `mod.collection` y dejar `mod.object = None` |

## Reversión

```python
mod = obj.modifiers.get("BKB_Boolean")
if mod is not None:
    obj.modifiers.remove(mod)
```

`obj.data` nunca se modifica, así que eliminar el modificador restaura por completo el estado anterior.
Si el boolean se hubiera aplicado, la reversión requeriría el snapshot de `BKB-MOD-L4-001`.
