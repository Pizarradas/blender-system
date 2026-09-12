---
id: BKB-MOD-L1-002
title: Construye con from_pydata declarando el winding y recalcula las normales al terminar
pack: MOD
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: []
conflicts_with: []
superseded_by: ""
tags: [from_pydata, construccion, normales, winding]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bmesh.ops.html
  - https://docs.blender.org/manual/en/latest/modeling/meshes/structure.html
---

# Construcción con `from_pydata`

## Norma

Al construir con `from_pydata(vertices, edges, faces, shade_flat=True)`, pasa `edges=[]` y llama a
`mesh.update(calc_edges=True)`, define los índices de cada cara en sentido antihorario visto desde el
lado al que debe apuntar la normal, y termina con un recálculo explícito de normales de cara.

## Motivo

`from_pydata` no valida ni deduce nada: escribe las listas tal cual. El orden de los índices de una
cara determina su *winding* y por tanto el sentido de su normal, que es la que decide el sombreado, el
lado exterior en un Solidify y el signo del volumen. Si las caras se generan por algoritmo, el orden no
es fiable y el resultado son normales mezcladas sin ningún mensaje de error. Pasar `edges=[]` es lo
correcto cuando hay caras, pero las aristas no existen hasta que `mesh.update(calc_edges=True)` las
deriva. Además `shade_flat=True` es el default de la firma: dejarlo implícito marca todas las caras como
flat.

## Procedimiento

```python
import bpy
import bmesh


def bkb_build_mesh(name, verts, faces, smooth=False):
    me = bpy.data.meshes.new(name)
    # edges=[] y derivación posterior; shade_flat explícito, no implícito.
    me.from_pydata(verts, [], faces, shade_flat=not smooth)
    me.update(calc_edges=True)

    if me.validate(verbose=False):
        raise RuntimeError(f"{name}: from_pydata produjo geometría inválida")
    if me.validate_material_indices():
        raise RuntimeError(f"{name}: índices de material fuera de rango")

    # El winding declarado no se asume: se hace coherente de forma explícita.
    bm = bmesh.new()
    try:
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
    finally:
        bm.free()
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


# Cubo con winding antihorario visto desde fuera en cada cara.
V = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
     (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
     (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
obj = bkb_build_mesh("BKB_cube", V, F, smooth=False)
```

## Verificación

```python
import bmesh

me = obj.data
assert len(me.vertices) == 8
assert len(me.polygons) == 6
assert len(me.edges) == 12, "mesh.update(calc_edges=True) no se ejecutó"

bm = bmesh.new()
try:
    bm.from_mesh(me)
    # Malla cerrada: toda arista con exactamente dos caras.
    assert all(len(e.link_faces) == 2 for e in bm.edges), "la malla no es cerrada"
    # Winding coherente hacia fuera: volumen firmado positivo.
    assert bm.calc_volume(signed=True) > 0.0, "winding invertido global"
    # Sin caras degeneradas.
    assert all(f.calc_area() > 1e-8 for f in bm.faces)
finally:
    bm.free()
```
