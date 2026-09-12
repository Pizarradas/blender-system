---
id: BKB-ANM-L2-005
title: Fija rotation_mode antes de keyframear cualquier rotación
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.Object.rotation_mode", "bpy.types.PoseBone.rotation_mode"]
requires: ["BKB-ANM-L2-004"]
conflicts_with: []
superseded_by: ""
tags: ["rotation", "rotation_mode", "quaternion", "euler"]
verification: ["V-ANIM"]
sources:
  - https://docs.blender.org/api/current/bpy.types.PoseBone.html
  - https://docs.blender.org/api/current/bpy.types.Object.html
---

# Fija `rotation_mode` antes de keyframear cualquier rotación

## Norma
Establece `rotation_mode` en el objeto o `PoseBone` **antes** de escribir o keyframear rotación, y
keyframea el `data_path` que corresponde a ese modo: `rotation_quaternion` para `'QUATERNION'`,
`rotation_euler` para los modos `'XYZ'`…`'ZYX'`, `rotation_axis_angle` para `'AXIS_ANGLE'`.

## Motivo
Los tres canales de rotación coexisten como propiedades independientes. Blender solo evalúa el que
corresponde a `rotation_mode`; los otros conservan sus valores y son inertes. Keyframear
`rotation_euler` en un hueso cuyo `rotation_mode` es `'QUATERNION'` crea curvas perfectamente válidas
que no producen ninguna rotación: fallo silencioso. Cambiar `rotation_mode` después de keyframear
tampoco convierte las curvas: deja la animación apuntando al canal equivocado.

Los `PoseBone` usan `'QUATERNION'` por defecto y los `Object` usan `'XYZ'`: la diferencia es la causa
habitual del error al escribir código que trata a los dos por igual.

## Procedimiento
```python
import bpy

ROT_PATH = {
    'QUATERNION': ("rotation_quaternion", 4),
    'AXIS_ANGLE': ("rotation_axis_angle", 4),
}

def bkb_rotation_channel(owner):
    return ROT_PATH.get(owner.rotation_mode, ("rotation_euler", 3))

arm_obj = bpy.data.objects["BKB_Arm"]
pb = arm_obj.pose.bones["Upper"]
pb.rotation_mode = 'QUATERNION'          # decidir ANTES de animar
path, count = bkb_rotation_channel(pb)
for frame in (1, 24):
    for i in range(count):
        pb.keyframe_insert(path, index=i, frame=frame)
```

## Verificación
```python
path, count = bkb_rotation_channel(pb)
ad = arm_obj.animation_data
cb = bkb_channelbag(ad.action, ad.action_slot, ensure=False)
prefix = f'pose.bones["{pb.name}"].'
paths = {fc.data_path for fc in cb.fcurves if fc.data_path.startswith(prefix)}
assert prefix + path in paths, (paths, path)
dead = {prefix + "rotation_quaternion", prefix + "rotation_axis_angle", prefix + "rotation_euler"}
dead.discard(prefix + path)
assert not (paths & dead), f"keyframes on inactive rotation channels: {paths & dead}"
```
