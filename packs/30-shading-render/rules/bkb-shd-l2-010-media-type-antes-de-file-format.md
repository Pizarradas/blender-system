---
id: BKB-SHD-L2-010
title: En 5.x fija media_type antes de file_format y valida color_depth
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["ImageFormatSettings.media_type", "ImageFormatSettings.file_format", "ImageFormatSettings.color_depth"]
requires: []
conflicts_with: []
superseded_by: ""
tags: ["output", "formats", "version", "exr"]
verification: ["V-RENDER"]
sources:
  - https://docs.blender.org/api/current/bpy.types.ImageFormatSettings.html
  - https://developer.blender.org/docs/release_notes/5.0/python_api/
---

# En 5.x fija media_type antes de file_format y valida color_depth

## Norma
Si `image_settings` expone `media_type` (5.0+), asígnalo primero (`'IMAGE'`,
`'MULTI_LAYER_IMAGE'` o `'VIDEO'`) y solo después `file_format`; comprueba con el enum vivo que
`color_depth` y `color_mode` son válidos para ese formato.

## Motivo
`media_type` apareció en 5.0 y filtra los items admitidos por `file_format`: asignar el formato antes
deja la configuración en un estado incoherente, o el formato se revierte al cambiar el tipo de medio.
Además `color_depth` y `color_mode` son enums cuyos items válidos dependen del formato — PNG admite 8
y 16 bits, OpenEXR 16 y 32, JPEG solo 8 y no admite alpha — y asignar un valor no admitido lanza
`TypeError` o se ignora, produciendo salidas con menos bits o sin canal alfa de los esperados.

## Procedimiento
```python
import bpy

def configure_output(scene, file_format="PNG", color_mode="RGBA",
                     color_depth="16", multilayer=False):
    im = scene.render.image_settings
    if hasattr(im, "media_type"):                     # 5.0+
        im.media_type = "MULTI_LAYER_IMAGE" if multilayer else "IMAGE"
    im.file_format = "OPEN_EXR_MULTILAYER" if multilayer else file_format

    def allowed(prop):
        return [i.identifier for i in im.bl_rna.properties[prop].enum_items]

    if color_mode in allowed("color_mode"):
        im.color_mode = color_mode
    if color_depth in allowed("color_depth"):
        im.color_depth = color_depth
    if im.file_format.startswith("OPEN_EXR"):
        im.exr_codec = "ZIP"
    return im

im = configure_output(bpy.context.scene, "PNG", "RGBA", "16")
```

## Verificación
```python
assert im.file_format == "PNG"
assert im.color_mode == "RGBA" and im.color_depth == "16"
if hasattr(im, "media_type"):
    assert im.media_type == "IMAGE"
assert bpy.context.scene.render.file_extension == ".png"
```
