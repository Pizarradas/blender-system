---
id: RCP-ANM-003
kind: recipe
title: IK de dos huesos con pole target y sin dependencias cíclicas
pack: ANM
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
inputs: ["armature_name: str", "tip_bone: str", "chain_count: int"]
outputs: ["bpy.types.KinematicConstraint", "bpy.types.Object (IK target)", "bpy.types.Object (pole)"]
idempotent: true
destructive: false
cost: medium
requires: ["BKB-ANM-L2-009", "BKB-ANM-L3-010"]
tags: ["ik", "constraints", "rigging", "cycles"]
verification: ["V-ANIM"]
sources:
  - https://docs.blender.org/api/current/bpy.types.KinematicConstraint.html
  - https://docs.blender.org/api/current/bpy.types.PoseBone.html
  - https://docs.blender.org/api/current/bpy.types.Constraint.html
---

# IK de dos huesos con pole target y sin dependencias cíclicas

## Objetivo
Configurar un IK de dos huesos controlado por un objeto externo, con pole target, `chain_count`
explícito y sin ciclos en el grafo de dependencias.

## Criterio de aceptación
- El hueso punta tiene un constraint de tipo `'IK'` con `chain_count == 2`.
- Los dos huesos de la cadena tienen `is_in_ik_chain == True`.
- El target del IK es un objeto **externo** al armature, igual que el pole target.
- `constraint.is_valid == True` y no hay ciclos en el grafo de constraints de pose.
- Mover el objeto target cambia la matriz evaluada del hueso punta.

## Precondiciones
- Existe un armature con al menos dos huesos en cadena padre-hijo.
- Object Mode al empezar y al terminar.

## Procedimiento
```python
import bpy

ARM_NAME, TIP_BONE, CHAIN = "BKB_Arm", "Upper", 2

# 1. PROBE
arm_obj = bpy.data.objects.get(ARM_NAME)
if arm_obj is None or arm_obj.type != 'ARMATURE':
    raise LookupError(f"expected armature object {ARM_NAME}")
pb = arm_obj.pose.bones.get(TIP_BONE)
if pb is None:
    raise LookupError(f"expected bone {TIP_BONE}")
chain, node = [], pb
while node is not None and len(chain) < CHAIN:
    chain.append(node.name)
    node = node.parent
assert len(chain) == CHAIN, f"chain shorter than chain_count: {chain}"
print(f"PROBE chain={chain}")

# 2. ACT — controles externos: nunca dentro del propio armature
def bkb_empty(name, location):
    obj = bpy.data.objects.get(name)
    if obj is None:
        obj = bpy.data.objects.new(name, None)      # Empty
        bpy.context.scene.collection.objects.link(obj)
    obj.empty_display_type = 'PLAIN_AXES'
    obj.location = location
    return obj

target = bkb_empty("BKB_IK_Target", arm_obj.matrix_world @ pb.tail)
pole = bkb_empty("BKB_IK_Pole", arm_obj.matrix_world @ (pb.head + type(pb.head)((0.0, -1.0, 0.0))))

ik = next((c for c in pb.constraints if c.name == "BKB_IK"), None)
if ik is None:
    ik = pb.constraints.new('IK')
    ik.name = "BKB_IK"
ik.target = target
ik.pole_target = pole
ik.pole_angle = 0.0
ik.chain_count = CHAIN
ik.use_tail = True
ik.use_stretch = False
ik.iterations = 500
ik.weight = 1.0
ik.influence = 1.0
ik.owner_space = 'WORLD'          # target externo: WORLD es correcto aquí
ik.target_space = 'WORLD'

# 3. VERIFY
scene = bpy.context.scene
scene.frame_set(scene.frame_current)
assert ik.is_valid, "invalid IK constraint"
assert ik.chain_count == CHAIN
assert ik.target is not arm_obj and ik.pole_target is not arm_obj, "IK target inside the rig"
assert all(arm_obj.pose.bones[n].is_in_ik_chain for n in chain), chain

dg = bpy.context.evaluated_depsgraph_get()
before = arm_obj.evaluated_get(dg).pose.bones[TIP_BONE].matrix.copy()
target.location.z += 0.5
scene.frame_set(scene.frame_current)
dg = bpy.context.evaluated_depsgraph_get()
after = arm_obj.evaluated_get(dg).pose.bones[TIP_BONE].matrix.copy()
assert (before.translation - after.translation).length > 1e-5, "IK target has no effect"
target.location.z -= 0.5
print(f"REPORT ik={ik.name} chain={chain} target={target.name} pole={pole.name}")
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| `constraint.type` | V-ANIM | `'IK'` |
| `chain_count` explícito | V-ANIM | `== CHAIN`, nunca 0 |
| `is_in_ik_chain` en la cadena | V-ANIM | `True` para los `CHAIN` huesos |
| Target y pole externos | V-ANIM | `is not arm_obj` |
| `is_valid` | V-ANIM | `True` |
| Sin ciclos | INV-08 | `bkb_has_cycle(...) == False` |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| Se doblan más huesos de los previstos | `chain_count = 0` (default) | fijarlo explícitamente |
| El rig tiembla o cambia entre evaluaciones | target dentro de la cadena → ciclo | usar un objeto externo o un hueso desparentado |
| El IK no hace nada | `influence = 0`, `mute = True` o target sin rellenar | comprobar `is_valid`, `influence`, `mute` |
| Codo apuntando al lado equivocado | `pole_angle` incorrecto | ajustar `pole_angle` en radianes |

## Reversión
```python
ik = next((c for c in pb.constraints if c.name == "BKB_IK"), None)
if ik:
    pb.constraints.remove(ik)
for name in ("BKB_IK_Target", "BKB_IK_Pole"):
    obj = bpy.data.objects.get(name)
    if obj:
        bpy.data.objects.remove(obj)
```
