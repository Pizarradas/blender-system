---
id: BKB-SHD-L1-004
title: Decide explícitamente si el material va en el DATA o en el OBJECT
pack: SHD
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["Object.material_slots", "MaterialSlot.link", "Mesh.materials"]
requires: []
conflicts_with: []
superseded_by: ""
tags: ["material", "slots", "datablocks", "reuse"]
verification: ["V-MAT"]
sources:
  - https://docs.blender.org/api/current/bpy.types.MaterialSlot.html
  - https://docs.blender.org/api/current/bpy.types.Object.html
---

# Decide explícitamente si el material va en el DATA o en el OBJECT

## Norma
Antes de asignar un material, fija `material_slots[i].link` a `'DATA'` (compartido por todos los
objetos que usan esa malla) o a `'OBJECT'` (variante por objeto), y escribe en la colección que
corresponde a ese `link`.

## Motivo
`MaterialSlot.link` vale `'DATA'` por defecto y determina de dónde se lee el material efectivo: con
`'DATA'` la fuente es `obj.data.materials[i]`, con `'OBJECT'` es `obj.material_slots[i].material`.
Escribir en `obj.data.materials` cuando el slot está en `'OBJECT'` no cambia nada visible, y hacerlo
en `'DATA'` sobre una malla compartida modifica en silencio todos los objetos que la instancian. En
ambos casos el script "funciona" y el resultado es incorrecto.

## Procedimiento
```python
import bpy

def assign_material(obj, mat, index=0, link="DATA"):
    data = obj.data
    while len(data.materials) <= index:
        data.materials.append(None)
    slot = obj.material_slots[index]
    slot.link = link
    if link == "DATA":
        data.materials[index] = mat
    else:
        slot.material = mat
    return slot

# variante por objeto sobre malla compartida
slot = assign_material(obj_b, bpy.data.materials["BKB_Variant"], 0, link="OBJECT")
```

## Verificación
```python
assert slot.link == "OBJECT"
assert slot.material is bpy.data.materials["BKB_Variant"]
# la malla compartida no cambió:
assert obj_a.material_slots[0].material is not slot.material or \
       obj_a.material_slots[0].link == "OBJECT"
assert all(s.material is not None for s in obj_b.material_slots)
```
