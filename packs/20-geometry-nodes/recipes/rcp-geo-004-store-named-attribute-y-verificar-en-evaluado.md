---
id: RCP-GEO-004
kind: recipe
title: Escribir un named attribute desde el árbol y verificarlo sobre el objeto evaluado
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: [objeto, nombre_de_atributo, data_type, domain]
outputs: [atributo en la geometría evaluada]
idempotent: true
destructive: false
cost: low
requires: [BKB-GEO-L2-007, BKB-GEO-L2-008]
tags: [attributes, store-named-attribute, depsgraph, verificacion]
verification: [V-GEO, V-NODE]
sources:
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeStoreNamedAttribute.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/attribute/store_named_attribute.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/attributes_reference.html
  - https://docs.blender.org/manual/en/latest/editors/spreadsheet.html
---

# Named attribute escrito por nodos y verificado en el evaluado

## Objetivo

Escribir un atributo con nombre (`gn_height`, float, dominio `POINT`) calculado en el árbol y
comprobar su existencia, tipo, dominio y rango de valores leyendo el objeto **evaluado**, sin abrir
el spreadsheet.

## Criterio de aceptación

- `ev.data.attributes["gn_height"]` existe con `data_type == 'FLOAT'` y `domain == 'POINT'`.
- El atributo no existe en el dato original del objeto (el efecto vive en el evaluado).
- Los valores leídos coinciden con la coordenada Z de los vértices evaluados, con tolerancia 1e-5.

## Precondiciones

- El objeto es una malla con vértices.
- El nombre no colisiona con un built-in, un nombre reservado, un vertex group ni un UV map.

## Procedimiento

```python
import bpy

OBJ_NAME, GROUP_NAME, ATTR = "Suelo", "GN_Height", "gn_height"

# 1. PROBE
obj = bpy.data.objects[OBJ_NAME]
assert obj.type == 'MESH' and len(obj.data.vertices) > 0
taken = {a.name for a in obj.data.attributes} | {g.name for g in obj.vertex_groups}
assert ATTR not in taken, f"{ATTR} ya existe en el objeto"

# 2. ACT
tree = bpy.data.node_groups.get(GROUP_NAME) or \
       bpy.data.node_groups.new(GROUP_NAME, type='GeometryNodeTree')
tree.nodes.clear(); tree.interface.clear()
tree.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
tree.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

n_in = tree.nodes.new('NodeGroupInput');  n_in.location = (-600, 0)
n_out = tree.nodes.new('NodeGroupOutput'); n_out.location = (400, 0)
pos = tree.nodes.new('GeometryNodeInputPosition'); pos.location = (-400, -200)
sep = tree.nodes.new('ShaderNodeSeparateXYZ');     sep.location = (-200, -200)
store = tree.nodes.new('GeometryNodeStoreNamedAttribute'); store.location = (100, 0)
store.data_type = 'FLOAT'     # tipo primero: cambia el socket Value
store.domain = 'POINT'
store.inputs["Name"].default_value = ATTR

L = tree.links.new
L(n_in.outputs["Geometry"], store.inputs["Geometry"])
L(pos.outputs["Position"], sep.inputs[0])
L(sep.outputs["Z"], store.inputs["Value"])
L(store.outputs["Geometry"], n_out.inputs["Geometry"])

mod = next((m for m in obj.modifiers if m.type == 'NODES' and m.node_group == tree), None)
if mod is None:
    mod = obj.modifiers.new("GN_Height", 'NODES')
    mod.node_group = tree

# 3. VERIFY — siempre sobre el objeto evaluado
obj.update_tag()
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ev = obj.evaluated_get(dg)
attr = ev.data.attributes.get(ATTR)
assert attr is not None, [a.name for a in ev.data.attributes]
assert (attr.data_type, attr.domain) == ('FLOAT', 'POINT'), (attr.data_type, attr.domain)
vals = [d.value for d in attr.data]
zs = [v.co.z for v in ev.data.vertices]
assert len(vals) == len(zs)
assert max(abs(a - b) for a, b in zip(vals, zs)) < 1e-5
assert ATTR not in {a.name for a in obj.data.attributes}
assert len(mod.node_warnings) == 0, [w.message for w in mod.node_warnings]
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| Atributo presente en el evaluado | V-GEO | `ev.data.attributes[ATTR]` no es `None` |
| Tipo y dominio | V-GEO | `('FLOAT', 'POINT')` |
| Valores correctos | V-GEO | diferencia máxima con `co.z` < 1e-5 |
| El original intacto | V-GEO | `ATTR not in obj.data.attributes` |
| Sin avisos del modifier | V-NODE | colección vacía |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| El atributo vale 0 en todos los puntos | Se cambió `data_type` después de enlazar `Value` | Fijar `data_type` antes del link |
| `KeyError: 'Value'` | El socket cambia de nombre según el tipo en algunas versiones | Resolver con `node.inputs.get("Value")` y fallar con mensaje |
| El vertex group homónimo se corrompe | Colisión de nombres | Usar prefijo `gn_` y comprobar `vertex_groups` |
| No aparece nada en el spreadsheet | Se miró el dato original | Leer el objeto evaluado vía depsgraph |

## Reversión

```python
import bpy
obj = bpy.data.objects["Suelo"]
for m in [m for m in obj.modifiers if m.name == "GN_Height"]:
    obj.modifiers.remove(m)
```
