---
id: BKB-ANM-L3-013
title: Evalúa las simulaciones frame a frame desde frame_start con frame_set
pack: ANM
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.Scene.frame_set", "bpy.types.PointCache", "bpy.types.Depsgraph"]
requires: [BKB-ANM-L2-012, INV-08]
conflicts_with: []
superseded_by: ""
tags: ["physics", "simulation", "frame_set", "determinism", "cache"]
verification: [V-ANIM]
sources:
  - https://docs.blender.org/api/current/bpy.types.Scene.html
  - https://docs.blender.org/manual/en/latest/physics/baking.html
  - https://docs.blender.org/api/current/bpy.types.PointCache.html
---

# Evalúa las simulaciones frame a frame desde `frame_start` con `frame_set`

## Norma
Para leer el resultado de cualquier simulación en el frame N, recorre `frame_set(f)` para todo `f`
desde `scene.frame_start` hasta N; no escribas `scene.frame_current` ni salgas directamente al
frame N.

## Motivo
La física es estado acumulado: el frame N depende del N-1. Saltar directamente devuelve el contenido
que haya en la cache, que puede estar vacío, obsoleto o corresponder a otra configuración, y produce
resultados distintos entre ejecuciones (`INV-08`). Además, `Scene.frame_set(frame, *, subframe=0.0)`
es la vía documentada como "actualiza todos los objetos y view layers inmediatamente"; asignar
`frame_current` no da esa garantía. Y la simulación solo se calcula para frames positivos entre
*Start* y *End* del panel *Cache*, se hornee o no.

Para leer valores post-evaluación hay que usar la copia evaluada del depsgraph, no el datablock
original.

## Procedimiento
```python
import bpy

scene = bpy.context.scene
target = 60
assert scene.frame_start >= 1, "simulation is only computed for positive frames"

if scene.rigidbody_world is not None:
    pc = scene.rigidbody_world.point_cache
    pc.frame_start, pc.frame_end, pc.frame_step = scene.frame_start, max(target, scene.frame_end), 1

for f in range(scene.frame_start, target + 1):
    scene.frame_set(f)

dg = bpy.context.evaluated_depsgraph_get()
samples = {obj.name: obj.evaluated_get(dg).matrix_world.translation.copy()
           for obj in scene.objects if obj.rigid_body is not None}
```

## Verificación
```python
assert scene.frame_current == target, (scene.frame_current, target)
assert samples, "no rigid body sampled"

# repetibilidad: una segunda pasada secuencial debe dar el mismo resultado
for f in range(scene.frame_start, target + 1):
    scene.frame_set(f)
dg = bpy.context.evaluated_depsgraph_get()
for name, first in samples.items():
    second = bpy.data.objects[name].evaluated_get(dg).matrix_world.translation
    assert (first - second).length < 1e-4, f"{name}: non-deterministic simulation {first} vs {second}"
if scene.rigidbody_world is not None:
    assert scene.rigidbody_world.point_cache.frame_step == 1, "cache step > 1 changes the result"
```
