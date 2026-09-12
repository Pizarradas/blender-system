---
id: BKB-ANM-L2-004
title: Inserta keyframes con frame, data_path y array_index explícitos
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.bpy_struct.keyframe_insert", "bpy.types.FCurveKeyframePoints"]
requires: [BKB-ANM-L2-002, INV-08]
conflicts_with: []
superseded_by: ""
tags: ["keyframe", "data_path", "array_index", "determinism"]
verification: [V-ANIM]
sources:
  - https://docs.blender.org/api/current/bpy.types.bpy_struct.html
  - https://docs.blender.org/api/current/bpy.types.FCurveKeyframePoints.html
---

# Inserta keyframes con `frame`, `data_path` y `array_index` explícitos

## Norma
Llama a `keyframe_insert(data_path, index=<n>, frame=<f>)` con `frame` e `index` siempre explícitos, y
usa el `data_path` relativo al datablock sobre el que invocas el método.

## Motivo
`frame=None` es el default y significa "usa `scene.frame_current`": el resultado depende del estado
global de la escena, lo que rompe `INV-08`. `index=-1` es el default y keyea **todos** los componentes
de una propiedad vectorial, creando curvas que nadie pidió. Y el `data_path` es relativo al struct
que recibe la llamada: `obj.keyframe_insert("location")` es correcto, mientras que un path absoluto
desde `bpy.data` no resuelve.

Para huesos, el path desde el objeto armature es `pose.bones["Name"].location`; desde el propio
`PoseBone` es `location`. Ambos son válidos, pero solo el segundo es local al struct que recibe la
llamada.

## Procedimiento
```python
import bpy

obj = bpy.data.objects["BKB_Cube"]
for frame, z in ((1, 0.0), (24, 3.0), (48, 0.0)):
    obj.location.z = z
    obj.keyframe_insert("location", index=2, frame=frame, group="Object Transform")

pb = bpy.data.objects["BKB_Arm"].pose.bones["Upper"]
pb.rotation_mode = 'QUATERNION'
for frame, w in ((1, 1.0), (24, 0.7)):
    pb.rotation_quaternion[0] = w
    pb.keyframe_insert("rotation_quaternion", index=0, frame=frame)
```

## Verificación
```python
cb = bkb_channelbag(obj.animation_data.action, obj.animation_data.action_slot, ensure=False)
fc = cb.fcurves.find("location", index=2)
assert fc is not None and fc.array_index == 2, fc
frames = sorted(round(kp.co[0], 4) for kp in fc.keyframe_points)
assert frames == [1.0, 24.0, 48.0], frames
assert cb.fcurves.find("location", index=0) is None, "unexpected extra channel: index was implicit"
```
