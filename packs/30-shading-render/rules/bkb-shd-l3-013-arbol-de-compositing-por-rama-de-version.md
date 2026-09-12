---
id: BKB-SHD-L3-013
title: Crea el árbol de compositing según la rama de versión, no con scene.node_tree
pack: SHD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["Scene.compositing_node_group", "Scene.node_tree", "CompositorNodeRLayers", "CompositorNodeOutputFile"]
requires: []
conflicts_with: []
superseded_by: ""
tags: ["compositing", "version", "nodes", "output"]
verification: ["V-NODE", "V-RENDER"]
sources:
  - https://developer.blender.org/docs/release_notes/5.0/python_api/
  - https://docs.blender.org/api/current/bpy.types.CompositorNode.html
  - https://docs.blender.org/api/current/bpy.types.RenderSettings.html
---

# Crea el árbol de compositing según la rama de versión, no con scene.node_tree

## Norma
Detecta con `hasattr(scene, "compositing_node_group")`: en 5.x crea un `CompositorNodeTree` en
`bpy.data.node_groups`, asígnalo a `scene.compositing_node_group` y termina en un `NodeGroupOutput`
con un socket declarado en `tree.interface`; en 4.5 usa `scene.use_nodes` con `scene.node_tree` y
`CompositorNodeComposite`.

## Motivo
5.0 eliminó `Scene.node_tree`: el compositing pasó a ser un node group independiente y reutilizable, y
la salida final ya no es `CompositorNodeComposite` —esa clase no está registrada— sino el socket de
salida del grupo, que hay que crear explícitamente en la interfaz. Un script de 4.x falla con
`AttributeError` en 5.x, y uno escrito para 5.x deja el comp sin salida en 4.5. En la misma versión
cambió la API del File Output (`base_path`/`file_slots` → `directory`/`file_name`/`file_output_items`)
y varios nodos del compositor se sustituyeron por sus equivalentes de shader.

## Procedimiento
```python
import bpy

def ensure_comp(scene, name="BKB_Comp"):
    if hasattr(scene, "compositing_node_group"):                     # 5.0+
        tree = scene.compositing_node_group
        if tree is None:
            tree = bpy.data.node_groups.new(name, "CompositorNodeTree")
            scene.compositing_node_group = tree
        rl = next((n for n in tree.nodes if n.bl_idname == "CompositorNodeRLayers"), None) \
             or tree.nodes.new("CompositorNodeRLayers")
        gout = next((n for n in tree.nodes if n.bl_idname == "NodeGroupOutput"), None) \
               or tree.nodes.new("NodeGroupOutput")
        names = [i.name for i in tree.interface.items_tree if i.item_type == "SOCKET"]
        if "Image" not in names:
            tree.interface.new_socket(name="Image", in_out="OUTPUT",
                                      socket_type="NodeSocketColor")
        if not gout.inputs["Image"].is_linked:
            tree.links.new(gout.inputs["Image"], rl.outputs["Image"])
        out_node = gout
    else:                                                             # 4.5
        scene.use_nodes = True
        tree = scene.node_tree
        rl = next((n for n in tree.nodes if n.bl_idname == "CompositorNodeRLayers"), None) \
             or tree.nodes.new("CompositorNodeRLayers")
        comp = next((n for n in tree.nodes if n.bl_idname == "CompositorNodeComposite"), None) \
               or tree.nodes.new("CompositorNodeComposite")
        if not comp.inputs["Image"].is_linked:
            tree.links.new(rl.outputs["Image"], comp.inputs["Image"])
        out_node = comp
    scene.render.use_compositing = True
    return tree, rl, out_node

tree, rlayers, out_node = ensure_comp(bpy.context.scene)
```

## Verificación
```python
scene = bpy.context.scene
assert scene.render.use_compositing is True
if hasattr(scene, "compositing_node_group"):
    assert scene.compositing_node_group is tree
    assert tree.bl_idname == "CompositorNodeTree"
    assert out_node.bl_idname == "NodeGroupOutput" and out_node.inputs["Image"].is_linked
else:
    assert scene.node_tree is tree
    assert out_node.bl_idname == "CompositorNodeComposite" and out_node.inputs["Image"].is_linked
assert any(n.bl_idname == "CompositorNodeRLayers" for n in tree.nodes)
```
