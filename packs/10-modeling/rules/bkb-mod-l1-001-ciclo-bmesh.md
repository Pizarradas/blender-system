---
id: BKB-MOD-L1-001
title: Cierra siempre el ciclo de bmesh con to_mesh y free, y no liberes el BMesh de Edit Mode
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
tags: [bmesh, lifecycle, datablocks]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bmesh.html
  - https://docs.blender.org/api/current/bmesh.types.html
---

# Ciclo de vida de `bmesh`

## Norma

Todo `BMesh` creado con `bmesh.new()` se escribe con `to_mesh()` y se libera con `free()` en un
`finally`; todo `BMesh` obtenido con `bmesh.from_edit_mesh()` se cierra con
`bmesh.update_edit_mesh()` y **nunca** con `free()`.

## Motivo

`bmesh.new()` asigna una estructura en C cuya propiedad es del script: si no se libera, la memoria y el
data-block temporal quedan vivos hasta el final del proceso. `bmesh.from_edit_mesh()` devuelve el
`BMesh` que Blender está usando para la sesión de edición (`bm.is_wrapped == True`); liberarlo deja a
Blender con un puntero inválido. Además, mutar un `BMesh` de Object Mode no afecta a `obj.data` hasta
que se llama a `to_mesh()`: sin esa llamada la mutación se descarta sin ningún aviso.
`bmesh.update_edit_mesh(mesh, *, loop_triangles=True, destructive=True)` necesita `destructive=True`
cuando se añadió o eliminó geometría, porque con `False` Blender asume que solo cambiaron posiciones y
deja la teselación inconsistente.

## Procedimiento

```python
import bpy
import bmesh


def bkb_edit_object_mode(obj):
    """Mutación topológica desde Object Mode. El BMesh es propiedad del script."""
    assert obj.type == "MESH"
    assert obj.mode == "OBJECT", f"se esperaba OBJECT, hay {obj.mode}"
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.to_mesh(obj.data)
    finally:
        if not bm.is_wrapped:
            bm.free()
    obj.data.update()


def bkb_edit_edit_mode(obj):
    """Mutación desde Edit Mode. El BMesh es propiedad de Blender."""
    assert obj.mode == "EDIT"
    bm = bmesh.from_edit_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.update_edit_mesh(obj.data, destructive=True)
    # sin bm.free()


def bkb_read_evaluated(obj):
    """Lectura del resultado CON modificadores, sin mutar nada."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    try:
        bm.from_object(obj, dg)
        return {"verts": len(bm.verts), "faces": len(bm.faces)}
    finally:
        bm.free()
```

## Verificación

```python
import bpy

# 1. No quedan meshes huérfanos nuevos tras la operación.
orphans = [m.name for m in bpy.data.meshes if m.users == 0 and not m.use_fake_user]
assert orphans == orphans_before, f"data-blocks huérfanos nuevos: {set(orphans) - set(orphans_before)}"

# 2. La mutación llegó al data-block (to_mesh se ejecutó).
assert len(obj.data.polygons) == expected_faces

# 3. El BMesh de Edit Mode nunca se libera: comprobable por la propiedad, no por convención.
bm = bmesh.from_edit_mesh(obj.data) if obj.mode == "EDIT" else None
if bm is not None:
    assert bm.is_wrapped is True
```
