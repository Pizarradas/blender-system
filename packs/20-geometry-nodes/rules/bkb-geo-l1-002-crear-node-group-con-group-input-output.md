---
id: BKB-GEO-L1-002
title: Crea el node group de tipo GeometryNodeTree y anade Group Input/Output explícitamente
pack: GEO
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, node-tree, python]
requires: [BKB-GEO-L1-001]
conflicts_with: []
superseded_by: ""
tags: [node-group, group-input, group-output, node_groups]
verification: [V-NODE]
sources:
  - https://docs.blender.org/api/current/bpy.types.BlendDataNodeTrees.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeTree.html
  - https://docs.blender.org/api/current/bpy.types.NodeGroupOutput.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/geometry_nodes.html
---

# Crea el arbol y sus nodos de grupo de forma explícita

## Norma

Crea el arbol con `bpy.data.node_groups.new(name, type='GeometryNodeTree')` y anade tu mismo
`NodeGroupInput` y `NodeGroupOutput`. No supongas que un arbol nuevo trae nodos, ni uses
`bpy.ops.node.new_geometry_nodes_modifier` como vía para obtener un arbol si puedes crearlo por
datos.

## Motivo

`bpy.data.node_groups.new(name, type)` acepta exactamente cuatro tipos —`GeometryNodeTree`,
`CompositorNodeTree`, `ShaderNodeTree`, `TextureNodeTree`
([BlendDataNodeTrees](https://docs.blender.org/api/current/bpy.types.BlendDataNodeTrees.html))— y
devuelve un arbol **vacío**: sin `Group Input`, sin `Group Output` y sin sockets de interface. El
operador de la UI si crea el andamiaje por comodidad, pero depende de contexto y de un objeto
activo, lo que lo hace frágil en scripts y contrario a `INV-02`. Sin un `NodeGroupOutput` con
`is_active_output = True` el grupo no produce geometria, y el modifier evalua a la geometria de
entrada sin lanzar ningun error: un fallo silencioso.

## Procedimiento

```python
import bpy

def ensure_geometry_node_group(name: str):
    tree = bpy.data.node_groups.get(name)
    if tree is None:
        tree = bpy.data.node_groups.new(name, type='GeometryNodeTree')
    elif tree.bl_idname != 'GeometryNodeTree':
        raise TypeError(f"{name!r} existe pero es {tree.bl_idname}")

    n_in = next((n for n in tree.nodes if n.bl_idname == 'NodeGroupInput'), None)
    if n_in is None:
        n_in = tree.nodes.new('NodeGroupInput')
        n_in.location = (-400, 0)

    n_out = next((n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput'), None)
    if n_out is None:
        n_out = tree.nodes.new('NodeGroupOutput')
        n_out.location = (400, 0)
    n_out.is_active_output = True

    return tree, n_in, n_out

tree, n_in, n_out = ensure_geometry_node_group("GN_Demo")
```

## Verificación

```python
import bpy

tree = bpy.data.node_groups["GN_Demo"]
assert tree.bl_idname == 'GeometryNodeTree', tree.bl_idname
outs = [n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput']
ins = [n for n in tree.nodes if n.bl_idname == 'NodeGroupInput']
assert len(ins) == 1 and len(outs) == 1, (len(ins), len(outs))
# Exactamente un output activo: dos activos son un estado ambiguo.
assert sum(1 for n in outs if n.is_active_output) == 1
```
