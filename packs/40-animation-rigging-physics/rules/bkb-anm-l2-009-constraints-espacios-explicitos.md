---
id: BKB-ANM-L2-009
title: Declara owner_space y target_space en todo constraint que crees
pack: ANM
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.Constraint", "bpy.types.PoseBoneConstraints", "bpy.types.ObjectConstraints"]
requires: ["BKB-ANM-L2-006"]
conflicts_with: []
superseded_by: ""
tags: ["constraints", "spaces", "rigging"]
verification: ["V-ANIM"]
sources:
  - https://docs.blender.org/api/current/bpy.types.Constraint.html
  - https://docs.blender.org/api/current/bpy.types.PoseBoneConstraints.html
  - https://docs.blender.org/api/current/bpy.types.ObjectConstraints.html
---

# Declara `owner_space` y `target_space` en todo constraint que crees

## Norma
Crea constraints por API de datos (`constraints.new(type)`) y escribe siempre `owner_space` y
`target_space` de forma explícita, aunque coincidan con el default; para un target de tipo armature
usa `subtarget` (nombre del hueso), no solo `target`.

## Motivo
El default de ambos espacios es `WORLD`, que en coordenadas de escena incluye la transformación del
objeto armature. Entre huesos del mismo rig eso produce desplazamientos absurdos en cuanto el objeto
se mueve o se escala. Los valores posibles de `owner_space` son `WORLD`, `CUSTOM`, `POSE`,
`LOCAL_WITH_PARENT` y `LOCAL`; `target_space` añade `LOCAL_OWNER_ORIENT`. Dejar el espacio implícito
además impide auditar la decisión en el REPORT, porque no se distingue de "no lo pensé". Con `CUSTOM`
hay que rellenar `space_object` (y opcionalmente `space_subtarget`) o el constraint queda inválido.

## Procedimiento
```python
import bpy

arm_obj = bpy.data.objects["BKB_Arm"]
pb = arm_obj.pose.bones["Upper"]

con = next((c for c in pb.constraints if c.name == "BKB_CopyRot"), None)
if con is None:
    con = pb.constraints.new('COPY_ROTATION')
    con.name = "BKB_CopyRot"

con.target = arm_obj
con.subtarget = "CTRL_Upper"       # nombre del hueso, no un objeto
con.owner_space = 'LOCAL'
con.target_space = 'LOCAL'
con.influence = 1.0
con.mute = False
```

## Verificación
```python
for pb in arm_obj.pose.bones:
    for con in pb.constraints:
        assert con.is_valid, f"invalid constraint {pb.name}/{con.name} ({con.type})"
        assert con.owner_space in {'WORLD', 'CUSTOM', 'POSE', 'LOCAL_WITH_PARENT', 'LOCAL'}
        if con.owner_space == 'CUSTOM' or con.target_space == 'CUSTOM':
            assert con.space_object is not None, f"{con.name}: CUSTOM space without space_object"
        if getattr(con, "target", None) is arm_obj:
            assert con.subtarget, f"{con.name}: armature target without subtarget"
```
