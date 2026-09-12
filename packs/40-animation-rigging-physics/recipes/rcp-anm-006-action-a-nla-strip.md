---
id: RCP-ANM-006
kind: recipe
title: Action convertida en NLA strip con blending controlado
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
inputs: ["object_name: str", "action_name: str", "start_frame: int", "blend_type: str"]
outputs: ["bpy.types.NlaTrack", "bpy.types.NlaStrip"]
idempotent: true
destructive: false
cost: low
requires: ["BKB-ANM-L2-002"]
tags: ["nla", "strip", "blending", "slot"]
verification: ["V-ANIM"]
sources:
  - https://docs.blender.org/api/current/bpy.types.NlaTracks.html
  - https://docs.blender.org/api/current/bpy.types.NlaStrips.html
  - https://docs.blender.org/api/current/bpy.types.NlaStrip.html
  - https://developer.blender.org/docs/release_notes/4.4/python_api/
---

# Action convertida en NLA strip con blending controlado

## Objetivo
Mover una Action a un NLA strip con `blend_type`, `influence` y `extrapolation` explícitos, con el slot
del strip asignado.

## Criterio de aceptación
- Existe un `NlaTrack` con un `NlaStrip` que referencia la Action pedida.
- `strip.action_slot is not None`.
- `strip.frame_start` coincide con el frame pedido (tolerancia 1e-4).
- `blend_type`, `influence` y `extrapolation` tienen los valores pedidos, con
  `use_animated_influence == False`.
- `animation_data.use_nla == True`.

## Precondiciones
- El objeto tiene o puede tener `animation_data`.
- La Action existe y tiene al menos un slot compatible con el tipo de ID.
- No estar en tweak mode de NLA (`animation_data.use_tweak_mode == False`).

## Procedimiento
```python
import bpy

OBJECT_NAME, ACTION_NAME = "BKB_Cube", "BKB_Action_Bounce"
START, BLEND, INFLUENCE, EXTRAPOLATION = 1, 'REPLACE', 1.0, 'HOLD'
TRACK_NAME, STRIP_NAME = "BKB_Track", "BKB_Strip"

# 1. PROBE
obj = bpy.data.objects.get(OBJECT_NAME)
action = bpy.data.actions.get(ACTION_NAME)
if obj is None or action is None:
    raise LookupError(f"expected object {OBJECT_NAME} and action {ACTION_NAME}")
ad = obj.animation_data or obj.animation_data_create()
assert not ad.use_tweak_mode, "exit NLA tweak mode before touching tracks"
print(f"PROBE tracks={len(ad.nla_tracks)} action_slots={len(action.slots)}")

# 2. ACT — idempotente por nombre
track = ad.nla_tracks.get(TRACK_NAME) if hasattr(ad.nla_tracks, "get") else None
if track is None:
    track = next((t for t in ad.nla_tracks if t.name == TRACK_NAME), None)
if track is None:
    track = ad.nla_tracks.new()
    track.name = TRACK_NAME

strip = next((s for s in track.strips if s.name == STRIP_NAME), None)
if strip is None:
    strip = track.strips.new(STRIP_NAME, START, action)   # (name, start, action) posicionales
    strip.name = STRIP_NAME
strip.action = action
if strip.action_slot is None:                             # normalmente autoasigna, pero verifica
    suitable = list(strip.action_suitable_slots)
    strip.action_slot = suitable[0] if suitable else action.slots.new('OBJECT', obj.name)

strip.blend_type = BLEND
strip.use_animated_influence = False
strip.influence = INFLUENCE
strip.extrapolation = EXTRAPOLATION
strip.use_auto_blend = False
strip.blend_in = 0.0
strip.blend_out = 0.0
strip.mute = False
ad.use_nla = True

# 3. VERIFY
assert strip.action is action
assert strip.action_slot is not None, "NLA strip without slot"
assert abs(strip.frame_start - START) < 1e-4, (strip.frame_start, START)
assert strip.blend_type == BLEND and strip.extrapolation == EXTRAPOLATION
assert strip.use_animated_influence is False and abs(strip.influence - INFLUENCE) < 1e-6
assert ad.use_nla is True
print(f"REPORT track={track.name} strip={strip.name} "
      f"range={strip.frame_start}-{strip.frame_end} slot={strip.action_slot.identifier}")
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Strip referencia la Action | V-ANIM | `strip.action is action` |
| Slot del strip | V-ANIM | `is not None` |
| `frame_start` | V-ANIM | `== START`, tolerancia 1e-4 |
| `blend_type` / `extrapolation` | V-ANIM | valores pedidos |
| `use_animated_influence` | V-ANIM | `False` |
| NLA activo | V-ANIM | `ad.use_nla is True` |
| Segunda ejecución | INV-09 | un solo track y un solo strip |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| `strip.influence` no tiene efecto | `use_animated_influence = True` | ponerlo en `False` para influencia estática |
| `ad.action is None` inesperadamente | se usó `bpy.ops.nla.action_pushdown()` | guardar la referencia antes del pushdown |
| `blend_in` / `blend_out` cambian solos | `use_auto_blend = True` | desactivarlo |
| Keyframes desplazados al editar el strip | se editó en tweak mode sin convertir frames | `nla_tweak_strip_time_to_scene(frame, invert=...)` |

## Reversión
```python
track = next((t for t in ad.nla_tracks if t.name == TRACK_NAME), None)
if track:
    ad.nla_tracks.remove(track)
ad.use_nla = False
```
