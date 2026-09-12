---
id: BKB-MOD-L3-001
title: Estima el coste antes de aplicar Subdivision, Remesh o Array y aborta si supera el límite declarado
pack: MOD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: [BKB-MOD-L2-006]
conflicts_with: []
superseded_by: ""
tags: [coste, subsurf, remesh, array, multires, presupuesto]
verification: [V-PERF, V-MOD]
sources:
  - https://docs.blender.org/api/current/bpy.types.SubsurfModifier.html
  - https://docs.blender.org/api/current/bpy.types.MultiresModifier.html
  - https://docs.blender.org/api/current/bpy.types.RemeshModifier.html
  - https://docs.blender.org/api/current/bpy.types.ArrayModifier.html
  - https://docs.blender.org/api/current/bpy.types.DecimateModifier.html
---

# Presupuesto de coste antes de subdividir o remallar

## Norma

Estima el número de caras resultante **antes** de escribir `levels`, `voxel_size` o `count`, compara la
estimación contra el límite declarado en el PLAN, y aborta con reporte si el resultado sería bloqueante;
expresa `voxel_size` como fracción de la diagonal del bounding box, nunca como constante absoluta.

## Motivo

El crecimiento de estas operaciones es multiplicativo o cúbico, no lineal: `SUBSURF` y `MULTIRES`
multiplican las caras por unos ×4 por nivel, con `levels` en rango `[0, 11]` para `SUBSURF` y `[0, 255]`
para `MULTIRES`; `ARRAY` multiplica por `count`; `MIRROR` por `2**k` con `k` ejes activos; y `REMESH` en
`mode='VOXEL'` genera del orden de `volumen_bbox / voxel_size**3` celdas. Un nivel 6 de subdivisión sobre
200 000 caras son unos 800 millones: el proceso no falla con un error legible, se queda sin memoria. Y una
constante como `voxel_size = 0.01` es razonable en un objeto de un metro y catastrófica en uno de cien.
Como el objetivo es abortar **antes** de mutar, la estimación tiene que hacerse sobre propiedades leídas,
sin evaluar el depsgraph.

## Procedimiento

```python
import bpy
import mathutils

WARN_VERTS, BLOCK_VERTS = 1_000_000, 10_000_000
WARN_SUBSURF_LEVELS, BLOCK_SUBSURF_LEVELS = 3, 5


def bkb_bbox_diag(obj):
    pts = [obj.matrix_world @ mathutils.Vector(c) for c in obj.bound_box]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
    hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    return (hi - lo).length


def bkb_estimate_faces(obj):
    """Estimación de orden de magnitud del stack visible. No evalúa el depsgraph."""
    f = len(obj.data.polygons)
    for m in obj.modifiers:
        if not m.show_viewport:
            continue
        if m.type in {"SUBSURF", "MULTIRES"}:
            f *= 4 ** m.levels
        elif m.type == "ARRAY" and m.fit_type == "FIXED_COUNT":
            f *= m.count
        elif m.type == "MIRROR":
            f *= 2 ** sum(1 for axis in m.use_axis if axis)
        elif m.type == "DECIMATE" and m.decimate_type == "COLLAPSE":
            f = int(f * m.ratio)
    return f


def bkb_gate(obj):
    """Devuelve ('ok'|'warn'|'block', motivo). No muta nada."""
    est_faces = bkb_estimate_faces(obj)
    est_verts = est_faces * 2          # cota superior grosera para quads
    if est_verts > BLOCK_VERTS:
        return "block", f"estimación {est_verts} verts > {BLOCK_VERTS}"

    diag = bkb_bbox_diag(obj)
    for m in obj.modifiers:
        if m.type in {"SUBSURF", "MULTIRES"} and m.show_viewport:
            if m.levels >= BLOCK_SUBSURF_LEVELS:
                return "block", f"{m.name}.levels = {m.levels}"
        if m.type == "REMESH" and m.mode == "VOXEL":
            if m.voxel_size < diag / 1000:
                return "block", f"{m.name}.voxel_size {m.voxel_size} < diag/1000"
            if m.voxel_size < diag / 200:
                return "warn", f"{m.name}.voxel_size {m.voxel_size} < diag/200"
    if est_verts > WARN_VERTS:
        return "warn", f"estimación {est_verts} verts > {WARN_VERTS}"
    for m in obj.modifiers:
        if m.type in {"SUBSURF", "MULTIRES"} and m.levels >= WARN_SUBSURF_LEVELS:
            return "warn", f"{m.name}.levels = {m.levels}"
    return "ok", ""


def bkb_set_voxel_size(obj, mod, frac=1 / 300):
    """voxel_size relativo al tamaño real del objeto."""
    assert mod.type == "REMESH"
    mod.mode = "VOXEL"                # BLOCKS | SMOOTH | SHARP | VOXEL
    mod.voxel_size = bkb_bbox_diag(obj) * frac
    return mod.voxel_size


status, reason = bkb_gate(obj)
if status == "block":
    raise RuntimeError(f"{obj.name}: coste bloqueante — {reason}")
```

## Verificación

```python
# 1. La puerta se evaluó y no está en estado bloqueante.
status, reason = bkb_gate(obj)
assert status != "block", f"coste bloqueante no detectado a tiempo: {reason}"

# 2. voxel_size dentro del rango relativo permitido.
diag = bkb_bbox_diag(obj)
for m in obj.modifiers:
    if m.type == "REMESH" and m.mode == "VOXEL":
        assert m.voxel_size >= diag / 1000, f"{m.name}.voxel_size fuera de presupuesto"

# 3. Los niveles de subdivisión en viewport están por debajo del bloqueo.
for m in obj.modifiers:
    if m.type in {"SUBSURF", "MULTIRES"}:
        assert m.levels < 5, f"{m.name}.levels = {m.levels}"

# 4. El resultado real no excede el presupuesto declarado, medido en el evaluado.
after = bkb_counts(obj, evaluated=True)
assert after["verts"] <= declared_vert_budget, f"{after['verts']} > {declared_vert_budget}"

# 5. La estimación previa no se desvió más de un orden de magnitud del resultado real.
est = bkb_estimate_faces(obj)
assert 0.1 <= (est / max(after["faces"], 1)) <= 10.0, f"estimación {est} vs real {after['faces']}"
```
