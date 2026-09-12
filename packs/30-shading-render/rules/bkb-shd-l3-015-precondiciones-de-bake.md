---
id: BKB-SHD-L3-015
title: Verifica UV, nodo de imagen activo y margen antes de hornear, y guarda el resultado
pack: SHD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["bpy.ops.object.bake", "BakeSettings", "Image.save", "ShaderNodeTexImage"]
requires: ["BKB-SHD-L1-001", "BKB-SHD-L2-006"]
conflicts_with: []
superseded_by: ""
tags: ["bake", "uv", "textures", "cycles"]
verification: ["V-MAT", "V-RENDER"]
sources:
  - https://docs.blender.org/manual/en/latest/render/cycles/baking.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/api/current/bpy.types.BakeSettings.html
---

# Verifica UV, nodo de imagen activo y margen antes de hornear, y guarda el resultado

## Norma
Antes de `bpy.ops.object.bake`: motor `CYCLES`, objeto malla activo y seleccionado, al menos un UV
map, un `ShaderNodeTexImage` **activo** con imagen de tamaño no nulo, y `margin`/`margin_type` pasados
explícitamente. Después: guarda o empaqueta la imagen.

## Motivo
El bake usa los ajustes de Cycles y no funciona con otro motor activo. Escribe en el nodo de textura
de imagen **activo** del material del destino: si hay varios y el activo no es el previsto, el bake
sobrescribe la textura equivocada. `margin_type` tiene defaults distintos según la vía de entrada
—`'ADJACENT_FACES'` en `BakeSettings` y `'EXTEND'` en el operador—, así que omitirlo hace que el
resultado dependa de por dónde se llame. Sin margen suficiente aparecen costuras negras al mipmapear.
Y el resultado del bake vive solo en memoria (`image.is_dirty == True`): cerrar sin `save()` ni
`pack()` lo pierde sin ningún aviso.

## Procedimiento
```python
import bpy, os

def bake_to_image(obj, mat, name, bake_type="DIFFUSE", size=2048, margin=16):
    scene = bpy.context.scene
    assert scene.render.engine == "CYCLES", "el bake requiere CYCLES"
    assert obj.type == "MESH" and obj.data.uv_layers, "hace falta malla con UV map"
    assert size <= 4096, "GOV-005: por encima de 4096 declara el coste y pide confirmación"

    img = bpy.data.images.get(name) or bpy.data.images.new(name, width=size, height=size)
    img.colorspace_settings.name = "Non-Color" if bake_type in {"NORMAL", "ROUGHNESS"} else "sRGB"

    nt = mat.node_tree
    tex = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeTexImage" and n.image is img), None) \
          or nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.nodes.active = tex                      # el bake escribe en el nodo ACTIVO

    with bpy.context.temp_override(active_object=obj, selected_objects=[obj]):
        bpy.ops.object.bake(type=bake_type, width=size, height=size,
                            margin=margin, margin_type="EXTEND",
                            target="IMAGE_TEXTURES", use_clear=True)

    img.filepath_raw = f"//bake/{name}.png"
    img.file_format = "PNG"
    os.makedirs(os.path.dirname(bpy.path.abspath(img.filepath_raw)), exist_ok=True)
    img.save()
    return img

img = bake_to_image(obj, mat, "BKB_Bake_Diffuse", "DIFFUSE", 2048, 16)
```

## Verificación
```python
assert img.size[0] == 2048 and img.size[1] == 2048
assert img.has_data
assert not img.is_dirty, "el bake no se guardó en disco"
assert os.path.isfile(bpy.path.abspath(img.filepath_raw))
assert os.path.getsize(bpy.path.abspath(img.filepath_raw)) > 0
assert mat.node_tree.nodes.active.image is img
```
