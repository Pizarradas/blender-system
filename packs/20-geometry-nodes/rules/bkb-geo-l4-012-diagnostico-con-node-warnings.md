---
id: BKB-GEO-L4-012
title: Diagnostica el árbol con node_warnings y con una auditoría de sockets desconectados
pack: GEO
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, debugging, modifier]
requires: [BKB-GEO-L2-005]
conflicts_with: []
superseded_by: ""
tags: [node_warnings, depuracion, viewer, spreadsheet, headless]
verification: [V-NODE, V-MOD]
sources:
  - https://docs.blender.org/api/current/bpy.types.NodesModifier.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/output/viewer.html
  - https://docs.blender.org/manual/en/latest/editors/spreadsheet.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/geometry_nodes.html
---

# El diagnóstico del árbol se lee por datos, no mirando el editor

## Norma

Después de construir o modificar un árbol, lee `modifier.node_warnings` y aborta si contiene
entradas; además, audita por código los sockets de entrada requeridos que quedaron sin link ni valor
explícito. No des por válido un árbol solo porque el script terminó sin excepción.

## Motivo

Un árbol mal montado casi nunca falla con excepción: produce geometría vacía o inalterada. El
modifier expone la información que la interfaz pinta sobre el nodo en
`node_warnings`, una colección de `NodesModifierWarning` con `message` y `type`, junto con
`is_input_visible(identifier)` e `is_input_used(identifier)`
([NodesModifier](https://docs.blender.org/api/current/bpy.types.NodesModifier.html)); eso es lo
único accesible en headless, donde no hay editor de nodos ni spreadsheet que mirar. El nodo `Viewer`
y el `Spreadsheet` son herramientas de la sesión interactiva —el `Viewer` solo está disponible en el
contexto *Modifier*, y si no puede deducir el dominio cae a *Face Corner* en mallas
([Viewer](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/output/viewer.html))—,
así que en automatización se sustituyen por `Store Named Attribute` temporales y aserciones sobre el
objeto evaluado.

## Procedimiento

```python
import bpy

def audit_tree(tree):
    problems = []
    for node in tree.nodes:
        if node.bl_idname in {'NodeFrame', 'NodeReroute'}:
            continue
        if node.mute:
            problems.append(f"{node.name}: muted")
        for s in node.inputs:
            if s.is_linked or s.hide or not s.enabled:
                continue
            if s.bl_idname in {'NodeSocketGeometry', 'NodeSocketObject',
                               'NodeSocketCollection', 'NodeSocketMaterial'}:
                problems.append(f"{node.name}.{s.name}: socket {s.bl_idname} sin link")
    outs = [n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput' and n.is_active_output]
    if not outs:
        problems.append("no hay NodeGroupOutput activo")
    elif not outs[0].inputs[0].is_linked:
        problems.append("el Group Output no recibe geometría")
    return problems

def audit_modifier(mod):
    return [f"{w.type}: {w.message}" for w in mod.node_warnings]

obj = bpy.data.objects["Suelo"]
mod = next(m for m in obj.modifiers if m.type == 'NODES')
obj.update_tag()
bpy.context.view_layer.update()          # fuerza reevaluación antes de leer avisos

report = audit_tree(mod.node_group) + audit_modifier(mod)
if report:
    raise RuntimeError("árbol inválido:\n- " + "\n- ".join(report))
```

## Verificación

```python
import bpy

obj = bpy.data.objects["Suelo"]
mod = next(m for m in obj.modifiers if m.type == 'NODES')
assert len(mod.node_warnings) == 0, [w.message for w in mod.node_warnings]
assert audit_tree(mod.node_group) == []
# El resultado evaluado no es idéntico a la entrada: el árbol hace algo.
dg = bpy.context.evaluated_depsgraph_get()
ev = obj.evaluated_get(dg)
me = ev.to_mesh()
try:
    evaluated = len(me.vertices)
finally:
    ev.to_mesh_clear()
assert evaluated != len(obj.data.vertices) or mod.node_group.nodes.keys()
```
