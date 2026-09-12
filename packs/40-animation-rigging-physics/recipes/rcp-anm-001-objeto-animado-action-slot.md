---
id: RCP-ANM-001
kind: recipe
title: Objeto animado con Action y slot correctos y keyframes en frames exactos
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
inputs: ["object_name: str", "keys: list[tuple[int, float]]", "data_path: str", "array_index: int"]
outputs: ["bpy.types.Action", "bpy.types.ActionSlot", "bpy.types.FCurve"]
idempotent: true
destructive: false
cost: low
requires: ["BKB-ANM-L1-001", "BKB-ANM-L2-002", "BKB-ANM-L2-003", "BKB-ANM-L2-004"]
tags: ["action", "slot", "keyframe", "fcurve"]
verification: ["V-ANIM"]
sources:
  - https://developer.blender.org/docs/release_notes/4.4/python_api/
  - https://docs.blender.org/api/current/bpy.types.AnimData.html
  - https://docs.blender.org/api/current/bpy.types.ActionKeyframeStrip.html
  - https://docs.blender.org/api/current/bpy.types.FCurveKeyframePoints.html
---

# Objeto animado con Action y slot correctos y keyframes en frames exactos

## Objetivo
Animar una propiedad de un objeto con una Action reutilizable, con el `action_slot` asignado y las
claves exactamente en los frames pedidos.

## Criterio de aceptación
- `obj.animation_data.action` es la Action creada y `obj.animation_data.action_slot is not None`.
- Existe una F-Curve para el `data_path` y `array_index` pedidos, y solo para ese `array_index`.
- Los frames de las claves coinciden exactamente con los pedidos (tolerancia 1e-4).
- `scene.frame_start <= min(frames)` y `max(frames) <= scene.frame_end`.
- Ejecutar la receta dos veces no duplica curvas ni claves.

## Precondiciones
- Blender >= 4.5 (comprobado en PROBE).
- El objeto existe y su nombre empieza por `BKB_` o es un objeto proporcionado por el usuario.
- Object Mode; no se requiere selección porque no se usan operadores.

## Procedimiento
```python
import bpy

OBJECT_NAME = "BKB_Cube"
DATA_PATH, ARRAY_INDEX = "location", 2
KEYS = ((1, 0.0), (24, 3.0), (48, 0.0))
ACTION_NAME = "BKB_Action_Bounce"

# 1. PROBE — lectura, sin mutación
assert bpy.app.version >= (4, 5, 0), bpy.app.version
scene = bpy.context.scene
obj = bpy.data.objects.get(OBJECT_NAME)
if obj is None:
    raise LookupError(f"expected object {OBJECT_NAME}")
frames = [f for f, _ in KEYS]
print(f"PROBE object={obj.name} frames={frames} scene_range={scene.frame_start}-{scene.frame_end}")

# 2. ACT — mutación mínima, idempotente
def bkb_channelbag(action, slot, *, ensure=True):
    layer = action.layers[0] if len(action.layers) else (action.layers.new("Layer") if ensure else None)
    if layer is None:
        return None
    strip = layer.strips[0] if len(layer.strips) else (layer.strips.new(type='KEYFRAME') if ensure else None)
    if strip is None:
        return None
    return strip.channelbag(slot, ensure=ensure)

action = bpy.data.actions.get(ACTION_NAME) or bpy.data.actions.new(ACTION_NAME)
ad = obj.animation_data or obj.animation_data_create()
ad.action = action
if ad.action_slot is None:
    suitable = list(ad.action_suitable_slots)
    ad.action_slot = suitable[0] if suitable else action.slots.new('OBJECT', obj.name)

cb = bkb_channelbag(action, ad.action_slot)
fc = cb.fcurves.find(DATA_PATH, index=ARRAY_INDEX)
if fc is None:
    try:
        fc = cb.fcurves.new(DATA_PATH, index=ARRAY_INDEX, group_name="Object Transform")
    except TypeError:                                    # 4.5
        fc = cb.fcurves.new(DATA_PATH, index=ARRAY_INDEX, action_group="Object Transform")

for frame, value in KEYS:
    fc.keyframe_points.insert(frame, value, options={'REPLACE', 'FAST'})
fc.keyframe_points.sort()
fc.keyframe_points.deduplicate()
fc.keyframe_points.handles_recalc()
fc.update()

scene.frame_start = min(scene.frame_start, min(frames))
scene.frame_end = max(scene.frame_end, max(frames))

# 3. VERIFY
assert ad.action is action and ad.action_slot is not None
got = sorted(round(kp.co[0], 4) for kp in fc.keyframe_points)
assert got == sorted(float(f) for f in frames), (got, frames)
assert cb.fcurves.find(DATA_PATH, index=0) is None or ARRAY_INDEX == 0
print(f"REPORT action={action.name} slot={ad.action_slot.identifier} keys={got}")
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| `animation_data.action_slot is not None` | V-ANIM | `True` |
| Channelbag del slot asignado existe | V-ANIM | no `None` |
| Frames de las claves | V-ANIM | iguales a `KEYS`, tolerancia 1e-4 |
| Canales creados | V-ANIM | solo `ARRAY_INDEX` |
| Rango de escena | V-ANIM | cubre `[min, max]` de frames |
| Segunda ejecución | INV-09 | mismo número de curvas y claves |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| El objeto no se mueve pese a tener Action | `action_slot` en `None` | asignar `action_suitable_slots[0]` o `slots.new('OBJECT', name)` |
| `AttributeError: 'Action' object has no attribute 'fcurves'` | rama legacy en 5.x | usar el channelbag (`BKB-ANM-L2-003`) |
| `TypeError: 'group_name' is an invalid keyword argument` | Blender 4.5 usa `action_group` | el `try/except TypeError` de la receta |
| Aparecen curvas en X e Y sin pedirlas | `index=-1` implícito | pasar `index=` explícito |

## Reversión
```python
ad = obj.animation_data
if ad:
    ad.action_slot = None
    ad.action = None
    obj.animation_data_clear()
if ACTION_NAME in bpy.data.actions and bpy.data.actions[ACTION_NAME].users == 0:
    bpy.data.actions.remove(bpy.data.actions[ACTION_NAME])
```
