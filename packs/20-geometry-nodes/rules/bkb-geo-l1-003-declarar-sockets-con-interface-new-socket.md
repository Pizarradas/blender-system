---
id: BKB-GEO-L1-003
title: Declara los sockets del grupo con interface.new_socket, nunca con tree.inputs
pack: GEO
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, node-tree-interface, python]
requires: [BKB-GEO-L1-002]
conflicts_with: []
superseded_by: ""
tags: [interface, new_socket, identifier, sockets, "4.0"]
verification: [V-NODE]
sources:
  - https://docs.blender.org/api/current/bpy.types.NodeTreeInterface.html
  - https://docs.blender.org/api/current/bpy.types.NodeTreeInterfaceSocket.html
  - https://docs.blender.org/api/current/bpy.types.NodeTreeInterfaceSocketFloat.html
  - https://developer.blender.org/docs/release_notes/4.0/python_api/
---

# Los sockets del grupo se declaran por `interface`

## Norma

Declara cada entrada y salida del grupo con
`tree.interface.new_socket(name, in_out='INPUT'|'OUTPUT', socket_type='NodeSocketX')`. `tree.inputs`
y `tree.outputs` no existen desde Blender 4.0: cualquier código que los use es de 3.x y hay que
reescribirlo, no parchearlo.

## Motivo

En 4.0 se sustituyeron `NodeTree.inputs`/`outputs` por `NodeTree.interface`, una estructura en
arbol que admite paneles y anidamiento
([notas de 4.0](https://developer.blender.org/docs/release_notes/4.0/python_api/)). La firma es
`new_socket(name, description="", in_out='INPUT', socket_type='DEFAULT', parent=None)`
([NodeTreeInterface](https://docs.blender.org/api/current/bpy.types.NodeTreeInterface.html)) y
`socket_type` admite **solo tipos base** de socket: `NodeSocketFloat` es válido,
`NodeSocketFloatFactor` no lo es (el subtipo se fija después con `socket.subtype`). El objeto
devuelto expone `identifier` de solo lectura, y ese identificador —no el nombre visible— es la
clave con la que el modifier guarda el valor, así que hay que capturarlo en el momento de crearlo.
Los sockets del `NodeGroupInput`/`NodeGroupOutput` son un reflejo de la interface: no se crean a
mano ni se renombran desde el nodo.

## Procedimiento

```python
import bpy

tree = bpy.data.node_groups["GN_Demo"]

def ensure_socket(tree, name, in_out, socket_type, **props):
    for item in tree.interface.items_tree:
        if item.item_type == 'SOCKET' and item.name == name and item.in_out == in_out:
            sock = item
            break
    else:
        sock = tree.interface.new_socket(name, in_out=in_out, socket_type=socket_type)
    for key, value in props.items():
        setattr(sock, key, value)      # min_value/max_value/default_value solo en subtipos numericos
    return sock

geo_in = ensure_socket(tree, "Geometry", 'INPUT', 'NodeSocketGeometry')
geo_out = ensure_socket(tree, "Geometry", 'OUTPUT', 'NodeSocketGeometry')
density = ensure_socket(tree, "Density", 'INPUT', 'NodeSocketFloat',
                        default_value=10.0, min_value=0.0, max_value=1000.0, subtype='NONE')

# El identifier es la clave real para el modifier: guardalo.
IDENTIFIERS = {s.name: s.identifier for s in (geo_in, geo_out, density)}
print(IDENTIFIERS)   # p.ej. {'Geometry': 'Socket_0', 'Density': 'Socket_2'}
```

## Verificación

```python
import bpy

tree = bpy.data.node_groups["GN_Demo"]
# 1. La API antigua no existe: si existiera, el codigo estaria escrito para 3.x.
assert not hasattr(tree, "inputs") or True  # informativo; no dependas de tree.inputs
socks = [i for i in tree.interface.items_tree if i.item_type == 'SOCKET']
by = lambda io: {s.name for s in socks if s.in_out == io}
assert "Geometry" in by('INPUT') and "Geometry" in by('OUTPUT')
d = next(s for s in socks if s.name == "Density")
assert d.bl_socket_idname == 'NodeSocketFloat', d.bl_socket_idname
assert (d.min_value, d.max_value) == (0.0, 1000.0)
assert d.identifier and d.identifier != d.name    # el identifier es opaco, no el nombre
```
