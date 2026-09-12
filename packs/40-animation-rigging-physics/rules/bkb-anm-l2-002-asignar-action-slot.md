---
id: BKB-ANM-L2-002
title: Asigna el action slot además de la Action, o no habrá animación
pack: ANM
level: L2
authority: normative
version_min: "4.4"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.AnimData", "bpy.types.ActionSlot", "bpy.types.ActionSlots"]
requires: ["BKB-ANM-L1-001"]
conflicts_with: []
superseded_by: ""
tags: ["action", "slot", "animdata", "breaking-change"]
verification: ["V-ANIM"]
sources:
  - https://developer.blender.org/docs/release_notes/4.4/python_api/
  - https://docs.blender.org/api/current/bpy.types.AnimData.html
  - https://docs.blender.org/api/current/bpy.types.ActionSlots.html
---

# Asigna el action slot además de la Action, o no habrá animación

## Norma
Después de `anim_data.action = action`, asigna siempre `anim_data.action_slot` y verifica que no es
`None`.

## Motivo
Desde Blender 4.4 una Action contiene uno o más **slots**, y el `AnimData` de un ID guarda a la vez
la Action y el slot que usa dentro de ella. Asignar la Action **no garantiza** que se asigne un slot:
Blender solo autoasigna cuando encuentra un slot compatible según `last_slot_identifier`. Si el slot
queda en `None`, la asignación existe pero el ID no se anima, y no hay error. Los NLA strips y el
Action constraint sí autoasignan el primer slot compatible; `AnimData.action` no.

Además, un slot lleva `target_id_type`: reutilizar una Action de armature en un objeto suelto deja
`action_suitable_slots` vacío y el slot en `None`.

## Procedimiento
```python
import bpy

def bkb_assign_action(datablock, action, id_type, slot_name):
    ad = datablock.animation_data or datablock.animation_data_create()
    ad.action = action
    if ad.action_slot is None:
        suitable = list(ad.action_suitable_slots)
        ad.action_slot = suitable[0] if suitable else action.slots.new(id_type, slot_name)
    return ad

obj = bpy.data.objects["BKB_Cube"]
action = bpy.data.actions.get("BKB_Action") or bpy.data.actions.new("BKB_Action")
ad = bkb_assign_action(obj, action, 'OBJECT', obj.name)
```

## Verificación
```python
ad = obj.animation_data
assert ad is not None, "no animation_data"
assert ad.action is action, ad.action
assert ad.action_slot is not None, "action assigned without slot: the object will NOT animate"
assert ad.action_slot.target_id_type in {'OBJECT', 'UNSPECIFIED'}, ad.action_slot.target_id_type
```
