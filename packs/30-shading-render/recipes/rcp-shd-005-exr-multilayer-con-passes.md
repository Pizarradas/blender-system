---
id: RCP-SHD-005
kind: recipe
title: Salida EXR multilayer con passes y árbol de compositing mínimo
pack: SHD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
inputs: ["passes: list[str]", "filepath: str", "cryptomatte: bool"]
outputs: ["EXR multilayer con los passes activados", "árbol de compositing asignado según versión"]
idempotent: true
destructive: false
cost: medium
requires: ["BKB-SHD-L2-010", "BKB-SHD-L3-013"]
tags: ["passes", "exr", "compositing", "view-layer", "version"]
verification: ["V-RENDER", "V-NODE"]
sources:
  - https://docs.blender.org/api/current/bpy.types.ViewLayer.html
  - https://docs.blender.org/api/current/bpy.types.ImageFormatSettings.html
  - https://developer.blender.org/docs/release_notes/5.0/python_api/
  - https://docs.blender.org/manual/en/latest/render/color_management.html
---

# Salida EXR multilayer con passes y árbol de compositing mínimo

## Objetivo
Entregar un EXR multilayer con los passes necesarios para comp (combined, depth, normal, cryptomatte)
y un árbol de compositing válido en la versión en uso.

## Criterio de aceptación
- `image_settings.file_format == 'OPEN_EXR_MULTILAYER'` y, en 5.x, `media_type == 'MULTI_LAYER_IMAGE'`.
- Los `use_pass_*` pedidos están en `True` en el view layer activo.
- El árbol de compositing está asignado al lugar correcto según versión y su salida está conectada.
- El archivo escrito existe y pesa más que el PNG equivalente (los datos lineales no se comprimen igual).

## Precondiciones
- Cámara asignada y motor elegido; los passes de componentes de luz requieren Cycles.
- Ningún material con `surface_render_method = 'BLENDED'` si se necesitan passes fiables en EEVEE.

## Procedimiento
```python
import bpy, os

DEFAULT_PASSES = ["use_pass_combined", "use_pass_z", "use_pass_normal", "use_pass_position"]

def setup_exr_passes(passes=None, filepath="//render/BKB_beauty_####", cryptomatte=True):
    # 1. PROBE
    scene = bpy.context.scene
    vl = bpy.context.view_layer
    passes = passes or DEFAULT_PASSES
    unknown = [p for p in passes if not hasattr(vl, p)]
    assert not unknown, f"passes inexistentes en esta versión: {unknown}"
    blended = [m.name for m in bpy.data.materials
               if getattr(m, "surface_render_method", "DITHERED") == "BLENDED"]

    # 2. ACT
    for p in passes:
        setattr(vl, p, True)
    if cryptomatte:
        vl.use_pass_cryptomatte_object = True
        vl.use_pass_cryptomatte_material = True
        vl.use_pass_cryptomatte_levels = 6

    im = scene.render.image_settings
    if hasattr(im, "media_type"):
        im.media_type = "MULTI_LAYER_IMAGE"        # antes de file_format
    im.file_format = "OPEN_EXR_MULTILAYER"
    im.color_depth = "16"
    im.exr_codec = "ZIP"
    scene.render.filepath = filepath

    if hasattr(scene, "compositing_node_group"):   # 5.0+
        tree = scene.compositing_node_group or bpy.data.node_groups.new("BKB_Comp",
                                                                       "CompositorNodeTree")
        scene.compositing_node_group = tree
        rl = next((n for n in tree.nodes if n.bl_idname == "CompositorNodeRLayers"), None) \
             or tree.nodes.new("CompositorNodeRLayers")
        gout = next((n for n in tree.nodes if n.bl_idname == "NodeGroupOutput"), None) \
               or tree.nodes.new("NodeGroupOutput")
        if "Image" not in [i.name for i in tree.interface.items_tree if i.item_type == "SOCKET"]:
            tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        if not gout.inputs["Image"].is_linked:
            tree.links.new(gout.inputs["Image"], rl.outputs["Image"])
        out_node = gout
    else:                                          # 4.5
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

    # 3. VERIFY
    assert all(getattr(vl, p) for p in passes)
    assert im.file_format == "OPEN_EXR_MULTILAYER"
    assert out_node.inputs["Image"].is_linked
    return {"passes": passes, "blended_materials": blended, "tree": tree.name}

info = setup_exr_passes()
print(info)   # `blended_materials` no aparecerá correctamente en los passes de EEVEE
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Formato multilayer | V-RENDER | `file_format`/`media_type` coherentes |
| Passes activos | V-RENDER | `getattr(vl, p) is True` para cada pass |
| Comp con salida | V-NODE | `out_node.inputs["Image"].is_linked` |
| Archivo escrito | V-RENDER | tras renderizar, `os.path.isfile` y tamaño > 0 |
| Materiales problemáticos declarados | INV-13 | lista `blended_materials` en el REPORT |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| `AttributeError: 'Scene' has no attribute 'node_tree'` | script de 4.x en 5.x | ramificar con `hasattr` (BKB-SHD-L3-013) |
| Formato revierte a PNG | `file_format` antes de `media_type` | fijar `media_type` primero |
| Capa `DiffCol` no encontrada | passes renombrados en 5.0 | usar `Diffuse Color`, `Material Index`, `Depth` |
| Huecos en Depth y máscaras | materiales `BLENDED` en EEVEE | pasarlos a `DITHERED` |
| EXR enorme | `color_depth='32'` y codec `NONE` | 16 bits + `ZIP` |
| Comp sin efecto | `use_compositing` desactivado | activarlo |

## Reversión
```python
for p in info["passes"]:
    if p != "use_pass_combined":
        setattr(bpy.context.view_layer, p, False)
if hasattr(bpy.context.scene, "compositing_node_group"):
    bpy.context.scene.compositing_node_group = None
else:
    bpy.context.scene.use_nodes = False
```
