---
id: BKB-SHD-L2-005
title: Mantén material_index dentro del rango de slots existentes
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["MeshPolygon.material_index", "Object.material_slots", "Mesh.materials"]
requires: ["BKB-SHD-L1-004"]
conflicts_with: []
superseded_by: ""
tags: ["material", "slots", "mesh", "integrity"]
verification: ["V-MAT", "V-GEO"]
sources:
  - https://docs.blender.org/api/current/bpy.types.MeshPolygon.html
  - https://docs.blender.org/api/current/bpy.types.MaterialSlot.html
---

# Mantén material_index dentro del rango de slots existentes

## Norma
Después de añadir, reordenar o eliminar slots, reescribe los `polygon.material_index` afectados y
comprueba que todo índice cumple `0 <= material_index < len(obj.material_slots)`.

## Motivo
La asignación de material por cara es un índice entero a la lista de slots, no una referencia al
material. Añadir un material al final no cambia el aspecto de ninguna cara, y eliminar un slot
intermedio desplaza todos los índices posteriores, con lo que caras enteras cambian de acabado. Un
índice fuera de rango no lanza excepción al escribirse: se resuelve al primer slot o pinta sin
material, y el error aparece mucho después, en el render.

## Procedimiento
```python
import bpy

def set_face_material(obj, mat, faces=None):
    """Asigna `mat` a un slot (reutilizándolo si existe) y apunta las caras a ese índice."""
    data = obj.data
    idx = next((i for i, m in enumerate(data.materials) if m is mat), None)
    if idx is None:
        data.materials.append(mat)
        idx = len(data.materials) - 1
    target = data.polygons if faces is None else [data.polygons[i] for i in faces]
    for poly in target:
        poly.material_index = idx
    data.update()
    return idx

idx = set_face_material(obj, bpy.data.materials["BKB_Trim"], faces=[0, 1, 2])
```

## Verificación
```python
n_slots = len(obj.material_slots)
assert n_slots == len(obj.data.materials)
assert all(0 <= p.material_index < n_slots for p in obj.data.polygons)
assert all(p.material_index == idx for p in [obj.data.polygons[i] for i in (0, 1, 2)])
assert None not in list(obj.data.materials)
```
