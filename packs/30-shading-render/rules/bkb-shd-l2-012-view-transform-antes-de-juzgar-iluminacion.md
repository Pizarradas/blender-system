---
id: BKB-SHD-L2-012
title: Lee view transform, look y exposure antes de juzgar o corregir la iluminación
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["ColorManagedViewSettings.view_transform", "ColorManagedViewSettings.exposure", "ColorManagedViewSettings.look"]
requires: []
conflicts_with: []
superseded_by: ""
tags: ["color-management", "lighting", "view-transform", "exposure"]
verification: ["V-RENDER"]
sources:
  - https://docs.blender.org/api/current/bpy.types.ColorManagedViewSettings.html
  - https://docs.blender.org/manual/en/latest/render/color_management.html
  - https://developer.blender.org/docs/release_notes/5.0/color_management/
---

# Lee view transform, look y exposure antes de juzgar o corregir la iluminación

## Norma
Antes de modificar potencias de luz porque "la imagen sale oscura o quemada", registra
`scene.view_settings.view_transform`, `look` y `exposure`; si hay que fijar un view transform,
selecciónalo del enum introspeccionado.

## Motivo
La imagen final es el resultado de aplicar el view transform a los valores lineales de escena. AgX,
Filmic, Standard y Khronos PBR Neutral producen imágenes muy distintas del **mismo** render: Standard
quema altas luces que AgX comprime, y un `exposure` heredado de otra escena desplaza la imagen entera
en pasos de luz (2^exposure). Corregir eso subiendo o bajando la energía de las luces destruye las
proporciones físicas de la iluminación y el problema reaparece en cuanto se cambia la vista. Además el
enum de `view_transform` lo aporta la configuración OCIO —la API solo documenta `'NONE'`— y 5.0 añadió
vistas ACES y AgX HDR, así que los identificadores disponibles varían por instalación.

## Procedimiento
```python
import bpy

scene = bpy.context.scene
vs = scene.view_settings

state = {"view_transform": vs.view_transform, "look": vs.look, "exposure": vs.exposure,
         "gamma": vs.gamma, "display": scene.display_settings.display_device}
print(state)                                    # traza obligatoria (INV-13)

available = [i.identifier for i in vs.bl_rna.properties["view_transform"].enum_items]
for candidate in ("AgX", "Filmic", "Standard"):
    if candidate in available:
        vs.view_transform = candidate
        break
vs.exposure = 0.0                               # parte de cero antes de tocar luces
vs.gamma = 1.0
```

## Verificación
```python
available = [i.identifier for i in vs.bl_rna.properties["view_transform"].enum_items]
assert vs.view_transform in available
assert abs(vs.exposure) < 1e-6 and abs(vs.gamma - 1.0) < 1e-6
assert state["view_transform"] is not None      # el estado previo quedó registrado
```
