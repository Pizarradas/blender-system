---
id: BKB-SHD-L2-011
title: Renderiza por script con write_still y verifica el archivo en disco
pack: SHD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["bpy.ops.render.render", "RenderSettings.filepath", "RenderSettings.use_overwrite"]
requires: ["BKB-SHD-L2-009", "BKB-SHD-L2-010"]
conflicts_with: []
superseded_by: ""
tags: ["render", "output", "operators", "verification"]
verification: ["V-RENDER"]
sources:
  - https://docs.blender.org/api/current/bpy.ops.render.html
  - https://docs.blender.org/api/current/bpy.types.RenderSettings.html
---

# Renderiza por script con write_still y verifica el archivo en disco

## Norma
Para un fotograma fijo llama a `bpy.ops.render.render(write_still=True)` con `filepath` ya
configurado, y comprueba después que el archivo existe con tamaño mayor que cero; para secuencias usa
`animation=True` y cuenta los archivos escritos.

## Motivo
`bpy.ops.render.render()` sin argumentos renderiza y deja el resultado únicamente en
`bpy.data.images['Render Result']`: no escribe nada en disco y el operador devuelve `{'FINISHED'}`, así
que el script "termina bien" sin producir entregable. `write_still` solo aplica al fotograma fijo:
`animation=True` lo ignora y toma la ruta y el rango de la escena, añadiendo la numeración de frame en
la posición de los `#` del `filepath` (si no hay ninguno, la añade al final). Como es una excepción
declarada a INV-02 —no existe equivalente en la API de datos—, la verificación posterior es
obligatoria.

## Procedimiento
```python
import bpy, os, glob

scene = bpy.context.scene
scene.render.filepath = "//render/BKB_still"          # sin extensión: la añade Blender
scene.render.use_file_extension = True
scene.render.use_overwrite = True

out = bpy.path.abspath(scene.render.filepath) + scene.render.file_extension
os.makedirs(os.path.dirname(out), exist_ok=True)
before = os.path.getmtime(out) if os.path.isfile(out) else None

bpy.ops.render.render(write_still=True)               # excepción a INV-02
```

Para secuencia:

```python
frames = 1 + (scene.frame_end - scene.frame_start) // max(1, scene.frame_step)
assert frames <= 50, f"{frames} frames: declara el coste (GOV-005) antes de lanzar"
scene.render.filepath = "//render/BKB_seq_####"
bpy.ops.render.render(animation=True)
```

## Verificación
```python
assert os.path.isfile(out), f"no se escribió {out}"
assert os.path.getsize(out) > 0
if before is not None:
    assert os.path.getmtime(out) > before, "el archivo no se regeneró"

# secuencia:
written = glob.glob(os.path.join(os.path.dirname(out), "BKB_seq_*" + scene.render.file_extension))
assert len(written) == frames, f"escritos {len(written)} de {frames}"
```
