---
id: BKB-GEO-L4-013
title: Recorre los frames antes de leer una simulación y declara el coste del bake
pack: GEO
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, simulation, bake, headless, pipeline]
requires: [BKB-GEO-L3-010, BKB-GEO-L3-011]
conflicts_with: []
superseded_by: ""
tags: [simulation-zone, bake, frames, headless, coste]
verification: [V-PERF, V-GEO]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/simulation/simulation_zone.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/geometry/operations/bake.html
  - https://docs.blender.org/api/current/bpy.types.NodesModifierBake.html
  - https://docs.blender.org/api/current/bpy.types.NodesModifier.html
---

# Simulación y horneado: estado, frames y coste

## Norma

Para leer el resultado de una `Simulation Zone`, sitúa la escena en el primer frame del rango y
avanza frame a frame con `scene.frame_set()` hasta el objetivo. Antes de hornear, declara el número
de frames: aviso a partir de 100, bloqueo a partir de 500 (`data/cost-thresholds.yaml`).

## Motivo

La zona de simulación solo avanza su estado cuando cambia el frame de la animación
([Simulation Zone](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/simulation/simulation_zone.html)):
saltar directamente al frame 120 no produce el estado del frame 120, sino el resultado de un único
paso desde el estado actual, que en headless suele ser el inicial. Por eso el resultado no es
reproducible si no se recorre la secuencia, y por eso conviene hornear cuando el resultado deba
consumirse en render o en otro proceso. El horneado se configura por modifier: `bakes` es una
colección de `NodesModifierBake` con `bake_id`, `bake_mode` (`ANIMATION` o `STILL`), `bake_target`
(`INHERIT`, `PACKED`, `DISK`), `directory`, `frame_start`, `frame_end`, `node`, `use_custom_path` y
`use_custom_simulation_frame_range`
([NodesModifierBake](https://docs.blender.org/api/current/bpy.types.NodesModifierBake.html)); el
modifier añade `bake_target` y `bake_directory`. Los datos horneados no son un formato de
intercambio y no se garantiza que sean legibles en otra versión de Blender, así que el `.blend` y su
caché viajan juntos o se rehornea. Escribir el bake a disco entra en la clase *irreversible fuera de
Blender* de `GOV-005`: exige confirmación del usuario.

## Procedimiento

```python
import bpy

scene = bpy.context.scene
obj = bpy.data.objects["Suelo"]
mod = next(m for m in obj.modifiers if m.type == 'NODES')

FRAME_START, FRAME_TARGET = scene.frame_start, 120
n_frames = FRAME_TARGET - FRAME_START + 1
if n_frames > 500:
    raise RuntimeError(f"{n_frames} frames supera el umbral de bloqueo: pide confirmación")

def evaluated_verts(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        return len(me.vertices)
    finally:
        ev.to_mesh_clear()

# Recorrido explícito: el estado de la simulación se construye frame a frame.
scene.frame_set(FRAME_START)
history = []
for f in range(FRAME_START, FRAME_TARGET + 1):
    scene.frame_set(f)
    history.append(evaluated_verts(obj))

# Configuración del bake (sin lanzarlo: el bake a disco requiere confirmación).
for bake in mod.bakes:
    bake.bake_mode = 'ANIMATION'
    bake.use_custom_simulation_frame_range = True
    bake.frame_start, bake.frame_end = FRAME_START, FRAME_TARGET
    assert bake.bake_target in {'INHERIT', 'PACKED', 'DISK'}
```

## Verificación

```python
import bpy

# 1. El recorrido produjo estados distintos: la simulación avanzó de verdad.
assert len(history) == n_frames
assert len(set(history)) > 1, "el estado no cambió: ¿se recorrieron los frames?"
# 2. El frame actual es el objetivo, no otro.
assert bpy.context.scene.frame_current == FRAME_TARGET
# 3. Coste declarado dentro de umbral (V-PERF).
assert n_frames <= 500
# 4. Si hay bakes configurados, su rango coincide con el declarado.
for bake in mod.bakes:
    assert (bake.frame_start, bake.frame_end) == (FRAME_START, FRAME_TARGET)
```
