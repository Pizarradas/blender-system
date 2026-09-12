---
id: RCP-SHD-004
kind: recipe
title: Render de un fotograma a disco con verificación de archivo, agnóstico de motor
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
inputs: ["engine_family: 'EEVEE'|'CYCLES'", "filepath: str", "samples: int", "percentage: int"]
outputs: ["archivo de imagen en disco", "dict de estado de render para el REPORT"]
idempotent: true
destructive: false
cost: medium
requires: ["BKB-SHD-L1-001", "BKB-SHD-L2-009", "BKB-SHD-L2-010", "BKB-SHD-L2-011"]
tags: ["render", "output", "verification", "engine"]
verification: ["V-RENDER"]
sources:
  - https://docs.blender.org/api/current/bpy.ops.render.html
  - https://docs.blender.org/api/current/bpy.types.RenderSettings.html
  - https://docs.blender.org/api/current/bpy.types.ImageFormatSettings.html
  - https://developer.blender.org/docs/release_notes/5.0/eevee/
---

# Render de un fotograma a disco con verificación de archivo, agnóstico de motor

## Objetivo
Producir un PNG de 16 bits de la cámara activa con el motor pedido, dejando constancia del estado que
determinó la imagen y comprobando que el archivo existe.

## Criterio de aceptación
- El archivo existe, pesa más de 0 bytes y su extensión coincide con `file_extension`.
- `scene.render.engine` es el identificador realmente registrado para la familia pedida.
- `resolution_percentage` es el declarado (100 en final).
- El dict de estado incluye motor, muestras, resolución, view transform y ruta.

## Precondiciones
- `scene.camera` asignado (RCP-SHD-003).
- Directorio de salida escribible dentro del proyecto (GOV-005 §4).
- Presupuesto de muestras dentro de umbral: aviso a 128, bloqueo a 4096 en pruebas.

## Procedimiento
```python
import bpy, os

def render_still(engine_family="CYCLES", filepath="//render/BKB_still",
                 samples=64, percentage=100):
    # 1. PROBE
    scene = bpy.context.scene
    assert scene.camera, "sin scene.camera no hay render"
    ids = [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]
    order = {"EEVEE": ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"), "CYCLES": ("CYCLES",)}[engine_family]
    engine = next((e for e in order if e in ids), None)
    assert engine, f"{engine_family} no registrado; disponibles: {ids}"
    assert samples <= 128, f"{samples} muestras: declara el coste (GOV-005) antes de continuar"
    prev = {"engine": scene.render.engine, "filepath": scene.render.filepath,
            "percentage": scene.render.resolution_percentage}

    # 2. ACT
    scene.render.engine = engine
    if engine == "CYCLES":
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = True
    else:
        scene.eevee.taa_render_samples = samples
    scene.render.resolution_percentage = percentage

    im = scene.render.image_settings
    if hasattr(im, "media_type"):
        im.media_type = "IMAGE"                    # 5.0+: antes de file_format
    im.file_format = "PNG"
    im.color_mode = "RGBA"
    im.color_depth = "16"

    scene.render.filepath = filepath
    scene.render.use_file_extension = True
    out = bpy.path.abspath(filepath) + scene.render.file_extension
    os.makedirs(os.path.dirname(out), exist_ok=True)
    before = os.path.getmtime(out) if os.path.isfile(out) else None

    bpy.ops.render.render(write_still=True)        # excepción declarada a INV-02

    # 3. VERIFY
    assert os.path.isfile(out), f"no se escribió {out}"
    assert os.path.getsize(out) > 0
    if before is not None:
        assert os.path.getmtime(out) > before
    state = {"blender": bpy.app.version_string, "engine": engine, "samples": samples,
             "resolution": [scene.render.resolution_x, scene.render.resolution_y, percentage],
             "view_transform": scene.view_settings.view_transform,
             "exposure": scene.view_settings.exposure, "file": out,
             "bytes": os.path.getsize(out)}
    return state, prev

state, prev = render_still("CYCLES", "//render/BKB_look_dev", samples=64)
print(state)
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Motor efectivo | V-RENDER | `scene.render.engine` entre los identificadores del enum |
| Archivo escrito | V-RENDER | `os.path.isfile(out)` y tamaño > 0 |
| Extensión coherente | V-RENDER | `out.endswith(scene.render.file_extension)` |
| Resolución final | V-RENDER | `resolution_percentage == percentage` |
| Trazabilidad | INV-13 | `state` en el REPORT |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| Operador OK y ningún archivo | falta `write_still=True` | pasarlo (BKB-SHD-L2-011) |
| `TypeError` al asignar el motor | identificador de otra rama | resolver por enum (BKB-SHD-L1-001) |
| Imagen a la mitad | `resolution_percentage` heredado | fijarlo explícitamente |
| PNG sin alfa | `color_mode='RGB'` | poner `'RGBA'` |
| Render eterno | muestras o resolución sin presupuestar | aplicar umbrales de GOV-005 |
| EEVEE falla sin display | rasterizador dependiente de GPU/entorno | usar Cycles en headless o verificar la máquina |

## Reversión
```python
scene.render.engine = prev["engine"]
scene.render.filepath = prev["filepath"]
scene.render.resolution_percentage = prev["percentage"]
```
