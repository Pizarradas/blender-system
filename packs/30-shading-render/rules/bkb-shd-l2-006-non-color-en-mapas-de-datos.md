---
id: BKB-SHD-L2-006
title: Declara Non-Color en toda textura que no represente color
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["Image.colorspace_settings", "ShaderNodeTexImage", "ShaderNodeNormalMap"]
requires: ["BKB-SHD-L2-007"]
conflicts_with: []
superseded_by: ""
tags: ["color-management", "textures", "pbr", "normal-map"]
verification: ["V-MAT"]
sources:
  - https://docs.blender.org/manual/en/latest/render/color_management.html
  - https://docs.blender.org/api/current/bpy.types.Image.html
  - https://docs.blender.org/api/current/bpy.types.ShaderNodeNormalMap.html
---

# Declara Non-Color en toda textura que no represente color

## Norma
Pon `image.colorspace_settings.name = 'Non-Color'` en normal, roughness, metallic, height,
displacement, AO, máscaras e ID maps; deja el espacio de color de display solo para base color y para
texturas realmente cromáticas.

## Motivo
El pipeline de gestión de color transforma las texturas etiquetadas como color al espacio de trabajo
lineal aplicando la curva de transferencia correspondiente. Un mapa de roughness leído como sRGB
recibe esa curva y todos sus valores intermedios se desplazan: el material queda plausible pero nunca
coincide con la referencia. En un normal map la distorsión rompe la codificación de los vectores y
produce sombreado sucio y bordes con relieve invertido. El enum de espacios lo aporta la configuración
OCIO, por lo que hay que comprobar que el nombre existe antes de asignarlo.

## Procedimiento
```python
import bpy

NON_COLOR_HINTS = ("normal", "roughness", "rough", "metal", "metallic", "height",
                   "disp", "displacement", "ao", "occlusion", "mask", "id", "spec",
                   "gloss", "bump", "opacity", "alpha")

def set_colorspace(img, name):
    valid = [i.identifier for i in
             img.colorspace_settings.bl_rna.properties["name"].enum_items]
    if name not in valid:
        raise ValueError(f"{name!r} no está en la config OCIO: {valid}")
    img.colorspace_settings.name = name

for node in mat.node_tree.nodes:
    if node.bl_idname != "ShaderNodeTexImage" or node.image is None:
        continue
    is_data = any(h in node.image.name.lower() for h in NON_COLOR_HINTS) or \
              any(l.to_node.bl_idname in {"ShaderNodeNormalMap", "ShaderNodeBump",
                                          "ShaderNodeDisplacement"}
                  for o in node.outputs for l in o.links)
    set_colorspace(node.image, "Non-Color" if is_data else "sRGB")
```

## Verificación
```python
bad = []
for node in mat.node_tree.nodes:
    if node.bl_idname != "ShaderNodeTexImage" or node.image is None:
        continue
    for out in node.outputs:
        for link in out.links:
            if link.to_node.bl_idname in {"ShaderNodeNormalMap", "ShaderNodeBump",
                                          "ShaderNodeDisplacement"} \
               and node.image.colorspace_settings.name != "Non-Color":
                bad.append(node.image.name)
assert not bad, f"mapas de datos con espacio de color de color: {bad}"
```
