---
id: BKB-ANM-L3-010
title: Detecta dependencias cíclicas antes de dar por bueno un rig
pack: ANM
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.KinematicConstraint", "bpy.types.Constraint", "bpy.types.Driver"]
requires: [BKB-ANM-L2-009, INV-08]
conflicts_with: []
superseded_by: ""
tags: ["cycles", "ik", "constraints", "drivers", "determinism"]
verification: [V-ANIM]
sources:
  - https://docs.blender.org/api/current/bpy.types.KinematicConstraint.html
  - https://docs.blender.org/api/current/bpy.types.Constraint.html
  - https://docs.blender.org/api/current/bpy.types.Driver.html
---

# Detecta dependencias cíclicas antes de dar por bueno un rig

## Norma
Antes de cerrar una tarea de rigging, construye el grafo de dependencias de constraints y drivers y
comprueba que no hay ciclos; para IK, verifica además que `chain_count` es explícito y que el
`subtarget` no pertenece a la propia cadena.

## Motivo
Un ciclo no produce excepción en Python: Blender rompe el grafo por donde puede, y el resultado varía
entre evaluaciones y entre ejecuciones, lo que rompe el determinismo (`INV-08`) y se manifiesta como
"temblor" o como valores distintos al reabrir el fichero. Los tres patrones típicos son IK apuntando
dentro de su propia cadena, constraints mutuos entre dos huesos, y drivers reflexivos.
`chain_count = 0` (el default) significa "toda la cadena hasta la raíz", lo que agranda la cadena y
hace mucho más probable que el target caiga dentro. `Constraint.is_valid` y `Driver.is_valid` son
señales indirectas útiles, pero no detectan todos los ciclos.

## Procedimiento
```python
import bpy

def bkb_pose_edges(arm_obj):
    for pb in arm_obj.pose.bones:
        for con in pb.constraints:
            if getattr(con, "target", None) is arm_obj and getattr(con, "subtarget", ""):
                yield con.subtarget, pb.name          # target -> owner

def bkb_has_cycle(edges):
    graph = {}
    for a, b in edges:
        graph.setdefault(a, []).append(b)
        graph.setdefault(b, [])
    WHITE, GREY, BLACK = 0, 1, 2
    color = dict.fromkeys(graph, WHITE)

    def visit(n):
        color[n] = GREY
        for m in graph[n]:
            if color[m] == GREY or (color[m] == WHITE and visit(m)):
                return True
        color[n] = BLACK
        return False

    return any(color[n] == WHITE and visit(n) for n in graph)

def bkb_ik_chain(pb, chain_count):
    chain, node, limit = [], pb, chain_count or 10_000
    while node is not None and len(chain) < limit:
        chain.append(node.name)
        node = node.parent
    return chain
```

## Verificación
```python
arm_obj = bpy.data.objects["BKB_Arm"]
edges = list(bkb_pose_edges(arm_obj))
assert not bkb_has_cycle(edges), f"constraint cycle in pose: {edges}"

for pb in arm_obj.pose.bones:
    for con in pb.constraints:
        if con.type != 'IK':
            continue
        assert con.chain_count > 0, f"{pb.name}: IK chain_count left at 0 (whole chain)"
        chain = bkb_ik_chain(pb, con.chain_count)
        assert len(chain) == con.chain_count, (chain, con.chain_count)
        assert con.subtarget not in chain, f"IK target {con.subtarget} inside its own chain"
        assert all(arm_obj.pose.bones[n].is_in_ik_chain for n in chain)

ad = arm_obj.animation_data
for fc in (ad.drivers if ad else []):
    assert fc.driver.is_valid, f"invalid driver on {fc.data_path}"
```
