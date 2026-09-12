---
id: BKB-ANM-L2-006
title: Usa edit_bones solo en Edit Mode y pose.bones solo fuera de él
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.Armature.edit_bones", "bpy.types.EditBone", "bpy.types.PoseBone", "bpy.types.Bone"]
requires: [BKB-ANM-L1-001, INV-12]
conflicts_with: []
superseded_by: ""
tags: ["armature", "editbone", "posebone", "mode", "context"]
verification: [V-ANIM]
sources:
  - https://docs.blender.org/api/current/bpy.types.Armature.html
  - https://docs.blender.org/api/current/bpy.types.EditBone.html
  - https://docs.blender.org/api/current/bpy.types.PoseBone.html
  - https://docs.blender.org/api/current/bpy.types.Bone.html
---

# Usa `edit_bones` solo en Edit Mode y `pose.bones` solo fuera de él

## Norma
Crea y edita topología de huesos (`head`, `tail`, `roll`, `parent`, `use_connect`, `use_deform`) con
`armature.edit_bones` dentro de un bloque de Edit Mode con `temp_override`; lee o anima transformación
con `armature_object.pose.bones` en Object o Pose Mode. Restaura el modo al salir.

## Motivo
Un armature expone el mismo hueso a través de tres tipos distintos y no intercambiables:
`EditBone` (topología, solo válido en Edit Mode), `Bone` (rest pose, en `armature.bones`) y `PoseBone`
(transformación evaluada, en `object.pose.bones`). Las referencias a `EditBone` se **invalidan** al
salir de Edit Mode; guardarlas y usarlas después es acceso a memoria liberada. A la inversa,
`armature.edit_bones` está vacío fuera de Edit Mode, así que un bucle de creación de huesos sin
cambio de modo no crea nada y no lanza error.

`Armature.is_editmode` es la lectura fiable del estado; `bpy.ops.object.mode_set` requiere objeto
activo, de ahí el `temp_override` (`INV-02`, `INV-12`).

## Procedimiento
```python
import bpy

arm_obj = bpy.data.objects["BKB_Arm"]
arm = arm_obj.data

try:
    with bpy.context.temp_override(object=arm_obj, active_object=arm_obj,
                                   selected_objects=[arm_obj]):
        bpy.ops.object.mode_set(mode='EDIT')
        eb = arm.edit_bones
        bone = eb.get("Upper") or eb.new("Upper")
        bone.head, bone.tail, bone.roll = (0, 0, 1), (0, 0, 2), 0.0
        bone.use_deform = True
        names = [b.name for b in eb]        # copiar NOMBRES, nunca referencias
finally:
    with bpy.context.temp_override(object=arm_obj, active_object=arm_obj,
                                   selected_objects=[arm_obj]):
        bpy.ops.object.mode_set(mode='OBJECT')

pb = arm_obj.pose.bones[names[-1]]          # ahora sí: PoseBone
pb.rotation_mode = 'QUATERNION'
```

## Verificación
```python
assert arm.is_editmode is False, "left in Edit Mode: context not restored"
assert set(names) <= set(arm.bones.keys()), (names, list(arm.bones.keys()))
assert all(n in arm_obj.pose.bones for n in names)
assert len(arm.edit_bones) == 0, "edit_bones should be empty outside Edit Mode"
```
