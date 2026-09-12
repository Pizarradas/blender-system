---
id: RCP-SHD-003
kind: recipe
title: Cámara con encuadre estable, DOF enfocado a un objeto y resolución declarada
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
inputs: ["target: Object", "lens_mm: float", "fstop: float", "resolution: (int, int)"]
outputs: ["Object 'BKB_Cam' enlazado a scene.camera", "DOF enfocado a target"]
idempotent: true
destructive: false
cost: low
requires: ["BKB-SHD-L2-009"]
tags: ["camera", "dof", "framing", "resolution"]
verification: ["V-RENDER"]
sources:
  - https://docs.blender.org/api/current/bpy.types.Camera.html
  - https://docs.blender.org/api/current/bpy.types.CameraDOFSettings.html
  - https://docs.blender.org/api/current/bpy.types.RenderSettings.html
---

# Cámara con encuadre estable, DOF enfocado a un objeto y resolución declarada

## Objetivo
Dejar la escena lista para renderizar con una cámara cuyo encuadre no dependa de la orientación de la
resolución y cuyo foco siga a un objeto.

## Criterio de aceptación
- `scene.camera` apunta al objeto creado y `sensor_fit == 'HORIZONTAL'`.
- `camera.dof.focus_object is target` y `use_dof` es `True`.
- `resolution_percentage == 100` y la resolución es la pedida.
- Segunda ejecución: no se crean cámara ni data-block adicionales.

## Precondiciones
- `target` existe en la escena.
- Escena en unidades métricas coherentes (INV-07): `lens_mm` y distancias en la misma escala.

## Procedimiento
```python
import bpy
from mathutils import Vector

def setup_camera(target, lens_mm=50.0, fstop=2.8, resolution=(1920, 1080), distance=None):
    # 1. PROBE
    scene = bpy.context.scene
    assert target and target.name in scene.objects, "target no está en la escena"
    prev = {"camera": scene.camera.name if scene.camera else None,
            "res": (scene.render.resolution_x, scene.render.resolution_y,
                    scene.render.resolution_percentage)}

    # 2. ACT
    data = bpy.data.cameras.get("BKB_Cam") or bpy.data.cameras.new("BKB_Cam")
    data.type = "PERSP"
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = 36.0
    data.lens = lens_mm
    data.clip_start = 0.01
    data.dof.use_dof = True
    data.dof.focus_object = target          # con focus_object, focus_distance se ignora
    data.dof.aperture_fstop = fstop

    cam = next((o for o in bpy.data.objects if o.data is data), None)
    if cam is None:
        cam = bpy.data.objects.new("BKB_Cam", data)
        scene.collection.objects.link(cam)

    # encuadre simple: retroceder según el tamaño del objetivo
    size = max(target.dimensions) or 1.0
    d = distance if distance is not None else size * 3.0
    cam.location = target.matrix_world.translation + Vector((d * 0.7, -d * 0.7, d * 0.5))
    direction = target.matrix_world.translation - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    data.clip_end = max(100.0, d * 10.0)

    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100

    # 3. VERIFY
    assert scene.camera is cam
    assert data.dof.focus_object is target and data.dof.use_dof
    assert data.clip_end > d
    return cam, prev

cam, prev = setup_camera(bpy.context.object, lens_mm=85.0, fstop=2.0)
print(prev)
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Cámara activa | V-RENDER | `scene.camera is cam` |
| Encuadre estable | V-RENDER | `sensor_fit == 'HORIZONTAL'` |
| Foco | V-RENDER | `dof.focus_object is target` |
| Resolución | V-RENDER | `(resolution_x, resolution_y, 100)` |
| Objetivo dentro del clip | V-RENDER | `clip_start < distancia < clip_end` |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| "Cannot render, no camera" | `scene.camera` sin asignar | asignarlo explícitamente |
| Encuadre cambia al girar la resolución | `sensor_fit='AUTO'` | fijar `'HORIZONTAL'` |
| DOF sin efecto | `use_dof` desactivado o f-stop alto | activar y bajar `aperture_fstop` |
| `focus_distance` ignorado | `focus_object` asignado | poner `focus_object = None` |
| Objeto lejano desaparece | `clip_end` corto | ampliar `clip_end` |

## Reversión
```python
scene = bpy.context.scene
scene.camera = bpy.data.objects.get(prev["camera"]) if prev["camera"] else None
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = prev["res"]
```
