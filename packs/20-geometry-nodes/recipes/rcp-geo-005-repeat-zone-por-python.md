---
id: RCP-GEO-005
kind: recipe
title: Construir una Repeat Zone emparejada por Python con coste acotado
pack: GEO
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: [node_group, iteraciones]
outputs: [Repeat Zone emparejada]
idempotent: true
destructive: false
cost: medium
requires: [BKB-GEO-L3-010]
tags: [repeat-zone, pair_with_output, repeat_items, coste]
verification: [V-NODE, V-PERF]
sources:
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeRepeatInput.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeRepeatOutput.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/utilities/repeat_zone.html
---

# Repeat Zone por Python

## Objetivo

Crear una zona de repetición correctamente emparejada que aplique una transformación acumulativa N
veces, con el número de iteraciones expuesto al modifier y el coste acotado.

## Criterio de aceptación

- `repeat_input.paired_output` es el nodo de salida creado.
- Los sockets de item existen en ambos extremos de la zona.
- Ningún link cruza el borde de la zona salvo por los items.
- `iteraciones × coste_del_cuerpo` estimado por debajo de los umbrales de vértices e instancias.

## Precondiciones

- Blender 4.5 o superior (la Repeat Zone existe desde 4.0).
- El cuerpo de la zona es una operación acumulativa (transform, extrude, set position).

## Procedimiento

```python
import bpy

GROUP_NAME, ITERATIONS = "GN_Repeat", 8

# 1. PROBE
tree = bpy.data.node_groups.get(GROUP_NAME) or \
       bpy.data.node_groups.new(GROUP_NAME, type='GeometryNodeTree')
for idname in ('GeometryNodeRepeatInput', 'GeometryNodeRepeatOutput', 'GeometryNodeTransform'):
    assert hasattr(bpy.types, idname), idname
assert ITERATIONS <= 1000, "iteraciones altas: estima vértices e instancias antes"

# 2. ACT
tree.nodes.clear(); tree.interface.clear()
tree.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
tree.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
s_iter = tree.interface.new_socket("Iterations", in_out='INPUT', socket_type='NodeSocketInt')
s_iter.default_value, s_iter.min_value, s_iter.max_value = ITERATIONS, 0, 1000

n_in = tree.nodes.new('NodeGroupInput');  n_in.location = (-700, 0)
n_out = tree.nodes.new('NodeGroupOutput'); n_out.location = (700, 0)

r_out = tree.nodes.new('GeometryNodeRepeatOutput')   # la salida, primero
r_out.location = (300, 0)
r_in = tree.nodes.new('GeometryNodeRepeatInput')
r_in.location = (-300, 0)
if not r_in.pair_with_output(r_out):
    raise RuntimeError("pair_with_output devolvió False: la zona no se creó")

body = tree.nodes.new('GeometryNodeTransform')       # cuerpo de la zona
body.location = (0, 0)
body.inputs["Translation"].default_value = (0.0, 0.0, 0.25)

L = tree.links.new
L(n_in.outputs["Geometry"], r_in.inputs["Geometry"])
L(n_in.outputs["Iterations"], r_in.inputs["Iterations"])
L(r_in.outputs["Geometry"], body.inputs["Geometry"])
L(body.outputs["Geometry"], r_out.inputs["Geometry"])
L(r_out.outputs["Geometry"], n_out.inputs["Geometry"])

# 3. VERIFY
assert r_in.paired_output == r_out
assert {s.name for s in r_out.repeat_items} >= {"Geometry"}
assert r_out.outputs["Geometry"].is_linked and r_in.inputs["Geometry"].is_linked
assert all(l.is_valid for l in tree.links)
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| Zona emparejada | V-NODE | `r_in.paired_output is r_out` |
| Items presentes | V-NODE | `"Geometry"` en `repeat_items` y en los sockets de ambos nodos |
| Links válidos | V-NODE | `all(l.is_valid for l in tree.links)` |
| Iteraciones acotadas | V-PERF | `Iterations <= 1000` y producto bajo umbral |
| Efecto acumulativo | V-GEO | el bounding box evaluado crece respecto al original |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| `AttributeError: paired_output is read-only` | Se intentó asignar el emparejamiento | Usar `pair_with_output()` |
| La zona aparece incompleta en el editor | No se emparejó o se emparejó al revés | Emparejar desde el nodo de entrada pasando el de salida |
| `KeyError` al buscar un item en el nodo de entrada | Los items se definen en el nodo de salida | Crear los items en `repeat_items` del output |
| El viewport se cuelga | Iteraciones × cuerpo costoso | Reducir iteraciones; medir con `Domain Size` |

## Reversión

```python
import bpy
tree = bpy.data.node_groups["GN_Repeat"]
for n in [n for n in tree.nodes if n.bl_idname in
          ('GeometryNodeRepeatInput', 'GeometryNodeRepeatOutput')]:
    tree.nodes.remove(n)
```
