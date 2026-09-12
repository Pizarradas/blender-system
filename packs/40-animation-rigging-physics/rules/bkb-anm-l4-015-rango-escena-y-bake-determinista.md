---
id: BKB-ANM-L4-015
title: Cubre el rango de escena y hornea de forma determinista antes de entregar
pack: ANM
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: ["bpy.types.Scene", "bpy.types.Action", "bpy.types.PointCache", "bpy.ops.ptcache"]
requires: [BKB-ANM-L3-013, BKB-ANM-L2-002, GOV-005, INV-08]
conflicts_with: []
superseded_by: ""
tags: ["delivery", "bake", "scene-range", "fps", "determinism"]
verification: [V-ANIM]
sources:
  - https://docs.blender.org/api/current/bpy.types.Action.html
  - https://docs.blender.org/api/current/bpy.types.Scene.html
  - https://docs.blender.org/manual/en/latest/physics/baking.html
  - https://docs.blender.org/api/current/bpy.ops.ptcache.html
---

# Cubre el rango de escena y hornea de forma determinista antes de entregar

## Norma
Antes de cerrar una entrega, comprueba que los keyframes caen dentro de
`[scene.frame_start, scene.frame_end]`, que el `fps` es el pedido, y que toda simulación está horneada
con `point_cache.frame_step == 1` y sin `is_outdated`.

## Motivo
Los keyframes fuera del rango de escena no se renderizan: la animación existe y el render sale
estático. Cambiar `fps` no reescala keyframes, así que una animación correcta en frames puede durar
otra cosa en segundos. En simulación, hornear es lo que "asegura que el resultado siga siendo
exactamente el mismo cada vez", y el manual advierte de que un *Cache Step* mayor que 1 produce un
resultado **distinto** del original; sin `.blend` guardado la cache va a memoria y puede perderse.
`Scene.simulation_frame_start` / `simulation_frame_end` son independientes del rango de render: si no
coinciden, hay frames renderizados sin simulación evaluada.

## Procedimiento
```python
import bpy

scene = bpy.context.scene
frames = scene.frame_end - scene.frame_start + 1
print(f"PLAN render_frames={frames} fps={scene.render.fps / scene.render.fps_base}")
if frames > 500:
    raise RuntimeError("GOV-005 hard limit: ask the user before rendering/baking")

if scene.rigidbody_world is not None:
    pc = scene.rigidbody_world.point_cache
    pc.frame_start, pc.frame_end, pc.frame_step = scene.frame_start, scene.frame_end, 1
    if not pc.is_baked or pc.is_outdated:
        with bpy.context.temp_override(scene=scene):
            if pc.is_baked:
                bpy.ops.ptcache.free_bake_all()
            bpy.ops.ptcache.bake_all(bake=True)
```

## Verificación
```python
scene = bpy.context.scene
for obj in scene.objects:
    ad = obj.animation_data
    if ad and ad.action:
        assert ad.action_slot is not None, f"{obj.name}: action without slot"
        lo, hi = ad.action.curve_frame_range
        assert scene.frame_start <= lo and hi <= scene.frame_end, \
            f"{obj.name}: keys {lo}-{hi} outside scene range {scene.frame_start}-{scene.frame_end}"

if scene.rigidbody_world is not None:
    pc = scene.rigidbody_world.point_cache
    assert pc.is_baked and not pc.is_outdated, (pc.is_baked, pc.is_outdated)
    assert pc.frame_step == 1, "cache step > 1: non-deterministic bake"
    assert pc.frame_start <= scene.frame_start and pc.frame_end >= scene.frame_end
assert scene.simulation_frame_start <= scene.frame_start
assert scene.simulation_frame_end >= scene.frame_end
```
