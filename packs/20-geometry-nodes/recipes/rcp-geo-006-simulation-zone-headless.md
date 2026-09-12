---
id: RCP-GEO-006
kind: recipe
title: Simulation Zone construida por Python y evaluada frame a frame en headless
pack: GEO
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: [node_group, rango_de_frames]
outputs: [Simulation Zone emparejada, historial de estados]
idempotent: true
destructive: false
cost: high
requires: [BKB-GEO-L3-010, BKB-GEO-L4-013]
tags: [simulation-zone, frames, headless, bake, determinismo]
verification: [V-NODE, V-PERF]
sources:
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeSimulationInput.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeSimulationOutput.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/simulation/simulation_zone.html
  - https://docs.blender.org/api/current/bpy.types.NodesModifierBake.html
---

# Simulation Zone en headless

## Objetivo

Montar una zona de simulación por Python, recorrer el rango de frames para construir su estado y
dejar el bake configurado (sin escribir a disco) para que el resultado sea reproducible.

## Criterio de aceptación

- `sim_input.paired_output` es el nodo de salida creado.
- El historial de estados recorridos tiene más de un valor distinto: la simulación avanzó.
- El número de frames recorridos está por debajo del umbral de bloqueo (500).
- Ningún atributo anónimo se asume propagado a través de la zona.

## Precondiciones

- Hay un objeto con el modifier asignado y un rango de frames definido en la escena.
- La tarea acepta el coste: la simulación se recalcula a cada cambio de frame.

## Procedimiento

```python
import bpy

GROUP_NAME, OBJ_NAME = "GN_Sim", "Suelo"
scene = bpy.context.scene
FRAME_START, FRAME_END = scene.frame_start, min(scene.frame_start + 60, scene.frame_end)
n_frames = FRAME_END - FRAME_START + 1

# 1. PROBE
assert n_frames <= 500, f"{n_frames} frames supera el umbral de bloqueo de GOV-005"
if n_frames > 100:
    print(f"AVISO de coste: {n_frames} frames a simular")
obj = bpy.data.objects[OBJ_NAME]

# 2. ACT
tree = bpy.data.node_groups.get(GROUP_NAME) or \
       bpy.data.node_groups.new(GROUP_NAME, type='GeometryNodeTree')
tree.nodes.clear(); tree.interface.clear()
tree.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
tree.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

n_in = tree.nodes.new('NodeGroupInput');  n_in.location = (-700, 0)
n_out = tree.nodes.new('NodeGroupOutput'); n_out.location = (700, 0)
s_out = tree.nodes.new('GeometryNodeSimulationOutput'); s_out.location = (300, 0)
s_in = tree.nodes.new('GeometryNodeSimulationInput');   s_in.location = (-300, 0)
if not s_in.pair_with_output(s_out):
    raise RuntimeError("no se pudo emparejar la Simulation Zone")

# Cuerpo: desplazar la geometría del estado anterior en cada paso.
setpos = tree.nodes.new('GeometryNodeSetPosition'); setpos.location = (0, 0)
setpos.inputs["Offset"].default_value = (0.0, 0.0, 0.05)

L = tree.links.new
L(n_in.outputs["Geometry"], s_in.inputs["Geometry"])
L(s_in.outputs["Geometry"], setpos.inputs["Geometry"])
L(setpos.outputs["Geometry"], s_out.inputs["Geometry"])
L(s_out.outputs["Geometry"], n_out.inputs["Geometry"])

mod = next((m for m in obj.modifiers if m.type == 'NODES' and m.node_group == tree), None)
if mod is None:
    mod = obj.modifiers.new("GN_Sim", 'NODES')
    mod.node_group = tree

def evaluated_bbox_z(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        return round(max((v.co.z for v in me.vertices), default=0.0), 5)
    finally:
        ev.to_mesh_clear()

# El estado solo avanza al cambiar de frame: recorrido explícito.
scene.frame_set(FRAME_START)
history = []
for fr in range(FRAME_START, FRAME_END + 1):
    scene.frame_set(fr)
    history.append(evaluated_bbox_z(obj))

# Bake configurado, NO ejecutado: escribir a disco exige confirmación (GOV-005).
for bake in mod.bakes:
    bake.bake_mode = 'ANIMATION'
    bake.use_custom_simulation_frame_range = True
    bake.frame_start, bake.frame_end = FRAME_START, FRAME_END

# 3. VERIFY
assert s_in.paired_output == s_out
assert len(history) == n_frames
assert len(set(history)) > 1, "el estado no avanzó: ¿se recorrieron los frames?"
assert history == sorted(history), "la simulación no es monótona como se esperaba"
assert len(mod.node_warnings) == 0, [w.message for w in mod.node_warnings]
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| Zona emparejada | V-NODE | `s_in.paired_output is s_out` |
| Estado avanzando | V-GEO | `len(set(history)) > 1` |
| Frames recorridos | V-PERF | `len(history) == n_frames <= 500` |
| Bake acotado | V-PERF | `frame_end - frame_start + 1 <= 500` |
| Sin avisos | V-NODE | `node_warnings` vacío |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| El resultado es siempre el estado inicial | Se salta directamente al frame objetivo | Recorrer los frames con `frame_set` desde el inicio |
| Un atributo capturado dentro se pierde al salir | La zona no propaga atributos anónimos | Guardarlo explícitamente en el estado de la simulación |
| El bake no se puede leer en otra versión | El formato horneado no es de intercambio | Rehornear tras actualizar Blender |
| El viewport va a tirones | La simulación recalcula a cada cambio de frame | Hornear tras confirmación del usuario |

## Reversión

```python
import bpy
obj = bpy.data.objects["Suelo"]
for m in [m for m in obj.modifiers if m.name == "GN_Sim"]:
    obj.modifiers.remove(m)
bpy.context.scene.frame_set(bpy.context.scene.frame_start)
```
