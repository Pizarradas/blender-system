---
id: BKB-ANM-L2-007
title: Organiza huesos con bone collections; bone layers y bone groups no existen
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.BoneCollection", "bpy.types.BoneCollections", "bpy.types.Armature.collections"]
requires: ["BKB-ANM-L2-006"]
conflicts_with: []
superseded_by: ""
tags: ["armature", "bone-collections", "breaking-change"]
verification: ["V-ANIM"]
sources:
  - https://developer.blender.org/docs/release_notes/4.0/python_api/
  - https://docs.blender.org/manual/en/latest/animation/armatures/bones/bone_collections.html
  - https://docs.blender.org/api/current/bpy.types.BoneCollections.html
  - https://docs.blender.org/api/current/bpy.types.BoneCollection.html
---

# Organiza huesos con bone collections; bone layers y bone groups no existen

## Norma
Agrupa huesos con `armature.collections` (`new`, `assign`, `unassign`, `is_visible`) y asigna
explícitamente cada hueso que crees; no uses `Armature.layers`, `Bone.layers` ni bone groups.

## Motivo
Blender 4.0 sustituyó armature layers y bone groups por bone collections y **eliminó** las
propiedades y métodos antiguos, así que cualquier script que lea `armature.layers` falla igual en 4.5
y en 5.2. Además, desde 4.0 `edit_bones.new()` **no** añade el hueso a ninguna colección: un rig
construido por script queda con huesos sin colección, invisibles en la interfaz aunque existan en los
datos. Las colecciones son jerárquicas (`parent`, `children`, `bones_recursive`) y la visibilidad
efectiva depende de los ancestros (`is_visible_effectively`).

## Procedimiento
```python
import bpy

arm = bpy.data.objects["BKB_Arm"].data

def bkb_collection(arm, name, parent=None):
    return arm.collections.get(name) or arm.collections.new(name, parent=parent)

deform = bkb_collection(arm, "BKB_Deform")
controls = bkb_collection(arm, "BKB_Controls")

for bone in arm.bones:
    target = deform if bone.use_deform else controls
    assert target.assign(bone), f"could not assign {bone.name}"

deform.is_visible = True
controls.is_visible = True
arm.collections.active = controls
```

## Verificación
```python
assert not hasattr(arm, "layers"), "unexpected legacy Armature.layers"
assert {"BKB_Deform", "BKB_Controls"} <= {c.name for c in arm.collections}
orphans = [b.name for b in arm.bones if len(b.collections) == 0]
assert not orphans, f"bones with no collection: {orphans}"
assert all(c.is_visible_effectively for c in arm.collections if c.name.startswith("BKB_"))
```
