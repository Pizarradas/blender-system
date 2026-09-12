---
id: BKB-GEO-L2-005
title: Asigna el node group a un modifier de tipo NODES de forma idempotente
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, modifier, python]
requires: [BKB-GEO-L1-002]
conflicts_with: []
superseded_by: ""
tags: [modifier, NODES, node_group, idempotencia]
verification: [V-MOD, V-NODE]
sources:
  - https://docs.blender.org/api/current/bpy.types.ObjectModifiers.html
  - https://docs.blender.org/api/current/bpy.types.NodesModifier.html
  - https://docs.blender.org/api/current/bpy_types_enum_items/object_modifier_type_items.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/geometry_nodes.html
---

# El node group se asigna a un modifier `NODES`

## Norma

Crea el modifier con `obj.modifiers.new(name, type='NODES')` y asignale `mod.node_group = tree`.
Antes de crear, reutiliza el modifier existente que ya apunte a ese arbol: ejecutar el script dos
veces no debe dejar dos modificadores.

## Motivo

`ObjectModifiers.new(name, type)` toma el enum de tipos de modificador, donde el valor para Geometry
Nodes es `NODES`
([object_modifier_type_items](https://docs.blender.org/api/current/bpy_types_enum_items/object_modifier_type_items.html)).
El modifier creado así nace **sin** `node_group`: hasta que se asigna, el objeto evalua sin cambios.
No hay relación implicita entre crear un `GeometryNodeTree` en `bpy.data` y que alguien lo use; un
arbol sin modifier que lo referencie queda con `users == 0` y desaparece al guardar y reabrir. La
vía por datos evita `bpy.ops.object.modifier_add`, que depende del objeto activo y del contexto
(`INV-02`), y permite controlar el nombre y la posición en el stack.

## Procedimiento

```python
import bpy

def ensure_nodes_modifier(obj, tree, name="GeometryNodes"):
    mod = next((m for m in obj.modifiers
                if m.type == 'NODES' and m.node_group == tree), None)
    if mod is None:
        mod = obj.modifiers.get(name)
        if mod is not None and mod.type != 'NODES':
            raise TypeError(f"{obj.name}: el modifier {name!r} ya existe y es {mod.type}")
        if mod is None:
            mod = obj.modifiers.new(name=name, type='NODES')
        mod.node_group = tree
    return mod

obj = bpy.data.objects["Suelo"]
tree = bpy.data.node_groups["GN_Demo"]
mod = ensure_nodes_modifier(obj, tree)
```

## Verificación

```python
import bpy

obj = bpy.data.objects["Suelo"]
tree = bpy.data.node_groups["GN_Demo"]
mods = [m for m in obj.modifiers if m.type == 'NODES' and m.node_group == tree]
# 1. Exactamente uno: la segunda ejecucion no duplico nada.
assert len(mods) == 1, [m.name for m in obj.modifiers]
mod = mods[0]
assert mod.show_viewport and mod.show_render
# 2. El arbol tiene usuario real, asi que persiste al guardar.
assert tree.users >= 1
# 3. El resultado evaluado se puede construir sin excepcion (V-NODE).
dg = bpy.context.evaluated_depsgraph_get()
ev = obj.evaluated_get(dg)
me = ev.to_mesh()
try:
    assert me is not None
finally:
    ev.to_mesh_clear()
```
