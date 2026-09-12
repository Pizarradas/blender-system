---
id: RCP-ANM-002
kind: recipe
title: Armature de cadena con skinning y todo vértice con peso
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
inputs: ["mesh_name: str", "bone_specs: list[dict]"]
outputs: ["bpy.types.Object (ARMATURE)", "bpy.types.ArmatureModifier", "bpy.types.VertexGroup"]
idempotent: true
destructive: true
cost: medium
requires: ["BKB-ANM-L2-006", "BKB-ANM-L2-007", "BKB-ANM-L2-008"]
tags: ["armature", "skinning", "weights", "bone-collections"]
verification: ["V-ANIM", "V-GEO"]
sources:
  - https://docs.blender.org/api/current/bpy.types.ArmatureEditBones.html
  - https://docs.blender.org/api/current/bpy.types.BoneCollections.html
  - https://docs.blender.org/api/current/bpy.types.ArmatureModifier.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://developer.blender.org/docs/release_notes/4.0/python_api/
---

# Armature de cadena con skinning y todo vértice con peso

## Objetivo
Crear un armature de dos huesos conectados, enlazarlo a una malla existente por `ARMATURE` modifier y
dejar todos los vértices con peso normalizado.

## Criterio de aceptación
- Existe un objeto armature con los huesos pedidos, jerarquía correcta y `use_deform = True`.
- Cada hueso está asignado a una bone collection.
- La malla tiene un `ARMATURE` modifier apuntando al armature, con `use_vertex_groups = True`.
- Todo vértice tiene suma de pesos en grupos de huesos deformadores dentro de `1.0 ± 1e-3`.
- El fichero queda en Object Mode.

## Precondiciones
- La malla existe, es de tipo `'MESH'` y tiene vértices.
- Blender >= 4.5.
- **Destructiva**: sobrescribe pesos de los grupos que coincidan por nombre con los huesos.

## Procedimiento
```python
import bpy

MESH_NAME = "BKB_Body"
ARM_NAME = "BKB_Arm"
BONES = (
    {"name": "Lower", "head": (0, 0, 0), "tail": (0, 0, 1), "parent": None},
    {"name": "Upper", "head": (0, 0, 1), "tail": (0, 0, 2), "parent": "Lower"},
)

# 1. PROBE
assert bpy.app.version >= (4, 5, 0), bpy.app.version
mesh_obj = bpy.data.objects.get(MESH_NAME)
if mesh_obj is None or mesh_obj.type != 'MESH':
    raise LookupError(f"expected mesh object {MESH_NAME}")
snapshot = {vg.name: [(v.index, g.weight) for v in mesh_obj.data.vertices
                     for g in v.groups if g.group == vg.index]
            for vg in mesh_obj.vertex_groups}
print(f"PROBE mesh={mesh_obj.name} verts={len(mesh_obj.data.vertices)} groups={len(snapshot)}")

# 2. ACT
arm_data = bpy.data.armatures.get(ARM_NAME) or bpy.data.armatures.new(ARM_NAME)
arm_obj = bpy.data.objects.get(ARM_NAME) or bpy.data.objects.new(ARM_NAME, arm_data)
if arm_obj.name not in bpy.context.scene.collection.objects:
    bpy.context.scene.collection.objects.link(arm_obj)

try:
    with bpy.context.temp_override(object=arm_obj, active_object=arm_obj,
                                   selected_objects=[arm_obj]):
        bpy.ops.object.mode_set(mode='EDIT')
        eb = arm_data.edit_bones
        for spec in BONES:
            bone = eb.get(spec["name"]) or eb.new(spec["name"])
            bone.head, bone.tail, bone.roll = spec["head"], spec["tail"], 0.0
            bone.use_deform = True
        for spec in BONES:                       # parentesco en segunda pasada
            if spec["parent"]:
                eb[spec["name"]].parent = eb[spec["parent"]]
                eb[spec["name"]].use_connect = True
finally:
    with bpy.context.temp_override(object=arm_obj, active_object=arm_obj,
                                   selected_objects=[arm_obj]):
        bpy.ops.object.mode_set(mode='OBJECT')

deform = arm_data.collections.get("BKB_Deform") or arm_data.collections.new("BKB_Deform")
for bone in arm_data.bones:
    deform.assign(bone)
deform.is_visible = True

mod = mesh_obj.modifiers.get("BKB_Armature") or mesh_obj.modifiers.new("BKB_Armature", 'ARMATURE')
mod.object, mod.use_vertex_groups, mod.use_bone_envelopes = arm_obj, True, False

with bpy.context.temp_override(object=mesh_obj, active_object=mesh_obj,
                               selected_objects=[mesh_obj, arm_obj]):
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')       # crea grupos y pesos
with bpy.context.temp_override(object=mesh_obj, active_object=mesh_obj,
                               selected_objects=[mesh_obj]):
    bpy.ops.object.vertex_group_normalize_all(lock_active=True)

# 3. VERIFY
deform_ids = {mesh_obj.vertex_groups[b.name].index
              for b in arm_data.bones if b.use_deform and b.name in mesh_obj.vertex_groups}
assert deform_ids, "no vertex group matches a deforming bone"
bad = [(v.index, round(sum(g.weight for g in v.groups if g.group in deform_ids), 4))
       for v in mesh_obj.data.vertices
       if not (abs(sum(g.weight for g in v.groups if g.group in deform_ids) - 1.0) <= 1e-3)]
assert not bad, f"{len(bad)} vertices with zero/unnormalized weight: {bad[:10]}"
assert arm_data.is_editmode is False
print(f"REPORT armature={arm_obj.name} bones={[b.name for b in arm_data.bones]} verts_ok=all")
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Jerarquía de huesos | V-ANIM | `Upper.parent is Lower` |
| `use_deform` en todos los huesos | V-ANIM | `True` |
| Todo hueso en una bone collection | V-ANIM | `len(bone.collections) > 0` |
| Suma de pesos por vértice | V-ANIM | `1.0 ± 1e-3` |
| Modificador apuntando al armature | V-GEO | `mod.object is arm_obj` |
| Modo final | INV-12 | Object Mode |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| La malla se estira hacia el origen | vértices sin peso | repintar o `parent_set(type='ARMATURE_AUTO')` de nuevo |
| Huesos invisibles en el viewport | sin bone collection (4.0+) | `collections.new(...).assign(bone)` |
| Los huesos no se crean y no hay error | `edit_bones` fuera de Edit Mode | el bloque `temp_override` + `mode_set('EDIT')` |
| Pesos previos perdidos | `ARMATURE_AUTO` los sobrescribe | restaurar del `snapshot` (ver Reversión) |

## Reversión
```python
mod = mesh_obj.modifiers.get("BKB_Armature")
if mod:
    mesh_obj.modifiers.remove(mod)
mesh_obj.parent = None
for name, pairs in snapshot.items():
    vg = mesh_obj.vertex_groups.get(name) or mesh_obj.vertex_groups.new(name=name)
    for index, weight in pairs:
        vg.add([index], weight, 'REPLACE')
```
