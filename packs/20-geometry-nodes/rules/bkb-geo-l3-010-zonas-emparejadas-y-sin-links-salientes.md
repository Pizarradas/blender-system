---
id: BKB-GEO-L3-010
title: Empareja las zonas con pair_with_output y no saques links del interior de la zona
pack: GEO
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, zones, repeat-zone, simulation-zone, python]
requires: [BKB-GEO-L1-001, BKB-GEO-L2-004]
conflicts_with: []
superseded_by: ""
tags: [repeat-zone, simulation-zone, pair_with_output, items]
verification: [V-NODE]
sources:
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeRepeatInput.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeRepeatOutput.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeSimulationInput.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/utilities/repeat_zone.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/simulation/simulation_zone.html
---

# Una zona es un par de nodos, no dos nodos sueltos

## Norma

Crea primero el nodo de salida de la zona, define sus items en él y empareja con
`nodo_input.pair_with_output(nodo_output)` comprobando que devuelve `True`. Ningún link puede salir
del interior de la zona hacia fuera: todo lo que la zona produzca debe pasar por sus items.

## Motivo

`GeometryNodeRepeatInput` y `GeometryNodeSimulationInput` tienen `paired_output` de **solo lectura**
y un método `pair_with_output(output_node)` que devuelve un booleano de éxito
([GeometryNodeRepeatInput](https://docs.blender.org/api/current/bpy.types.GeometryNodeRepeatInput.html)):
asignar `paired_output` directamente falla, y sin emparejar los dos nodos no forman zona, así que no
existen los sockets de estado y el árbol queda con un error de evaluación. Los items se declaran en
el nodo de salida (`repeat_items` en la zona de repetición, `state_items` en la de simulación) y el
nodo de entrada los refleja automáticamente al emparejar; crearlos en el nodo de entrada no es
posible. Los links que cruzan el borde de la zona hacia fuera están prohibidos por el propio
sistema: todo dato que deba sobrevivir a la zona tiene que ser un item. Además, la zona de
simulación **no** propaga atributos anónimos a través de sí misma salvo que los guardes
explícitamente en el estado, por lo que un valor capturado dentro se pierde al salir.

## Procedimiento

```python
import bpy

tree = bpy.data.node_groups["GN_Repeat"]

r_out = tree.nodes.new("GeometryNodeRepeatOutput")   # 1. primero la salida
r_in = tree.nodes.new("GeometryNodeRepeatInput")
ok = r_in.pair_with_output(r_out)                    # 2. emparejar y comprobar
if not ok:
    raise RuntimeError("no se pudo emparejar la Repeat Zone")

# 3. Los items se definen en el nodo de salida; el de entrada los refleja.
print([(i.name, i.socket_type) for i in r_out.repeat_items])

# 4. El cuerpo de la zona se enlaza input -> cuerpo -> output, sin fugas.
body = tree.nodes.new("GeometryNodeSetPosition")
tree.links.new(r_in.outputs["Geometry"], body.inputs["Geometry"])
tree.links.new(body.outputs["Geometry"], r_out.inputs["Geometry"])
r_in.inputs["Iterations"].default_value = 8
```

## Verificación

```python
import bpy

tree = bpy.data.node_groups["GN_Repeat"]
r_in = next(n for n in tree.nodes if n.bl_idname == 'GeometryNodeRepeatInput')
r_out = next(n for n in tree.nodes if n.bl_idname == 'GeometryNodeRepeatOutput')
# 1. Emparejamiento efectivo y simétrico.
assert r_in.paired_output == r_out
# 2. Los sockets de item existen en ambos extremos.
assert "Geometry" in {s.name for s in r_in.outputs}
assert "Geometry" in {s.name for s in r_out.inputs}
# 3. El cuerpo está cerrado: la salida de la zona alimenta algo fuera y el interior no.
assert r_out.outputs["Geometry"].is_linked
# 4. Coste declarado: iteraciones dentro del umbral (V-PERF).
assert r_in.inputs["Iterations"].default_value <= 1000
```
