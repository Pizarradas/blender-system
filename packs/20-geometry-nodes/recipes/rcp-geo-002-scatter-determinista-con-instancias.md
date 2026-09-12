---
id: RCP-GEO-002
kind: recipe
title: Scatter determinista de instancias sobre una malla sin realizar geometría
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: [objeto_superficie, objeto_a_instanciar, densidad, seed]
outputs: [GeometryNodeTree, NodesModifier, instancias]
idempotent: true
destructive: false
cost: medium
requires: [RCP-GEO-001, BKB-GEO-L3-009, BKB-GEO-L3-011]
tags: [scatter, instances, distribute-points-on-faces, seed]
verification: [V-NODE, V-PERF]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/point/distribute_points_on_faces.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/instances/instance_on_points.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeDistributePointsOnFaces.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/input/scene/object_info.html
---

# Scatter determinista con instancias

## Objetivo

Distribuir instancias de un objeto sobre la superficie de otro, con semilla fija, orientadas a la
normal, sin insertar `Realize Instances`.

## Criterio de aceptación

- El árbol contiene `GeometryNodeDistributePointsOnFaces` con `Seed` fijado explícitamente.
- El árbol **no** contiene `GeometryNodeRealizeInstances`.
- La estimación de instancias queda por debajo de 1 000 000 (umbral de bloqueo de `GOV-005`).
- Dos evaluaciones consecutivas del mismo frame dan el mismo recuento.

## Precondiciones

- `objeto_superficie` es una malla con caras (área > 0).
- `objeto_a_instanciar` existe; conviene que esté en una colección excluida del render directo.

## Procedimiento

```python
import bpy

SURFACE, SOURCE = "Suelo", "Piedra"
GROUP_NAME, SEED, DENSITY = "GN_Scatter", 20260912, 8.0

# 1. PROBE
surf = bpy.data.objects[SURFACE]
src = bpy.data.objects[SOURCE]
assert surf.type == 'MESH' and len(surf.data.polygons) > 0
area = sum(p.area for p in surf.data.polygons)
estimated_points = int(area * DENSITY)
assert estimated_points < 1_000_000, f"{estimated_points} instancias: umbral de bloqueo"

# 2. ACT
tree = bpy.data.node_groups.get(GROUP_NAME) or \
       bpy.data.node_groups.new(GROUP_NAME, type='GeometryNodeTree')
tree.nodes.clear()
tree.interface.clear()
tree.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
tree.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
s_density = tree.interface.new_socket("Density", in_out='INPUT', socket_type='NodeSocketFloat')
s_density.default_value, s_density.min_value, s_density.max_value = DENSITY, 0.0, 10_000.0
s_seed = tree.interface.new_socket("Seed", in_out='INPUT', socket_type='NodeSocketInt')
s_seed.default_value = SEED

n_in = tree.nodes.new('NodeGroupInput');  n_in.location = (-600, 0)
n_out = tree.nodes.new('NodeGroupOutput'); n_out.location = (600, 0)
dist = tree.nodes.new('GeometryNodeDistributePointsOnFaces'); dist.location = (-300, 0)
dist.distribute_method = 'RANDOM'
info = tree.nodes.new('GeometryNodeObjectInfo'); info.location = (-300, -250)
info.inputs["Object"].default_value = src
info.inputs["As Instance"].default_value = True      # instancia, no copia de la malla
iop = tree.nodes.new('GeometryNodeInstanceOnPoints'); iop.location = (0, 0)
join = tree.nodes.new('GeometryNodeJoinGeometry');    join.location = (300, 0)

L = tree.links.new
L(n_in.outputs["Geometry"], dist.inputs["Mesh"])
L(n_in.outputs["Density"], dist.inputs["Density"])
L(n_in.outputs["Seed"], dist.inputs["Seed"])
L(dist.outputs["Points"], iop.inputs["Points"])
L(dist.outputs["Rotation"], iop.inputs["Rotation"])   # orientación a la normal
L(info.outputs["Geometry"], iop.inputs["Instance"])
L(iop.outputs["Instances"], join.inputs["Geometry"])
L(n_in.outputs["Geometry"], join.inputs["Geometry"])  # multi-input: mismo socket
L(join.outputs["Geometry"], n_out.inputs["Geometry"])

mod = next((m for m in surf.modifiers if m.type == 'NODES' and m.node_group == tree), None)
if mod is None:
    mod = surf.modifiers.new("GN_Scatter", 'NODES')
    mod.node_group = tree

# 3. VERIFY
surf.update_tag()
bpy.context.view_layer.update()
assert len(mod.node_warnings) == 0, [w.message for w in mod.node_warnings]
assert not [n for n in tree.nodes if n.bl_idname == 'GeometryNodeRealizeInstances']
assert dist.inputs["Seed"].default_value == SEED or n_in.outputs["Seed"].is_linked
assert len(join.inputs["Geometry"].links) == 2
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| Semilla explícita | V-NODE | socket `Seed` enlazado al grupo o con valor fijado |
| Sin realizar | V-PERF | cero nodos `GeometryNodeRealizeInstances` |
| Coste estimado | V-PERF | `estimated_points < 1_000_000` |
| Multi-input correcto | V-NODE | `len(join.inputs["Geometry"].links) == 2` |
| Determinismo | V-GEO | dos lecturas del evaluado dan el mismo recuento |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| Las instancias no siguen la superficie | Se enlazó `Normal` a `Rotation` | Usar el output `Rotation` del nodo de distribución |
| Cada instancia es una copia de malla | `As Instance` en `False` | Poner `As Instance = True` en `Object Info` |
| `Distance Min` no hace nada | `distribute_method == 'RANDOM'` | Cambiar a `'POISSON'` si se quiere separación mínima |
| El viewport se congela | Densidad alta con geometría compleja | Bajar `Density` y revisar umbrales de coste |

## Reversión

```python
import bpy
surf = bpy.data.objects["Suelo"]
for m in [m for m in surf.modifiers if m.name == "GN_Scatter"]:
    surf.modifiers.remove(m)
```
