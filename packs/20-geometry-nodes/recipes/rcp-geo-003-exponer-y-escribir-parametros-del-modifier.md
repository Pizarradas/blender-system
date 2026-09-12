---
id: RCP-GEO-003
kind: recipe
title: Exponer parámetros del node group y escribirlos desde Python en 4.5 y en 5.2
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: [node_group, modifier, valores]
outputs: [parámetros escritos, mapa de identificadores]
idempotent: true
destructive: false
cost: low
requires: [BKB-GEO-L1-003, BKB-GEO-L2-006]
tags: [modifier, identifier, properties, version-compat, atributos]
verification: [V-MOD]
sources:
  - https://developer.blender.org/docs/release_notes/5.2/python_api/
  - https://docs.blender.org/api/current/bpy.types.NodeTreeInterfaceSocketFloat.html
  - https://docs.blender.org/api/current/bpy.types.NodesModifier.html
  - https://docs.blender.org/api/current/bpy.types.NodeTreeInterfaceSocket.html
---

# Exponer y escribir parámetros del modifier

## Objetivo

Declarar parámetros de usuario en la interface del grupo (con rango y valor por defecto) y
escribirlos desde Python con el API correcto de la versión en ejecución, incluyendo el caso de
alimentar un parámetro desde un named attribute.

## Criterio de aceptación

- Cada parámetro expuesto tiene `default_value`, `min_value` y `max_value` declarados.
- El valor escrito se lee de vuelta por `identifier` y coincide.
- `mod.is_input_visible(identifier)` es `True` para los parámetros expuestos al usuario.
- El código no usa el nombre visible del socket como clave del modifier.

## Precondiciones

- Existe el node group con su modifier asignado (`RCP-GEO-001`).
- Se conoce la versión: `bpy.app.version >= (5, 2, 0)` cambia el API de escritura.

## Procedimiento

```python
import bpy

GROUP_NAME, OBJ_NAME = "GN_Scatter", "Suelo"
tree = bpy.data.node_groups[GROUP_NAME]
obj = bpy.data.objects[OBJ_NAME]
mod = next(m for m in obj.modifiers if m.type == 'NODES' and m.node_group == tree)
NEW_API = bpy.app.version >= (5, 2, 0) and hasattr(mod, "properties")

# 1. PROBE — mapa nombre -> identifier (la clave real del modifier)
ids = {i.name: i.identifier
       for i in tree.interface.items_tree
       if i.item_type == 'SOCKET' and i.in_out == 'INPUT'}
print(ids)

# 2. ACT — declarar rangos y escribir valores
def ensure_float_socket(tree, name, default, lo, hi):
    sock = next((i for i in tree.interface.items_tree
                 if i.item_type == 'SOCKET' and i.in_out == 'INPUT' and i.name == name), None)
    if sock is None:
        sock = tree.interface.new_socket(name, in_out='INPUT', socket_type='NodeSocketFloat')
    sock.default_value, sock.min_value, sock.max_value = default, lo, hi
    return sock

scale = ensure_float_socket(tree, "Scale", 1.0, 0.01, 100.0)
scale.hide_in_modifier = False            # visible para el usuario
ids[scale.name] = scale.identifier

def set_value(mod, identifier, value):
    if NEW_API:
        mod.properties.inputs[identifier].value = value
    else:
        mod[identifier] = value

def set_from_attribute(mod, identifier, attribute_name):
    if NEW_API:
        p = mod.properties.inputs[identifier]
        p.type = "ATTRIBUTE"
        p.attribute_name = attribute_name
    else:
        mod[f"{identifier}_use_attribute"] = True
        mod[f"{identifier}_attribute_name"] = attribute_name

def get_value(mod, identifier):
    return mod.properties.inputs[identifier].value if NEW_API else mod[identifier]

set_value(mod, ids["Density"], 12.0)
set_value(mod, ids["Scale"], 0.75)
set_from_attribute(mod, ids["Density"], "gn_density_map")   # opcional

# 3. VERIFY
obj.update_tag()
bpy.context.view_layer.update()
assert abs(get_value(mod, ids["Scale"]) - 0.75) < 1e-6
assert mod.is_input_visible(ids["Scale"])
assert len(mod.node_warnings) == 0, [w.message for w in mod.node_warnings]
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| Valor persistido por identifier | V-MOD | `get_value(mod, ids["Scale"]) == 0.75` |
| Rango declarado | V-MOD | `(min_value, max_value) == (0.01, 100.0)` |
| Socket visible en el modifier | V-MOD | `mod.is_input_visible(identifier)` |
| Sin claves basura | V-MOD | ninguna clave del modifier con el nombre visible del socket |
| Sin avisos | V-NODE | `len(mod.node_warnings) == 0` |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| El valor escrito no afecta al resultado | Se usó el nombre visible como clave | Escribir por `identifier` |
| `KeyError` al leer `mod["Socket_2"]` en 5.2 | El acceso antiguo no está garantizado en 5.2 | Ramificar con `bpy.app.version` y usar `mod.properties.inputs` |
| El atributo no se aplica | Falta `type = "ATTRIBUTE"` (5.2) o `_use_attribute` (4.5) | Usar `set_from_attribute` |
| `AttributeError: min_value` | El socket no es numérico | `min_value`/`max_value` solo existen en subtipos numéricos |

## Reversión

```python
import bpy
# Restaurar el valor por defecto declarado en la interface.
sock = next(i for i in tree.interface.items_tree
            if i.item_type == 'SOCKET' and i.in_out == 'INPUT' and i.name == "Scale")
set_value(mod, sock.identifier, sock.default_value)
```
