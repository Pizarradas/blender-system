---
id: BKB-ANM-L3-014
title: Comprueba que ningún constraint pisa el canal animado antes de dar la animación por buena
pack: ANM
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.PoseBone", "bpy.types.Constraint", "bpy.types.Depsgraph"]
requires: ["BKB-ANM-L2-009", "BKB-ANM-L2-004"]
conflicts_with: []
superseded_by: ""
tags: ["evaluation-order", "constraints", "posebone", "depsgraph"]
verification: ["V-ANIM"]
sources:
  - https://docs.blender.org/api/current/bpy.types.PoseBone.html
  - https://docs.blender.org/api/current/bpy.types.Constraint.html
  - https://docs.blender.org/api/current/bpy.types.Depsgraph.html
---

# Comprueba que ningún constraint pisa el canal animado antes de dar la animación por buena

## Norma
Verifica el resultado de una animación leyendo `matrix` en la **copia evaluada del depsgraph** tras un
`frame_set`, no el valor que escribiste; si un hueso animado no cambia, inspecciona sus constraints
antes de la Action.

## Motivo
Para un `PoseBone`, el orden de evaluación es: F-Curves de la Action asignada → capas de NLA →
constraints, en el orden literal de `pose_bone.constraints` → y drivers como aristas del grafo.
Un constraint con `influence = 1.0` sobre la misma transformación **anula** el keyframe: la curva
existe, el valor se escribió, y el resultado es otro. Las tres matrices del `PoseBone` no son
equivalentes: `matrix_basis` es el canal de animación, `matrix_channel` incluye la herencia del padre
y `matrix` es el resultado final en espacio de armature. Leer `matrix` justo después de escribir
`location` devuelve el valor de la última evaluación, no el que acabas de poner.

## Procedimiento
```python
import bpy

arm_obj = bpy.data.objects["BKB_Arm"]
scene = bpy.context.scene

def bkb_sample(arm_obj, bone_name, frame):
    scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    return arm_obj.evaluated_get(dg).pose.bones[bone_name].matrix.copy()

# Constraints activos que gobiernan 'location' | 'rotation' | 'scale'
CHANNEL_FAMILIES = {
    'location': {'COPY_LOCATION', 'LIMIT_LOCATION', 'IK', 'CHILD_OF', 'COPY_TRANSFORMS'},
    'rotation': {'COPY_ROTATION', 'LIMIT_ROTATION', 'IK', 'CHILD_OF', 'COPY_TRANSFORMS'},
    'scale':    {'COPY_SCALE', 'LIMIT_SCALE', 'CHILD_OF', 'COPY_TRANSFORMS'},
}

def bkb_overriding_constraints(pb, channel):
    families = CHANNEL_FAMILIES[channel]
    return [c for c in pb.constraints
            if c.type in families and not c.mute and c.enabled and c.influence > 0.0]
```

## Verificación
```python
pb = arm_obj.pose.bones["Upper"]
a = bkb_sample(arm_obj, "Upper", scene.frame_start)
b = bkb_sample(arm_obj, "Upper", scene.frame_end)
moved = ((a.translation - b.translation).length > 1e-5
         or a.to_quaternion().rotation_difference(b.to_quaternion()).angle > 1e-5)

if not moved:
    blockers = (bkb_overriding_constraints(pb, 'location')
                + bkb_overriding_constraints(pb, 'rotation'))
    assert not blockers, \
        f"bone did not move; constraints overriding the channel: {[c.name for c in blockers]}"
    raise AssertionError("bone did not move and no constraint explains it: check action/slot")
```
