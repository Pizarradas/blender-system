---
id: BKB-GEO-L3-009
title: Mantén la geometría como instancias y realiza solo cuando una operación lo exija
pack: GEO
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, instances, performance]
requires: [BKB-GEO-L1-001]
conflicts_with: []
superseded_by: ""
tags: [instances, realize, coste, memoria, atributos]
verification: [V-PERF, V-GEO]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/instances/realize_instances.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/instances/instance_on_points.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeRealizeInstances.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeAttributeDomainSize.html
---

# Instanciar es barato; realizar no

## Norma

No insertes `Realize Instances` "por si acaso". Realiza solo cuando el nodo siguiente necesite
geometría real (booleanos, merge by distance, extrusión, escritura de atributos sobre los elementos
resultantes) y, si lo haces, estima antes el coste con los umbrales de
`data/cost-thresholds.yaml`: aviso a 100 000 instancias, bloqueo a 1 000 000.

## Motivo

Una instancia es una referencia a una geometría más una transformación: mil árboles instanciados
ocupan la memoria de un árbol. `Realize Instances` copia la geometría de cada instancia, por lo que
la memoria pasa a ser instancias × complejidad, y el manual advierte de que el rendimiento se
degrada con muchas instancias de geometría compleja
([Realize Instances](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/instances/realize_instances.html)).
Realizar cambia además la semántica de los atributos: se unen los de todas las instancias, un nombre
presente con tipos distintos se resuelve eligiendo el tipo de mayor complejidad, la geometría base
gana ante un conflicto con la instancia, y con varias instancias de volumen **solo el primer
componente de volumen** llega a la salida. El socket `Realize All` ignora el valor de `Depth`. Para
contar elementos no hace falta realizar: `Domain Size` da los recuentos por dominio y componente.

## Procedimiento

```python
import bpy

tree = bpy.data.node_groups["GN_Scatter"]

iop = tree.nodes.new("GeometryNodeInstanceOnPoints")
# Selección, rotación y escala se aplican SOBRE las instancias: no requieren realizar.
rot = tree.nodes.new("GeometryNodeRotateInstances")
scl = tree.nodes.new("GeometryNodeScaleInstances")
tree.links.new(iop.outputs["Instances"], rot.inputs[0])
tree.links.new(rot.outputs[0], scl.inputs[0])

# El material se asigna a la geometría de la instancia ANTES de instanciar,
# no realizando después.
set_mat = tree.nodes.new("GeometryNodeSetMaterial")

# Solo si hace falta geometría real:
NEEDS_REAL_GEOMETRY = False
if NEEDS_REAL_GEOMETRY:
    real = tree.nodes.new("GeometryNodeRealizeInstances")
    real.inputs["Realize All"].default_value = True   # ignora Depth
    tree.links.new(scl.outputs[0], real.inputs["Geometry"])
```

## Verificación

```python
import bpy

# 1. Estimación previa contra el umbral (V-PERF).
n_points = 40_000
per_point = 1
estimated_instances = n_points * per_point
assert estimated_instances < 1_000_000, "umbral de bloqueo: pide confirmación"

# 2. El árbol no realiza salvo que la tarea lo pida.
tree = bpy.data.node_groups["GN_Scatter"]
realizers = [n for n in tree.nodes if n.bl_idname == 'GeometryNodeRealizeInstances']
assert len(realizers) == 0, "hay un Realize Instances no justificado"

# 3. El resultado evaluado sigue siendo instancias, no una malla gigante.
dg = bpy.context.evaluated_depsgraph_get()
obj = bpy.data.objects["Suelo"]
ev = obj.evaluated_get(dg)
me = ev.to_mesh()
try:
    verts = len(me.vertices)
finally:
    ev.to_mesh_clear()
assert verts < 1_000_000, verts
```
