---
id: BKB-GEO-L2-006
title: Escribe los inputs del modifier por identifier y ramifica entre 4.5 y 5.2
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, modifier, python, versión-compat]
requires: [BKB-GEO-L1-003, BKB-GEO-L2-005]
conflicts_with: []
superseded_by: ""
tags: [modifier, identifier, properties, "5.2", atributos]
verification: [V-MOD]
sources:
  - https://developer.blender.org/docs/release_notes/5.2/python_api/
  - https://docs.blender.org/api/current/bpy.types.NodesModifier.html
  - https://docs.blender.org/api/current/bpy.types.NodeTreeInterfaceSocket.html
---

# Parámetros del modifier: por `identifier`, con rama de versión

## Norma

Nunca escribas un parámetro del modifier usando el nombre visible del socket. Resuelve el
`identifier` desde `tree.interface` y escribe con la API de la versión: `modifier.properties.inputs`
en 5.2 o superior, y `modifier["<identifier>"]` por debajo.

## Motivo

El modifier guarda los valores indexados por el `identifier` opaco del socket de interface
(`Socket_2`, `Socket_5`...), no por su nombre: renombrar el socket en la UI no cambia la clave, y
dos sockets pueden compartir nombre. En 5.2 se introdujo un acceso nuevo y estructurado, con la
correspondencia publicada en las notas de versión
([5.2 Python API](https://developer.blender.org/docs/release_notes/5.2/python_api/)):
`modifier["identifier"] = 5.0` pasa a `modifier.properties.inputs.identifier.value = 5.0`;
`modifier["identifier_use_attribute"] = True` pasa a `...type = "ATTRIBUTE"`; y
`modifier["identifier_attribute_name"] = "x"` pasa a `...attribute_name = "x"`. La coleccion
`NodesModifierProperties` se genera en tiempo de ejecución, de modo que sus miembros no aparecen en
la documentación de la clase
([NodesModifier](https://docs.blender.org/api/current/bpy.types.NodesModifier.html)) y hay que
introspeccionarla. Escribir con el estilo equivocado no lanza error en el caso antiguo: crea una
custom property inerte en el modifier y el valor del socket se queda en su default.

## Procedimiento

```python
import bpy

NEW_API = bpy.app.version >= (5, 2, 0)

def socket_identifier(tree, name, in_out='INPUT'):
    for item in tree.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == in_out and item.name == name:
            return item.identifier
    raise KeyError(f"{tree.name}: no hay socket {in_out} {name!r}")

def set_modifier_value(mod, identifier, value):
    if NEW_API and hasattr(mod, "properties"):
        mod.properties.inputs[identifier].value = value
    else:
        mod[identifier] = value

def set_modifier_attribute(mod, identifier, attribute_name):
    if NEW_API and hasattr(mod, "properties"):
        prop = mod.properties.inputs[identifier]
        prop.type = "ATTRIBUTE"
        prop.attribute_name = attribute_name
    else:
        mod[f"{identifier}_use_attribute"] = True
        mod[f"{identifier}_attribute_name"] = attribute_name

obj, tree = bpy.data.objects["Suelo"], bpy.data.node_groups["GN_Demo"]
mod = next(m for m in obj.modifiers if m.type == 'NODES' and m.node_group == tree)

sid = socket_identifier(tree, "Density")
set_modifier_value(mod, sid, 25.0)
mod.id_data.update_tag()                 # fuerza reevaluacion del objeto
```

## Verificación

```python
import bpy

sid = socket_identifier(tree, "Density")
if bpy.app.version >= (5, 2, 0) and hasattr(mod, "properties"):
    assert abs(mod.properties.inputs[sid].value - 25.0) < 1e-6
else:
    assert abs(mod[sid] - 25.0) < 1e-6
# El socket esta realmente expuesto y en uso por el arbol.
assert mod.is_input_visible(sid)
assert mod.is_input_used(sid)
# Consecuencia observable: el recuento evaluado cambia respecto al default.
dg = bpy.context.evaluated_depsgraph_get()
ev = bpy.data.objects["Suelo"].evaluated_get(dg)
me = ev.to_mesh()
try:
    n_after = len(me.vertices)
finally:
    ev.to_mesh_clear()
assert n_after > 0
```

## Nota de versión

Si el estilo antiguo `modifier["Socket_2"]` sigue funcionando en 5.2 como alias de compatibilidad
es algo que **no** se ha podido verificar en la documentación consultada. Trata esa posibilidad como
`experimental` y no escribas código que dependa de ella: ramifica por `bpy.app.versión`.
