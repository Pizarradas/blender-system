---
id: BKB-GEO-L1-001
title: Verifica el bl_idname contra el registro antes de llamar a nodes.new
pack: GEO
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, node-tree, python]
requires: []
conflicts_with: []
superseded_by: ""
tags: [bl_idname, nodes-new, registro, versión]
verification: [V-NODE]
sources:
  - https://docs.blender.org/api/current/bpy.types.Nodes.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNode.html
  - https://docs.blender.org/api/current/bpy.types.FunctionNode.html
  - https://docs.blender.org/api/current/bpy.types.bpy_struct.html
---

# Verifica el `bl_idname` antes de crear el nodo

## Norma

Antes de cualquier `nodes.new(type=...)`, comprueba que la cadena existe en el registro de la
versión en ejecución (`hasattr(bpy.types, idname)` o `bpy.types.bl_rna_get_subclass_py(idname)`)
y detente con un error explícito si no existe. No escribas `bl_idname` de memoria: usa
`data/nodes-catalog.yaml`.

## Motivo

`Nodes.new` recibe el `bl_idname` de la clase RNA, que la propia documentación distingue de
`node.type`: *"should be same as node.bl_idname, not node.type"*
([bpy.types.Nodes](https://docs.blender.org/api/current/bpy.types.Nodes.html)). Un nombre
inexistente no produce un nodo silenciosamente vacío: lanza excepción a mitad de la construcción
y deja el arbol a medio montar, con nodos y links parciales que el resto del script ya asume
creados. Además el nombre no es estable ni predecible: los nodos de matemáticas son `ShaderNode*`,
los de campo escalar `FunctionNode*`, el de transformar geometria es `GeometryNodeTransform` (no
`...TransformGeometry`) y el de borrar un atributo es `GeometryNodeRemoveAttribute` (no
`...RemoveNamedAttribute`). Entre 4.5 y 5.2 hay 56 clases nuevas y cinco renombradas
(`GeometryNodeClosureInput` -> `NodeClosureInput`, etc.), así que una cadena válida en una versión
puede no existir en la otra.

## Procedimiento

```python
import bpy

def node_class_exists(idname: str) -> bool:
    # Registro RNA de la version en ejecucion.
    return bpy.types.bl_rna_get_subclass_py(idname) is not None or hasattr(bpy.types, idname)

def new_node(tree, idname, *, label=None, location=(0, 0)):
    if not node_class_exists(idname):
        raise ValueError(
            f"bl_idname {idname!r} no existe en Blender {bpy.app.version_string}. "
            f"Consulta data/nodes-catalog.yaml antes de reintentar."
        )
    node = tree.nodes.new(type=idname)
    if label:
        node.label = label
    node.location = location
    return node

# Comprobacion previa en lote: falla antes de crear nada.
REQUIRED = [
    "GeometryNodeSetPosition",
    "GeometryNodeInstanceOnPoints",
    "GeometryNodeDistributePointsOnFaces",
    "ShaderNodeMath",              # los nodos Math NO son GeometryNode*
    "FunctionNodeRandomValue",     # Random Value tampoco
]
missing = [n for n in REQUIRED if not node_class_exists(n)]
if missing:
    raise RuntimeError(f"Nodos no disponibles en esta version: {missing}")
```

## Verificación

```python
import bpy

tree = bpy.data.node_groups["GN_Demo"]
created = {n.bl_idname for n in tree.nodes}
# 1. Todo lo que pedi existe realmente en el arbol.
assert set(REQUIRED).issubset(created), set(REQUIRED) - created
# 2. Ningun nodo quedo como tipo desconocido tras recargar el fichero.
assert all(n.bl_idname != "NodeUndefined" for n in tree.nodes), \
    [n.name for n in tree.nodes if n.bl_idname == "NodeUndefined"]
```
