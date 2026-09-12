---
id: BKB-ANM-L2-003
title: Accede a las F-Curves por channelbag del slot, nunca por Action.fcurves en 5.x
pack: ANM
level: L2
authority: normative
version_min: "4.4"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.ActionChannelbag", "bpy.types.ActionChannelbagFCurves", "bpy.types.ActionKeyframeStrip"]
requires: ["BKB-ANM-L1-001", "BKB-ANM-L2-002"]
conflicts_with: []
superseded_by: ""
tags: ["fcurve", "channelbag", "action", "breaking-change"]
verification: ["V-ANIM"]
sources:
  - https://developer.blender.org/docs/release_notes/5.0/python_api/
  - https://docs.blender.org/api/current/bpy.types.ActionKeyframeStrip.html
  - https://docs.blender.org/api/current/bpy.types.ActionChannelbagFCurves.html
  - https://docs.blender.org/api/current/bpy_extras.anim_utils.html
---

# Accede a las F-Curves por channelbag del slot, nunca por `Action.fcurves` en 5.x

## Norma
Obtén las F-Curves recorriendo `action.layers` → `layer.strips` → `strip.channelbag(slot)` →
`channelbag.fcurves`; no uses `Action.fcurves`, `Action.groups` ni `Action.id_root`.

## Motivo
El API legacy de Action se eliminó en 5.0. Las curvas viven ahora en un `ActionChannelbag` **por
slot**, dentro de un `ActionKeyframeStrip` de una `ActionLayer`. `Action.fcurves` en 4.5 solo veía
las curvas del primer slot, así que incluso donde existe da resultados incompletos en Actions
multi-slot. `ActionChannelbagFCurves.new()` renombró su argumento `action_group` a `group_name` en
5.0, lo que rompe llamadas con keyword.

## Procedimiento
```python
import bpy

def bkb_channelbag(action, slot, *, ensure=True):
    layer = action.layers[0] if len(action.layers) else (action.layers.new("Layer") if ensure else None)
    if layer is None:
        return None
    strip = layer.strips[0] if len(layer.strips) else (layer.strips.new(type='KEYFRAME') if ensure else None)
    if strip is None:
        return None
    return strip.channelbag(slot, ensure=ensure)


def bkb_fcurve(action, slot, data_path, index=0, group_name=""):
    cb = bkb_channelbag(action, slot)
    fc = cb.fcurves.find(data_path, index=index)
    if fc is not None:
        return fc
    try:
        return cb.fcurves.new(data_path, index=index, group_name=group_name)    # 5.0+
    except TypeError:
        return cb.fcurves.new(data_path, index=index, action_group=group_name)  # 4.5


def bkb_iter_fcurves(action):
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    yield cb.slot, fc
```

## Verificación
```python
ad = obj.animation_data
cb = bkb_channelbag(ad.action, ad.action_slot, ensure=False)
assert cb is not None, "no channelbag for the assigned slot"
assert cb.slot is ad.action_slot, (cb.slot, ad.action_slot)
assert cb.fcurves.find("location", index=2) is not None, "missing F-Curve location[2]"
if bpy.app.version >= (5, 0, 0):
    assert not hasattr(ad.action, "fcurves"), "legacy API must not be used on 5.x"
```
