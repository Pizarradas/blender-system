---
id: BKB-GEO-L2-008
title: Declara el dominio en el que evalúas un campo y no confíes en la interpolación implícita
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, fields, domains]
requires: [BKB-GEO-L2-007]
conflicts_with: []
superseded_by: ""
tags: [fields, domains, interpolacion, capture-attribute, booleanos]
verification: [V-GEO, V-NODE]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/fields.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/attributes_reference.html
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeCaptureAttribute.html
  - https://docs.blender.org/api/current/bpy_types_enum_items/attribute_domain_items.html
---

# El dominio es parte del significado de un campo

## Norma

Antes de conectar un campo a un socket, decide en qué dominio se va a evaluar y hazlo explícito:
con el `domain` del nodo que lo consume, con un `Capture Attribute` en el dominio correcto o con un
`Store Named Attribute` intermedio. Nunca des por buena la conversión automática entre dominios en
datos booleanos ni entre componentes distintos.

## Motivo

Un campo no tiene valores: es una función que se evalúa sobre los elementos de un dominio concreto
—`POINT`, `EDGE`, `FACE`, `CORNER`, `CURVE`, `INSTANCE`, `LAYER`
([attribute_domain_items](https://docs.blender.org/api/current/bpy_types_enum_items/attribute_domain_items.html))—
y el dominio lo impone el socket que lo consume, no el nodo que lo produce. Cuando el dominio de
origen y el de destino difieren, Blender **adapta** el valor
([fields](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/fields.html)), y esa
adaptación no es neutra: al pasar de `POINT` a `FACE` se promedia, y en booleanos la regla es lógica
(de punto a cara exige que **todos** los puntos cumplan; de cara a punto basta con que **alguno**
cumpla). El resultado es que una selección booleana escrita para puntos, reutilizada en un socket
de caras, selecciona menos elementos de los esperados sin ningún aviso. Entre componentes distintos
(por ejemplo `POINT` de una malla e `INSTANCE`) no hay interpolación implícita: hay que muestrear
con `Sample Index`/`Sample Nearest` o capturar el valor antes de cambiar de contexto. Nótese además
que el identificador del dominio de esquina es `CORNER`, aunque la interfaz lo muestre como
*Face Corner*, y que el dominio de spline se identifica como `CURVE`.

## Procedimiento

```python
import bpy

tree = bpy.data.node_groups["GN_Demo"]

# Capturar un campo en su dominio de origen antes de cruzar de contexto.
cap = tree.nodes.new("GeometryNodeCaptureAttribute")
cap.domain = 'POINT'                 # dominio en el que se congela el valor
# Los sockets de valor son dinámicos: viven en cap.capture_items.
assert hasattr(cap, "capture_items")

# Consumir el mismo campo en caras, declarándolo en el nodo consumidor.
sep = tree.nodes.new("GeometryNodeSeparateGeometry")
sep.domain = 'FACE'                  # enum sin CORNER: attribute_domain_without_corner_items

# Y si el dato debe viajar a otra geometría, se muestrea explícitamente.
sample = tree.nodes.new("GeometryNodeSampleIndex")
sample.data_type = 'FLOAT_VECTOR'
sample.domain = 'POINT'
sample.clamp = True
```

## Verificación

```python
import bpy

tree = bpy.data.node_groups["GN_Demo"]
sep = next(n for n in tree.nodes if n.bl_idname == 'GeometryNodeSeparateGeometry')
assert sep.domain == 'FACE'
# El enum de este nodo no admite CORNER: comprobación de que el dominio es legal.
legal = {i.identifier for i in sep.bl_rna.properties["domain"].enum_items}
assert 'CORNER' not in legal and sep.domain in legal

# Consecuencia medible: el recuento de caras del evaluado es menor que el original
# y mayor que cero cuando la selección se evaluó en el dominio correcto.
dg = bpy.context.evaluated_depsgraph_get()
obj = bpy.data.objects["Suelo"]
ev = obj.evaluated_get(dg)
me = ev.to_mesh()
try:
    n_faces = len(me.polygons)
finally:
    ev.to_mesh_clear()
assert 0 < n_faces < len(obj.data.polygons)
```
