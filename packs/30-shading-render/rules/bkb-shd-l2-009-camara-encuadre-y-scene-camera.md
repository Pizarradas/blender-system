---
id: BKB-SHD-L2-009
title: Fija sensor_fit y scene.camera antes de dar un encuadre por válido
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["Camera.lens", "Camera.angle", "Camera.sensor_fit", "Scene.camera", "CameraDOFSettings"]
requires: []
conflicts_with: []
superseded_by: ""
tags: ["camera", "framing", "dof", "resolution"]
verification: ["V-RENDER"]
sources:
  - https://docs.blender.org/api/current/bpy.types.Camera.html
  - https://docs.blender.org/api/current/bpy.types.CameraDOFSettings.html
  - https://docs.blender.org/api/current/bpy.types.RenderSettings.html
---

# Fija sensor_fit y scene.camera antes de dar un encuadre por válido

## Norma
Establece `sensor_fit` explícitamente (`'HORIZONTAL'` salvo motivo en contra), escribe la focal en
`lens` o en `angle` sabiendo que son la misma magnitud acoplada, y asigna `scene.camera` al objeto de
cámara que se va a renderizar.

## Motivo
Con `sensor_fit = 'AUTO'` el campo de visión se aplica al lado mayor de la resolución, de modo que
cambiar de 1920×1080 a 1080×1920 reencuadra el plano sin haber tocado la cámara. `lens` (mm) y `angle`
(radianes) están acopladas: escribir una recalcula la otra, y `lens_unit` solo decide qué se edita en
la interfaz, no el resultado. Por último, el render usa `scene.camera`, no el objeto seleccionado ni el
último creado: sin asignarlo, `bpy.ops.render.render` falla o renderiza desde otra cámara. En DOF, si
`focus_object` está asignado, `focus_distance` se ignora.

## Procedimiento
```python
import bpy

scene = bpy.context.scene
cam_data = bpy.data.cameras.get("BKB_Cam") or bpy.data.cameras.new("BKB_Cam")
cam_data.type = "PERSP"
cam_data.sensor_fit = "HORIZONTAL"
cam_data.sensor_width = 36.0
cam_data.lens = 50.0
cam_data.clip_start, cam_data.clip_end = 0.1, 500.0
cam_data.dof.use_dof = True
cam_data.dof.focus_object = target          # ignora focus_distance
cam_data.dof.aperture_fstop = 2.8

cam = next((o for o in bpy.data.objects if o.data is cam_data), None)
if cam is None:
    cam = bpy.data.objects.new("BKB_Cam", cam_data)
    scene.collection.objects.link(cam)
scene.camera = cam
```

## Verificación
```python
assert scene.camera is cam and cam.type == "CAMERA"
assert cam.data.sensor_fit == "HORIZONTAL"
assert abs(cam.data.lens - 50.0) < 1e-6
assert cam.data.clip_end > cam.data.clip_start
assert cam.data.dof.use_dof and cam.data.dof.focus_object is target
```
