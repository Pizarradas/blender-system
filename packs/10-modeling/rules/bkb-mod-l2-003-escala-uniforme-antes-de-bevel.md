---
id: BKB-MOD-L2-003
title: Comprueba que la escala del objeto es uniforme antes de añadir Bevel, Solidify o Shrinkwrap
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: []
conflicts_with: []
superseded_by: ""
tags: [escala, bevel, solidify, shrinkwrap, unidades]
verification: [V-MOD, V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.BevelModifier.html
  - https://docs.blender.org/api/current/bpy.types.SolidifyModifier.html
  - https://docs.blender.org/api/current/bpy.types.ShrinkwrapModifier.html
  - https://docs.blender.org/api/current/bpy.types.Object.html
---

# Escala uniforme como precondición

## Norma

Antes de añadir un `BEVEL`, `SOLIDIFY` o `SHRINKWRAP`, comprueba que `obj.scale` es uniforme y no nula;
si no lo es, aplica la escala tras hacer snapshot, compensa el parámetro, o rechaza la tarea indicando el
motivo — nunca continúes en silencio.

## Motivo

Estos modificadores interpretan sus distancias (`width`, `thickness`, `offset`, `project_limit`) en
espacio **local** del objeto, y la escala del objeto se aplica después. Con `obj.scale == (1, 1, 3)` una
anchura de bisel constante en local se convierte en anchuras distintas en mundo según la orientación de
cada arista, y un `thickness` de Solidify produce una carcasa de grosor variable. Blender no lanza
ninguna excepción ni muestra ningún aviso: el resultado simplemente está mal, y el síntoma se atribuye
casi siempre al parámetro en lugar de a la escala. El caso `scale` con un componente cero es peor todavía,
porque colapsa la geometría y hace degenerar todas las caras de un plano. Aplicar la escala es
destructivo y modifica las coordenadas del mesh, de modo que exige snapshot previo (`INV-06`).

## Procedimiento

```python
import bpy


def bkb_scale_uniform(obj, tol=1e-4):
    sx, sy, sz = obj.scale
    if min(abs(sx), abs(sy), abs(sz)) < tol:
        return False
    return abs(sx - sy) <= tol and abs(sy - sz) <= tol


DISTANCE_SENSITIVE = {"BEVEL", "SOLIDIFY", "SHRINKWRAP"}


def bkb_guard_scale(obj, mtype, policy="reject"):
    """policy: 'reject' | 'apply' | 'compensate'."""
    if mtype not in DISTANCE_SENSITIVE or bkb_scale_uniform(obj):
        return 1.0

    if policy == "reject":
        raise RuntimeError(
            f"{obj.name}: escala no uniforme {tuple(obj.scale)}; "
            f"{mtype} interpreta distancias en espacio local"
        )
    if policy == "apply":
        snapshot = obj.data.copy()              # INV-06
        snapshot.name = f"BKB_snap_scale_{obj.data.name}"
        snapshot.use_fake_user = True
        with bpy.context.temp_override(object=obj, active_object=obj,
                                      selected_objects=[obj],
                                      selected_editable_objects=[obj]):
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return 1.0
    if policy == "compensate":
        # Solo válido si la no uniformidad es leve y el parámetro es un único escalar.
        return 1.0 / (sum(abs(c) for c in obj.scale) / 3.0)
    raise ValueError(policy)


factor = bkb_guard_scale(obj, "BEVEL", policy="reject")
bev = obj.modifiers.get("BKB_Bevel") or obj.modifiers.new("BKB_Bevel", "BEVEL")
bev.offset_type = "WIDTH"
bev.width = 0.01 * factor
bev.segments = 3
```

## Verificación

```python
# 1. Precondición cumplida en el momento de añadir el modificador.
assert bkb_scale_uniform(obj), f"escala no uniforme: {tuple(obj.scale)}"

# 2. Ningún componente de escala anulado.
assert all(abs(c) > 1e-6 for c in obj.scale)

# 3. El resultado evaluado no tiene caras degeneradas por colapso de escala.
import bmesh
dg = bpy.context.evaluated_depsgraph_get()
me_eval = obj.evaluated_get(dg).to_mesh()
try:
    assert all(p.area > 1e-8 for p in me_eval.polygons), "caras degeneradas en el evaluado"
finally:
    obj.evaluated_get(dg).to_mesh_clear()
```
