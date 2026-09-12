---
id: BKB-SHD-L1-002
title: Garantiza node_tree y una salida de material conectada antes de tocar nodos
pack: SHD
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["Material.use_nodes", "Material.node_tree", "ShaderNodeOutputMaterial"]
requires: []
conflicts_with: []
superseded_by: ""
tags: ["material", "nodes", "version", "deprecation"]
verification: ["V-MAT", "V-NODE"]
sources:
  - https://docs.blender.org/api/current/bpy.types.Material.html
  - https://developer.blender.org/docs/release_notes/5.0/python_api/
---

# Garantiza node_tree y una salida de material conectada antes de tocar nodos

## Norma
Comprueba `material.node_tree` y crea/conecta un `ShaderNodeOutputMaterial` por su socket `Surface`;
usa `use_nodes = True` solo como fallback cuando `node_tree` sea `None`.

## Motivo
En 4.5 un material creado por API tiene `node_tree is None` hasta que se activa `use_nodes`, así que
acceder a `mat.node_tree.nodes` lanza `AttributeError`. En 5.0 `Material.use_nodes` está deprecado:
devuelve siempre `True`, asignarlo no tiene efecto y desaparece en 6.0 (igual para `World.use_nodes` y
`Scene.use_nodes`). Ramificar por número de versión es frágil; la guarda sobre `node_tree` funciona en
ambas ramas. Un árbol sin salida conectada renderiza negro sin emitir ningún error.

## Procedimiento
```python
import bpy

def ensure_material_tree(mat):
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True                      # 4.5: obligatorio · 5.x: no-op deprecado
    nt = mat.node_tree
    out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None)
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
    if not out.inputs["Surface"].is_linked:
        bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None) \
               or nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, out

mat = bpy.data.materials.get("BKB_Base") or bpy.data.materials.new("BKB_Base")
nt, out = ensure_material_tree(mat)
```

## Verificación
```python
assert mat.node_tree is not None
outs = [n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeOutputMaterial"]
assert len(outs) >= 1
assert any(o.inputs["Surface"].is_linked for o in outs)
```
