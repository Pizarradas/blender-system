---
id: BKB-CORE-L2-016
title: Trabaja en metros del sistema de escena y no modifiques unit_settings sin petición explícita
pack: CORE
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.types.UnitSettings, bpy.types.Scene]
requires: []
conflicts_with: []
superseded_by: ""
tags: [units, scale, precision]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.UnitSettings.html
  - https://docs.blender.org/api/current/bpy.types.Scene.html
---

# Unidades explícitas, ajustes intactos

## Norma
Lee `scene.unit_settings.system`, `scale_length` y `length_unit` al empezar, expresa todas las medidas en
unidades de Blender convirtiendo con `scale_length`, y no escribas esos ajustes salvo petición explícita
del usuario.

## Motivo
Los valores de la API están siempre en unidades de Blender; `scale_length` es el factor de escala a
aplicar sobre ellas para obtener unidades reales y su propósito documentado incluye "evitar problemas de
precisión numérica" al modelar a escala microscópica o astronómica. Cambiar `scale_length` reinterpreta
todas las medidas del proyecto sin mover un solo vértice, y `system` puede ser `NONE`, `METRIC` o
`IMPERIAL`, con `system_rotation` en `DEGREES` o `RADIANS`. Un script que "corrige" las unidades rompe
todas las cotas del usuario.

## Procedimiento
```python
import bpy

def unit_report(scene=None):
    u = (scene or bpy.context.scene).unit_settings
    return {"system": u.system, "scale_length": u.scale_length,
            "length_unit": u.length_unit, "system_rotation": u.system_rotation}

UNITS = unit_report()

def meters_to_blender(meters):
    return meters / UNITS["scale_length"]

def blender_to_meters(value):
    return value * UNITS["scale_length"]

obj = bpy.data.objects["BKB_Plate"]
obj.location.z = meters_to_blender(0.25)     # 25 cm reales
bpy.context.view_layer.update()
```

## Verificación
```python
assert unit_report() == UNITS, "unit settings were modified by the task"
assert abs(blender_to_meters(obj.location.z) - 0.25) < 1e-6
```
