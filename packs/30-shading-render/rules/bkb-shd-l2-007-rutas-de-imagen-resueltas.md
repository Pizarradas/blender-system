---
id: BKB-SHD-L2-007
title: Resuelve la ruta con bpy.path.abspath y confirma que la imagen tiene datos
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["bpy.data.images.load", "Image.filepath", "Image.has_data", "Image.packed_files"]
requires: []
conflicts_with: []
superseded_by: ""
tags: ["images", "paths", "textures", "integrity"]
verification: ["V-MAT"]
sources:
  - https://docs.blender.org/api/current/bpy.types.Image.html
  - https://docs.blender.org/api/current/bpy.path.html
---

# Resuelve la ruta con bpy.path.abspath y confirma que la imagen tiene datos

## Norma
Convierte toda ruta con `bpy.path.abspath()` antes de comprobar su existencia, carga con
`check_existing=True` y verifica `image.has_data` (o píxeles empaquetados) antes de dar el material
por hecho.

## Motivo
Las rutas de Blender empiezan por `//`, que significa "relativa al `.blend`" y no es interpretable por
`os.path`. Si el archivo no está guardado, `bpy.data.filepath` está vacío y esa base no existe, así
que la relativa nunca resuelve. Además `bpy.data.images.load` **no falla** cuando el archivo no
existe: crea el data-block con `has_data == False`, y el render sale magenta o negro sin ningún error
en consola. `check_existing=True` evita acumular data-blocks duplicados que apuntan a la misma ruta.

## Procedimiento
```python
import bpy, os

def load_image(path, colorspace="sRGB"):
    abspath = bpy.path.abspath(path)
    if not os.path.isfile(abspath):
        raise FileNotFoundError(f"{path} -> {abspath}")
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = colorspace
    if not img.has_data:
        img.reload()
    if not img.has_data:
        raise RuntimeError(f"imagen sin datos: {abspath}")
    return img

def audit_images():
    missing = []
    for img in bpy.data.images:
        if img.source not in {"FILE", "SEQUENCE", "TILED"} or img.packed_files:
            continue
        if not img.has_data and not os.path.isfile(bpy.path.abspath(img.filepath)):
            missing.append((img.name, img.filepath))
    return missing
```

## Verificación
```python
img = load_image("//tex/base_color.png", "sRGB")
assert img.has_data and img.size[0] > 0 and img.size[1] > 0
assert audit_images() == []
```
