---
id: BKB-ANM-L2-012
title: Enlaza todo rigid body a la colección del Rigid Body World
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.RigidBodyWorld", "bpy.types.RigidBodyObject", "bpy.ops.rigidbody"]
requires: ["BKB-ANM-L1-001"]
conflicts_with: []
superseded_by: ""
tags: ["physics", "rigid-body", "collections", "operators"]
verification: ["V-ANIM"]
sources:
  - https://docs.blender.org/manual/en/latest/physics/rigid_body/world.html
  - https://docs.blender.org/api/current/bpy.types.RigidBodyWorld.html
  - https://docs.blender.org/api/current/bpy.ops.rigidbody.html
---

# Enlaza todo rigid body a la colección del Rigid Body World

## Norma
Después de `bpy.ops.rigidbody.object_add()`, comprueba que existe `scene.rigidbody_world.collection`
y enlaza el objeto a ella; haz lo mismo con los constraints y `rigidbody_world.constraints`.

## Motivo
El manual es explícito: los objetos y los constraints "solo son tenidos en cuenta por la simulación
si están en la colección especificada en el campo *Collection* del panel *Rigid Body World*". Un
objeto puede tener `obj.rigid_body` completamente configurado y no participar en la simulación, sin
aviso alguno. El operador de la UI enlaza a la colección por defecto (`"RigidBodyWorld"`), pero un
objeto copiado o enlazado desde otro fichero llega con `rigid_body` y fuera de la colección.

`obj.rigid_body` es de solo lectura y solo se crea con `bpy.ops.rigidbody.object_add` /
`objects_add`, que requieren objeto activo: es una excepción legítima a `INV-02`, con
`temp_override` obligatorio.

## Procedimiento
```python
import bpy

scene = bpy.context.scene
if scene.rigidbody_world is None:
    with bpy.context.temp_override(scene=scene):
        bpy.ops.rigidbody.world_add()

rbw = scene.rigidbody_world
if rbw.collection is None:
    rbw.collection = bpy.data.collections.new("BKB_RigidBodyWorld")

for obj, kind in ((bpy.data.objects["BKB_Cube"], 'ACTIVE'),
                  (bpy.data.objects["BKB_Floor"], 'PASSIVE')):
    if obj.rigid_body is None:
        with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
            bpy.ops.rigidbody.object_add(type=kind)
    if obj.name not in rbw.collection.objects:
        rbw.collection.objects.link(obj)
    obj.rigid_body.collision_shape = 'CONVEX_HULL'
```

## Verificación
```python
rbw = bpy.context.scene.rigidbody_world
assert rbw is not None, "no rigidbody_world"
assert rbw.collection is not None, "rigidbody_world without collection: nothing simulates"
assert rbw.enabled, "rigidbody_world disabled"
for obj in bpy.context.scene.objects:
    if obj.rigid_body is not None:
        assert obj.name in rbw.collection.objects, \
            f"{obj.name}: rigid body outside the world collection -> no simulation"
```
