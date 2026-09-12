---
id: BKB-MOD-L2-005
title: Audita doubles y caras degeneradas antes de mutar, con tolerancia relativa al tamaño del objeto
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: [BKB-MOD-L1-001]
conflicts_with: []
superseded_by: ""
tags: [limpieza, doubles, degenerate, tolerancia, bmesh]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bmesh.ops.html
  - https://docs.blender.org/api/current/bmesh.types.html
  - https://docs.blender.org/api/current/bpy.ops.mesh.html
---

# Doubles y caras degeneradas

## Norma

Audita primero con `bmesh.ops.find_doubles` y con `f.calc_area()`, y solo después limpia con
`bmesh.ops.remove_doubles` y `bmesh.ops.dissolve_degenerate` pasando `dist` **explícitamente** y
calculado como fracción de la diagonal del bounding box; el orden es doubles → geometría suelta →
degeneradas → normales.

## Motivo

El default de `dist` en `bmesh.ops.remove_doubles(bm, verts=[], use_connected=False, dist=0)` es `0`, de
modo que llamarlo sin argumento no fusiona prácticamente nada y el script parece funcionar sin hacer
nada. Al revés, una constante como `0.001` copiada de un tutorial fusiona el objeto entero si el objeto
mide centímetros: la tolerancia solo tiene sentido relativa al tamaño de la geometría. `find_doubles`
devuelve `{'targetmap': ...}` sin mutar, lo que permite medir el daño antes de causarlo y aplicarlo
después con `bmesh.ops.weld_verts`. El orden importa porque cada paso cambia la adyacencia del siguiente:
disolver degeneradas después de fusionar duplicados evita recalcular, y recalcular normales al final
evita hacerlo sobre caras que van a desaparecer.

## Procedimiento

```python
import bpy
import bmesh
import mathutils


def bkb_bbox_diag(obj):
    pts = [obj.matrix_world @ mathutils.Vector(c) for c in obj.bound_box]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
    hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    return (hi - lo).length


def bkb_tol(obj, frac=1e-4):
    return max(bkb_bbox_diag(obj) * frac, 1e-6)


def bkb_audit(obj, frac=1e-4):
    """PROBE puro: no muta nada."""
    dist = bkb_tol(obj, frac)
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        doubles = bmesh.ops.find_doubles(bm, verts=bm.verts, keep_verts=[], dist=dist)
        return {
            "dist": dist,
            "doubles": len(doubles["targetmap"]),
            "loose_verts": sum(1 for v in bm.verts if not v.link_edges),
            "wire_edges": sum(1 for e in bm.edges if e.is_wire),
            "degenerate_faces": sum(1 for f in bm.faces if f.calc_area() < 1e-8),
            "non_manifold_edges": sum(1 for e in bm.edges if not e.is_manifold),
        }
    finally:
        bm.free()


def bkb_clean(obj, frac=1e-4):
    dist = bkb_tol(obj, frac)
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        # 1. doubles — dist SIEMPRE explícito
        bmesh.ops.remove_doubles(bm, verts=bm.verts, use_connected=False, dist=dist)
        # 2. geometría suelta
        loose = [v for v in bm.verts if not v.link_edges]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        # 3. degeneradas
        bmesh.ops.dissolve_degenerate(bm, dist=dist, edges=bm.edges)
        # 4. normales al final
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(obj.data)
    finally:
        bm.free()
    obj.data.update()


before = bkb_audit(obj)
before_verts = len(obj.data.vertices)
bkb_clean(obj)
after = bkb_audit(obj)
```

## Verificación

```python
# 1. La auditoría posterior está limpia en lo que se prometió limpiar.
assert after["doubles"] == 0, f"quedan {after['doubles']} duplicados"
assert after["degenerate_faces"] == 0
assert after["loose_verts"] == 0
assert after["wire_edges"] == 0

# 2. La tolerancia fue relativa y no absurda para el tamaño del objeto.
assert 1e-6 <= after["dist"] <= bkb_bbox_diag(obj) * 1e-3

# 3. No se destruyó geometría legítima: el conteo baja, pero no se colapsa.
assert len(obj.data.polygons) > 0
kept = len(obj.data.vertices) / max(before_verts, 1)
assert kept > 0.5, f"se perdió el {100 * (1 - kept):.0f}% de los vértices: tolerancia excesiva"

# 4. Idempotencia: una segunda limpieza no cambia nada.
n = (len(obj.data.vertices), len(obj.data.polygons))
bkb_clean(obj)
assert (len(obj.data.vertices), len(obj.data.polygons)) == n
```
