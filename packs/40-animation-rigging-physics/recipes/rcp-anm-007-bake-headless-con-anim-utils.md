---
id: RCP-ANM-007
kind: recipe
title: Bake headless de pose y objeto a una Action con anim_utils.bake_action
pack: ANM
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
inputs: ["object_name: str", "frame_start: int", "frame_end: int", "do_pose: bool", "do_visual_keying: bool"]
outputs: ["bpy.types.Action horneada", "bpy.types.ActionSlot"]
idempotent: false
destructive: true
cost: medium
requires: ["BKB-ANM-L2-002", "BKB-ANM-L4-015"]
tags: ["bake", "headless", "anim_utils", "pose"]
verification: ["V-ANIM", "V-PERF"]
sources:
  - https://docs.blender.org/api/current/bpy_extras.anim_utils.html
  - https://docs.blender.org/api/current/bpy.ops.nla.html
  - https://docs.blender.org/api/current/bpy.types.Action.html
---

# Bake headless de pose y objeto a una Action con `anim_utils.bake_action`

## Objetivo
Congelar en keyframes el resultado de constraints, drivers y jerarquía de un objeto o armature, sin
depender del contexto de la interfaz.

## Criterio de aceptación
- El objeto queda con una Action nueva, con `action_slot` asignado.
- Hay keyframes en todos los frames pedidos.
- Con `do_visual_keying=True` y `do_constraint_clear=True`, la pose evaluada antes y después del bake
  coincide dentro de 1e-4.
- El rango de escena cubre el rango horneado.

## Precondiciones
- Blender >= 4.5 y `bpy_extras.anim_utils` importable (forma parte de la distribución).
- Object Mode; no se requiere ventana ni área de 3D View.
- **Destructiva**: si se pasa `do_constraint_clear=True` se eliminan los constraints. Snapshot antes.

## Procedimiento
```python
import bpy
from bpy_extras import anim_utils

OBJECT_NAME = "BKB_Arm"
FRAME_START, FRAME_END = 1, 60
DO_POSE, DO_OBJECT, VISUAL_KEYING, CLEAR_CONSTRAINTS = True, True, True, False

# 1. PROBE
scene = bpy.context.scene
obj = bpy.data.objects.get(OBJECT_NAME)
if obj is None:
    raise LookupError(f"expected object {OBJECT_NAME}")
frames = list(range(FRAME_START, FRAME_END + 1))
print(f"PLAN bake_frames={len(frames)} object={obj.name}")
if len(frames) > 500:
    raise RuntimeError("GOV-005 hard limit")

def bkb_pose_snapshot(obj, frame):
    scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    return {pb.name: pb.matrix.copy() for pb in ev.pose.bones} if obj.pose else {}

before = bkb_pose_snapshot(obj, FRAME_END)
previous_action = obj.animation_data.action if obj.animation_data else None

# 2. ACT — BakeOptions: doce booleanos POSICIONALES, en este orden exacto
options = anim_utils.BakeOptions(
    True,               # only_selected
    DO_POSE,            # do_pose
    DO_OBJECT,          # do_object
    VISUAL_KEYING,      # do_visual_keying
    CLEAR_CONSTRAINTS,  # do_constraint_clear
    False,              # do_parents_clear
    False,              # do_clean
    True,               # do_location
    True,               # do_rotation
    True,               # do_scale
    False,              # do_bbone
    False,              # do_custom_props
)
baked = anim_utils.bake_action(obj, action=None, frames=frames, bake_options=options)

ad = obj.animation_data or obj.animation_data_create()
if ad.action is not baked:
    ad.action = baked
if ad.action_slot is None:
    suitable = list(ad.action_suitable_slots)
    id_type = 'OBJECT'
    ad.action_slot = suitable[0] if suitable else baked.slots.new(id_type, obj.name)
scene.frame_start = min(scene.frame_start, FRAME_START)
scene.frame_end = max(scene.frame_end, FRAME_END)

# 3. VERIFY
assert baked is not None, "bake_action returned None"
assert ad.action is baked and ad.action_slot is not None
lo, hi = baked.curve_frame_range
assert lo <= FRAME_START and hi >= FRAME_END, (lo, hi)

curves = [fc for layer in baked.layers for strip in layer.strips
          for cb in strip.channelbags for fc in cb.fcurves]
assert curves, "baked action has no F-Curves"
for fc in curves:
    got = {round(kp.co[0]) for kp in fc.keyframe_points}
    assert set(frames) <= got, f"{fc.data_path}[{fc.array_index}] missing frames"

if VISUAL_KEYING:
    after = bkb_pose_snapshot(obj, FRAME_END)
    for name, m in before.items():
        d = (m.translation - after[name].translation).length
        assert d < 1e-4, f"{name}: pose changed by {d} after visual-keyed bake"
print(f"REPORT baked action={baked.name} curves={len(curves)} frames={len(frames)}")
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Action horneada asignada con slot | V-ANIM | `action_slot is not None` |
| Keyframes en todos los frames | V-ANIM | `set(frames) <= keys` por curva |
| Rango de escena | V-ANIM | cubre `[FRAME_START, FRAME_END]` |
| Pose preservada con visual keying | V-ANIM | diferencia < 1e-4 |
| Presupuesto | V-PERF / GOV-005 | `len(frames) <= 500` |
| Sin dependencia de UI | INV-02 | no se usan operadores de área |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| Se hornea location cuando se pedía solo pose | `BakeOptions` en orden equivocado | escribir un comentario por argumento, como aquí |
| La pose cambia tras el bake | `do_visual_keying=False` con constraints activos | poner `do_visual_keying=True` |
| Los constraints siguen ahí y doblan la animación | `do_constraint_clear=False` | activarlo, o silenciar los constraints |
| `bpy.ops.nla.bake` falla en headless | requiere objeto activo/seleccionado | usar `anim_utils.bake_action` o `temp_override` |

## Reversión
```python
if obj.animation_data:
    obj.animation_data_clear()
if previous_action is not None:
    ad = obj.animation_data_create()
    ad.action = previous_action
    if ad.action_slot is None:
        suitable = list(ad.action_suitable_slots)
        ad.action_slot = suitable[0] if suitable else previous_action.slots.new('OBJECT', obj.name)
if baked is not None and baked.users == 0:
    bpy.data.actions.remove(baked)
```
