---
id: BKB-SHD-L1-001
title: Resuelve el identificador del engine leyendo el enum vivo, nunca por literal
pack: SHD
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["5.2", "4.5"]
applies_to: ["scene.render.engine", "BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES", "BLENDER_WORKBENCH"]
requires: []
conflicts_with: []
superseded_by: ""
tags: ["engine", "eevee", "cycles", "version"]
verification: ["V-RENDER"]
sources:
  - https://developer.blender.org/docs/release_notes/5.0/eevee/
  - https://developer.blender.org/docs/release_notes/5.0/python_api/
  - https://docs.blender.org/api/current/bpy.types.RenderSettings.html
---

# Resuelve el identificador del engine leyendo el enum vivo, nunca por literal

## Norma
Antes de asignar `scene.render.engine`, obtén los identificadores registrados del enum y elige entre
ellos; no escribas `"BLENDER_EEVEE"` ni `"BLENDER_EEVEE_NEXT"` a ciegas.

## Motivo
El identificador de EEVEE cambió de rama: en 4.2–4.5 la reescritura se registra como
`BLENDER_EEVEE_NEXT`, y en 5.0 pasa a ocupar el nombre corto `BLENDER_EEVEE`, que en versiones
anteriores designaba al EEVEE legacy. Además `engine` es un enum dinámico: los motores disponibles
dependen de la build y de los add-ons habilitados, de modo que un literal correcto en una máquina
lanza `TypeError` en otra, o —peor— selecciona un motor distinto sin error.

## Procedimiento
```python
import bpy

def engine_ids(scene):
    return [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]

def resolve_engine(scene, family):
    ids = engine_ids(scene)
    order = {
        "EEVEE": ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"),
        "CYCLES": ("CYCLES",),
        "WORKBENCH": ("BLENDER_WORKBENCH",),
    }[family]
    for candidate in order:
        if candidate in ids:
            return candidate
    raise RuntimeError(f"{family} no registrado; disponibles: {ids}")

scene = bpy.context.scene
scene.render.engine = resolve_engine(scene, "EEVEE")
```

## Verificación
```python
ids = [i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items]
assert scene.render.engine in ids
assert scene.render.engine.startswith("BLENDER_EEVEE")
```
