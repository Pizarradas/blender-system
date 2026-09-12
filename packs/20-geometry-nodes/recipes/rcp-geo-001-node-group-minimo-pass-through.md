---
id: RCP-GEO-001
kind: recipe
title: Node group mínimo pass-through asignado a un modifier NODES, idempotente
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: [nombre_del_objeto, nombre_del_node_group]
outputs: [GeometryNodeTree, NodesModifier]
idempotent: true
destructive: false
cost: low
requires: [BKB-GEO-L1-002, BKB-GEO-L1-003, BKB-GEO-L2-004, BKB-GEO-L2-005]
tags: [node-group, modifier, andamiaje, idempotencia]
verification: [V-NODE, V-MOD]
sources:
  - https://docs.blender.org/api/current/bpy.types.BlendDataNodeTrees.html
  - https://docs.blender.org/api/current/bpy.types.NodeTreeInterface.html
  - https://docs.blender.org/api/current/bpy.types.ObjectModifiers.html
  - https://docs.blender.org/api/current/bpy.types.NodesModifier.html
---

# Node group mínimo pass-through

## Objetivo

Crear el andamiaje correcto de un `GeometryNodeTree` —interface, `Group Input`, `Group Output`, link
de geometría— y colgarlo de un modifier `NODES` del objeto, de forma que ejecutar el script dos
veces no duplique nada.

## Criterio de aceptación

- `bpy.data.node_groups[name].bl_idname == 'GeometryNodeTree'`.
- La interface tiene exactamente un socket `INPUT` y uno `OUTPUT` de tipo `NodeSocketGeometry`.
- El objeto tiene exactamente un modifier de `type == 'NODES'` cuyo `node_group` es ese árbol.
- La geometría evaluada del objeto tiene el mismo número de vértices que la original (pass-through).

## Precondiciones

- El objeto existe y es de tipo `MESH`.
- Blender 4.5 LTS o superior (la interface API exige 4.0+).

## Procedimiento

```python
import bpy

OBJ_NAME = "Suelo"
GROUP_NAME = "GN_PassThrough"

# 1. PROBE — lectura, sin mutación
obj = bpy.data.objects.get(OBJ_NAME)
assert obj is not None and obj.type == 'MESH', OBJ_NAME
before_verts = len(obj.data.vertices)
existing = bpy.data.node_groups.get(GROUP_NAME)
assert existing is None or existing.bl_idname == 'GeometryNodeTree'

# 2. ACT — mutación mínima, idempotente
tree = existing or bpy.data.node_groups.new(GROUP_NAME, type='GeometryNodeTree')

def ensure_socket(tree, name, in_out, socket_type):
    for item in tree.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == in_out and item.name == name:
            return item
    return tree.interface.new_socket(name, in_out=in_out, socket_type=socket_type)

ensure_socket(tree, "Geometry", 'INPUT', 'NodeSocketGeometry')
ensure_socket(tree, "Geometry", 'OUTPUT', 'NodeSocketGeometry')

def ensure_node(tree, idname, location):
    node = next((n for n in tree.nodes if n.bl_idname == idname), None)
    if node is None:
        node = tree.nodes.new(idname)
        node.location = location
    return node

n_in = ensure_node(tree, 'NodeGroupInput', (-300, 0))
n_out = ensure_node(tree, 'NodeGroupOutput', (300, 0))
n_out.is_active_output = True

if not n_out.inputs[0].is_linked:
    tree.links.new(n_in.outputs[0], n_out.inputs[0])   # salida primero, entrada después

mod = next((m for m in obj.modifiers if m.type == 'NODES' and m.node_group == tree), None)
if mod is None:
    mod = obj.modifiers.get("GeometryNodes") or obj.modifiers.new("GeometryNodes", 'NODES')
    mod.node_group = tree

# 3. VERIFY
obj.update_tag()
bpy.context.view_layer.update()
assert len(mod.node_warnings) == 0, [w.message for w in mod.node_warnings]
socks = [i for i in tree.interface.items_tree if i.item_type == 'SOCKET']
assert sum(1 for s in socks if s.in_out == 'INPUT') == 1
assert sum(1 for s in socks if s.in_out == 'OUTPUT') == 1
assert len([m for m in obj.modifiers if m.type == 'NODES' and m.node_group == tree]) == 1

dg = bpy.context.evaluated_depsgraph_get()
ev = obj.evaluated_get(dg)
me = ev.to_mesh()
try:
    assert len(me.vertices) == before_verts, (len(me.vertices), before_verts)
finally:
    ev.to_mesh_clear()
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| El árbol existe y es de geometría | V-NODE | `bl_idname == 'GeometryNodeTree'` |
| `Group Output` activo y enlazado | V-NODE | `inputs[0].is_linked` y un único `is_active_output` |
| Sin avisos del modifier | V-NODE | `len(mod.node_warnings) == 0` |
| Un solo modifier `NODES` con ese árbol | V-MOD | lista de longitud 1 |
| Pass-through real | V-GEO | vértices evaluados == vértices originales |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| El objeto desaparece del viewport | El `Group Output` no recibe geometría | Enlazar `Group Input` → `Group Output` |
| `AttributeError: 'GeometryNodeTree' object has no attribute 'inputs'` | Código de 3.x | Usar `tree.interface.new_socket` (`BKB-GEO-L1-003`) |
| Segunda ejecución crea `GeometryNodes.001` | Se llamó a `modifiers.new` sin comprobar | Reutilizar el modifier que ya apunta al árbol |

## Reversión

```python
import bpy
obj = bpy.data.objects["Suelo"]
for m in [m for m in obj.modifiers if m.type == 'NODES' and m.node_group and m.node_group.name == "GN_PassThrough"]:
    obj.modifiers.remove(m)
tree = bpy.data.node_groups.get("GN_PassThrough")
if tree and tree.users == 0:
    bpy.data.node_groups.remove(tree)
```
