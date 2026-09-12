---
id: BKB-GEO-L3-011
title: Fija el Seed y documenta que el resultado aleatorio no es estable entre versiones
pack: GEO
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, determinismo, random, simulation]
requires: [BKB-GEO-L1-001]
conflicts_with: []
superseded_by: ""
tags: [seed, random-value, determinismo, simulation-zone, frames]
verification: [V-GEO, V-NODE]
sources:
  - https://developer.blender.org/docs/release_notes/5.0/geometry_nodes/
  - https://developer.blender.org/docs/release_notes/5.2/python_api/
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/point/distribute_points_on_faces.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/simulation/simulation_zone.html
---

# Determinismo: semilla explícita y expectativas realistas

## Norma

Fija siempre el `Seed` de forma explícita (es un **socket**, no una propiedad) y usa `id` estable
para todo lo que deba persistir entre frames. No prometas que un resultado aleatorio se reproducirá
en otra versión de Blender: declara la versión con la que se generó.

## Motivo

En `Distribute Points on Faces` la semilla se expone como socket `Seed`, junto con `Density`,
`Density Max` y `Distance Min`
([manual](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/point/distribute_points_on_faces.html)),
de modo que `node.seed = 3` no existe y el intento crea un atributo Python inerte. Dejar el socket
con su valor por defecto no es determinismo: es depender de un default que puede cambiar. Más
importante todavía: Blender 5.0 cambió los valores que produce el nodo `Random Value`, así que la
**misma** semilla da un resultado distinto que en 4.x
([notas de 5.0](https://developer.blender.org/docs/release_notes/5.0/geometry_nodes/)), y 5.2 cambió
los identificadores de socket de `Random Value` y `Compare`
([notas de 5.2](https://developer.blender.org/docs/release_notes/5.2/python_api/)); un script que
guardaba links por identificador se rompe al abrir el fichero en la otra versión. En las zonas de
simulación el estado solo avanza cuando cambia el frame de la animación: leer el resultado sin
recorrer los frames desde el inicio del rango produce un estado indeterminado que no es reproducible.

## Procedimiento

```python
import bpy

SEED = 20260912          # semilla del proyecto, versionada junto al .blend
tree = bpy.data.node_groups["GN_Scatter"]

dist = tree.nodes.new("GeometryNodeDistributePointsOnFaces")
dist.distribute_method = 'POISSON'                  # 'RANDOM' | 'POISSON'
dist.inputs["Seed"].default_value = SEED            # socket, no propiedad
dist.inputs["Distance Min"].default_value = 0.25    # solo tiene efecto con POISSON
dist.inputs["Density Max"].default_value = 10.0

# Identidad estable para instancias y simulaciones.
set_id = tree.nodes.new("GeometryNodeSetID")

# Registra la versión con la que se generó el resultado.
tree["bkb_generated_with"] = bpy.app.version_string
tree["bkb_seed"] = SEED
```

## Verificación

```python
import bpy

tree = bpy.data.node_groups["GN_Scatter"]
dist = next(n for n in tree.nodes if n.bl_idname == 'GeometryNodeDistributePointsOnFaces')
assert dist.inputs["Seed"].default_value == 20260912
assert dist.distribute_method in {'RANDOM', 'POISSON'}
assert not hasattr(dist, "seed") or "seed" not in dist.bl_rna.properties

# Determinismo comprobable: dos evaluaciones consecutivas del mismo frame
# devuelven el mismo recuento.
def evaluated_verts(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        return len(me.vertices)
    finally:
        ev.to_mesh_clear()

obj = bpy.data.objects["Suelo"]
a = evaluated_verts(obj)
b = evaluated_verts(obj)
assert a == b, (a, b)
assert tree["bkb_generated_with"] == bpy.app.version_string
```
