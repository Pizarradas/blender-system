---
id: BKB-ANM-L2-008
title: Garantiza que todo vértice deformable tiene peso y que los pesos están normalizados
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.ArmatureModifier", "bpy.types.VertexGroup", "bpy.types.Object.vertex_groups"]
requires: ["BKB-ANM-L2-006"]
conflicts_with: []
superseded_by: ""
tags: ["skinning", "weights", "vertex-groups", "armature-modifier"]
verification: ["V-ANIM"]
sources:
  - https://docs.blender.org/api/current/bpy.types.ArmatureModifier.html
  - https://docs.blender.org/api/current/bpy.types.VertexGroup.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/api/current/bpy.ops.paint.html
---

# Garantiza que todo vértice deformable tiene peso y que los pesos están normalizados

## Norma
Tras crear o modificar el skinning, comprueba que **todo** vértice de la malla tiene suma de pesos
mayor que 0 en los vertex groups de huesos con `use_deform = True`, y normaliza con
`bpy.ops.object.vertex_group_normalize_all(lock_active=True)`.

## Motivo
El `ARMATURE` modifier empareja vertex groups con huesos **por nombre literal**. Un vértice sin peso
en ningún grupo de hueso deformador no se queda quieto: permanece en su posición de espacio de objeto
mientras el resto de la malla se deforma, produciendo el estiramiento hacia el origen. Con pesos sin
normalizar, una suma distinta de 1 escala la deformación y produce contracción o inflado. Ni una cosa
ni la otra generan error.

`bpy.ops.paint.weight_from_bones` solo usa huesos con *Deform* activo: un hueso de control con
`use_deform = True` por descuido roba peso a los huesos reales.

## Procedimiento
```python
import bpy

mesh_obj = bpy.data.objects["BKB_Body"]
arm_obj = bpy.data.objects["BKB_Arm"]

mod = mesh_obj.modifiers.get("BKB_Armature") or mesh_obj.modifiers.new("BKB_Armature", 'ARMATURE')
mod.object, mod.use_vertex_groups, mod.use_bone_envelopes = arm_obj, True, False

for bone in (b for b in arm_obj.data.bones if b.use_deform):
    mesh_obj.vertex_groups.get(bone.name) or mesh_obj.vertex_groups.new(name=bone.name)

with bpy.context.temp_override(object=mesh_obj, active_object=mesh_obj,
                               selected_objects=[mesh_obj]):
    bpy.ops.object.vertex_group_normalize_all(lock_active=True)
```

## Verificación
```python
deform_ids = {mesh_obj.vertex_groups[b.name].index
              for b in arm_obj.data.bones
              if b.use_deform and b.name in mesh_obj.vertex_groups}
assert deform_ids, "no vertex group matches any deforming bone (name mismatch?)"

bad = []
for v in mesh_obj.data.vertices:
    total = sum(g.weight for g in v.groups if g.group in deform_ids)
    if total <= 0.0 or abs(total - 1.0) > 1e-3:
        bad.append((v.index, round(total, 4)))
assert not bad, f"{len(bad)} vertices with zero or unnormalized weight: {bad[:10]}"
assert mod.object is arm_obj and mod.use_vertex_groups
```
