---
id: BKB-ANM-L1-001
title: Resuelve la rama de la API de Action antes de tocar animación
pack: ANM
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.Action", "bpy.app.version"]
requires: [INV-01]
conflicts_with: []
superseded_by: ""
tags: ["action", "version", "compatibility"]
verification: [V-ANIM]
sources:
  - https://developer.blender.org/docs/release_notes/5.0/python_api/
  - https://developer.blender.org/docs/release_notes/4.4/python_api/
  - https://docs.blender.org/api/current/bpy.types.Action.html
---

# Resuelve la rama de la API de Action antes de tocar animación

## Norma
Antes de leer o escribir cualquier F-Curve, lee `bpy.app.version` y decide si operas en la rama
**legacy** (`Action.fcurves`, hasta 4.5) o en la rama **slotted** (`Action.layers` →
`strips` → `channelbags` → `fcurves`, obligatoria desde 5.0).

## Motivo
`Action.fcurves`, `Action.groups` y `Action.id_root` fueron **eliminados** en Blender 5.0, y desde
4.4 las Actions se convierten automáticamente a layered actions. Un script escrito para 4.5 no
levanta siempre `AttributeError` en 5.2: en algunos caminos simplemente no encuentra curvas y no
anima nada, que es un fallo silencioso. La rama no se puede inferir del contenido de la Action porque
`is_action_legacy` solo devuelve `True` en Actions vacías.

## Procedimiento
```python
import bpy

VERSION = bpy.app.version
SLOTTED = VERSION >= (4, 4, 0)        # slots y layers disponibles
LEGACY_FCURVES = VERSION < (5, 0, 0)  # Action.fcurves aún existe

print(f"BLENDER {bpy.app.version_string} slotted={SLOTTED} legacy_fcurves={LEGACY_FCURVES}")
if VERSION < (4, 5, 0):
    raise RuntimeError(f"unsupported Blender version {bpy.app.version_string}, need >= 4.5")


def bkb_channelbag(action, slot, *, ensure=True):
    layer = action.layers[0] if len(action.layers) else (action.layers.new("Layer") if ensure else None)
    if layer is None:
        return None
    strip = layer.strips[0] if len(layer.strips) else (layer.strips.new(type='KEYFRAME') if ensure else None)
    if strip is None:
        return None
    return strip.channelbag(slot, ensure=ensure)
```

## Verificación
```python
assert bpy.app.version >= (4, 5, 0), bpy.app.version
action = bpy.data.actions.new("BKB_Probe")
assert hasattr(action, "layers") and hasattr(action, "slots"), "no slotted API: refuse to continue"
if bpy.app.version >= (5, 0, 0):
    assert not hasattr(action, "fcurves"), "unexpected legacy Action.fcurves on 5.x"
bpy.data.actions.remove(action)
```
