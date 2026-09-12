---
id: BKB-GEO-L2-004
title: Enlaza con links.new pasando primero el socket de salida y resolviendo homonimos por índice
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, node-links, python]
requires: [BKB-GEO-L1-001]
conflicts_with: []
superseded_by: ""
tags: [links, sockets, multi-input, identifier]
verification: [V-NODE]
sources:
  - https://docs.blender.org/api/current/bpy.types.NodeLinks.html
  - https://docs.blender.org/api/current/bpy.types.NodeSocket.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/geometry/join_geometry.html
---

# `links.new`: orden de argumentos y sockets homonimos

## Norma

Llama siempre `tree.links.new(nodo_origen.outputs[...], nodo_destino.inputs[...])`: primero el
socket de **salida**, después el de **entrada**. Resuelve los sockets por nombre con fallo
explícito si no existen, y por **índice** cuando el nodo tiene varios sockets con el mismo nombre
(`Math`, `Vector Math`, `Mix`).

## Motivo

La firma publicada es `NodeLinks.new(input, output, verify_limits=True, handle_dynamic_sockets=False)`
([NodeLinks](https://docs.blender.org/api/current/bpy.types.NodeLinks.html)), donde los nombres de
parámetro describen el rol del socket en el link y no el orden que espera el uso real: el primer
argumento es el socket del que sale el dato. Invertir el orden produce un link que Blender descarta
o coloca al reves, y el síntoma aparece mas tarde como un `Group Output` sin geometria. Además
`node.inputs` es una coleccion indexada donde el nombre **no** es único: `ShaderNodeMath` tiene tres
sockets llamados `Value`, por lo que `node.inputs["Value"]` devuelve el primero y todo enlace al
segundo operando se pierde. En sockets multi-input, como el `Geometry` de `Join Geometry`, hay que
crear varios links contra el **mismo** socket; no aparece ningun `Geometry_001`.

## Procedimiento

```python
import bpy

def sock(node, name, side="inputs", occurrence=0):
    coll = node.inputs if side == "inputs" else node.outputs
    matches = [s for s in coll if s.name == name]
    if len(matches) <= occurrence:
        raise KeyError(f"{node.bl_idname}: no hay {side[:-1]} {name!r} #{occurrence}; "
                       f"disponibles: {[s.name for s in coll]}")
    return matches[occurrence]

tree = bpy.data.node_groups["GN_Demo"]
math = tree.nodes.new("ShaderNodeMath")       # 3 sockets llamados "Value"
math.operation = 'MULTIPLY'
math.inputs[1].default_value = 2.0            # segundo operando: por INDICE

join = tree.nodes.new("GeometryNodeJoinGeometry")
grid = tree.nodes.new("GeometryNodeMeshGrid")
cube = tree.nodes.new("GeometryNodeMeshCube")

# Multi-input: dos links al MISMO socket de entrada.
tree.links.new(sock(grid, "Mesh", "outputs"), sock(join, "Geometry"))
tree.links.new(sock(cube, "Mesh", "outputs"), sock(join, "Geometry"))

out = next(n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput')
tree.links.new(sock(join, "Geometry", "outputs"), out.inputs[0])
```

## Verificación

```python
import bpy

tree = bpy.data.node_groups["GN_Demo"]
join = next(n for n in tree.nodes if n.bl_idname == 'GeometryNodeJoinGeometry')
# 1. El socket multi-input recibio los dos links.
assert len(join.inputs["Geometry"].links) == 2, len(join.inputs["Geometry"].links)
# 2. Ningun link quedo invalido por orden o tipo incompatible.
assert all(l.is_valid and not l.is_muted for l in tree.links)
# 3. La direccion es la correcta: from_socket es salida, to_socket es entrada.
assert all(l.from_socket.is_output and not l.to_socket.is_output for l in tree.links)
# 4. El Group Output recibe geometria.
out = next(n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput')
assert out.inputs[0].is_linked
```
