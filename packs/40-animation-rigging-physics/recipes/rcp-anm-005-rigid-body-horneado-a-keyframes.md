---
id: RCP-ANM-005
kind: recipe
title: Caída de rigid body horneada a keyframes deterministas
pack: ANM
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
inputs: ["active_object: str", "passive_object: str", "frame_start: int", "frame_end: int"]
outputs: ["bpy.types.Action con keyframes por frame", "bpy.types.RigidBodyWorld"]
idempotent: false
destructive: true
cost: high
requires: ["BKB-ANM-L2-012", "BKB-ANM-L3-013", "BKB-ANM-L4-015"]
tags: ["physics", "rigid-body", "bake", "determinism"]
verification: ["V-ANIM", "V-PERF"]
sources:
  - https://docs.blender.org/manual/en/latest/physics/rigid_body/world.html
  - https://docs.blender.org/manual/en/latest/physics/baking.html
  - https://docs.blender.org/api/current/bpy.ops.rigidbody.html
  - https://docs.blender.org/api/current/bpy.types.PointCache.html
---

# Caída de rigid body horneada a keyframes deterministas

## Objetivo
Simular una caída con rigid body y convertirla en keyframes por frame, dejando la animación
reproducible sin física activa.

## Criterio de aceptación
- Ambos objetos tienen `rigid_body` y están en `scene.rigidbody_world.collection`.
- Existe un keyframe de `location` en **cada** frame de `[frame_start, frame_end]`.
- Tras el bake el objeto activo no vuelve a ser simulado (`kinematic = True` o rigid body eliminado).
- El rango de escena cubre el rango horneado.
- El número de frames está dentro de los umbrales de `GOV-005` (aviso 100, bloqueo 500).

## Precondiciones
- Object Mode.
- Los dos objetos son de tipo `'MESH'`.
- **Destructiva**: sobrescribe la animación previa del objeto activo. Haz snapshot antes.
- Coste alto: declara el presupuesto antes de ejecutar.

## Procedimiento
```python
import bpy

ACTIVE, PASSIVE = "BKB_Cube", "BKB_Floor"
FRAME_START, FRAME_END = 1, 60

# 1. PROBE — presupuesto y estado
scene = bpy.context.scene
frames = FRAME_END - FRAME_START + 1
print(f"PLAN sim_frames={frames} objects=2")
if frames > 500:
    raise RuntimeError("GOV-005 hard limit for simulation frames")
if frames > 100:
    print("WARN GOV-005 soft limit exceeded: confirm with the user")

cube = bpy.data.objects.get(ACTIVE)
floor = bpy.data.objects.get(PASSIVE)
if cube is None or floor is None:
    raise LookupError(f"expected objects {ACTIVE} and {PASSIVE}")
previous_action = cube.animation_data.action if cube.animation_data else None

# 2. ACT
scene.frame_start, scene.frame_end = min(scene.frame_start, FRAME_START), max(scene.frame_end, FRAME_END)
if scene.rigidbody_world is None:
    with bpy.context.temp_override(scene=scene):
        bpy.ops.rigidbody.world_add()
rbw = scene.rigidbody_world
if rbw.collection is None:
    rbw.collection = bpy.data.collections.new("BKB_RigidBodyWorld")

for obj, kind in ((cube, 'ACTIVE'), (floor, 'PASSIVE')):
    if obj.rigid_body is None:
        with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
            bpy.ops.rigidbody.object_add(type=kind)
    if obj.name not in rbw.collection.objects:
        rbw.collection.objects.link(obj)
    obj.rigid_body.collision_shape = 'CONVEX_HULL'

pc = rbw.point_cache
pc.frame_start, pc.frame_end, pc.frame_step = FRAME_START, FRAME_END, 1

for f in range(FRAME_START, FRAME_END + 1):     # estado acumulado, nunca saltar
    scene.frame_set(f)

with bpy.context.temp_override(object=cube, active_object=cube, selected_objects=[cube]):
    bpy.ops.rigidbody.bake_to_keyframes(frame_start=FRAME_START, frame_end=FRAME_END, step=1)

cube.rigid_body.kinematic = True                # que la sim no vuelva a pisar la animación

# 3. VERIFY
def bkb_channelbag(action, slot, *, ensure=False):
    if not len(action.layers):
        return None
    layer = action.layers[0]
    if not len(layer.strips):
        return None
    return layer.strips[0].channelbag(slot, ensure=ensure)

ad = cube.animation_data
assert ad and ad.action and ad.action_slot is not None, "bake produced no action/slot"
cb = bkb_channelbag(ad.action, ad.action_slot)
assert cb is not None, "no channelbag for the assigned slot"
fc = cb.fcurves.find("location", index=2)
assert fc is not None, "no location[2] F-Curve after bake"
got = sorted({round(kp.co[0]) for kp in fc.keyframe_points})
assert got == list(range(FRAME_START, FRAME_END + 1)), f"expected {frames} keys, got {len(got)}"
assert cube.name in rbw.collection.objects
print(f"REPORT baked {len(got)} frames on {cube.name}; kinematic={cube.rigid_body.kinematic}")
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Objetos en la colección del world | V-ANIM | `obj.name in rbw.collection.objects` |
| Keyframes por frame | V-ANIM | uno por frame de `[start, end]` |
| Slot asignado tras el bake | V-ANIM | `action_slot is not None` |
| `point_cache.frame_step` | INV-08 | `1` |
| Física desactivada tras el bake | V-ANIM | `kinematic == True` |
| Presupuesto | V-PERF / GOV-005 | `frames <= 500`, aviso a 100 |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| El objeto no cae | fuera de `rigidbody_world.collection` | enlazarlo a la colección |
| Resultado distinto en cada ejecución | frames saltados o `frame_step > 1` | bucle secuencial + `frame_step = 1` |
| El objeto sigue moviéndose tras el bake | rigid body aún activo | `kinematic = True` o `rigidbody.object_remove` |
| La cache se pierde al cerrar | `.blend` sin guardar → cache en memoria | guardar el fichero y usar *Disk Cache* |
| Animación previa perdida | el bake la sobrescribe | restaurar `previous_action` |

## Reversión
```python
if cube.animation_data:
    cube.animation_data_clear()
if previous_action is not None:
    ad = cube.animation_data_create()
    ad.action = previous_action
    if ad.action_slot is None:
        suitable = list(ad.action_suitable_slots)
        ad.action_slot = suitable[0] if suitable else previous_action.slots.new('OBJECT', cube.name)
if cube.rigid_body:
    cube.rigid_body.kinematic = False
```
