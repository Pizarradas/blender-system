---
id: BKB-GEO-L2-007
title: Usa Store Named Attribute con data_type y domain explícitos y nombre con prefijo propio
pack: GEO
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: [geometry-nodes, attributes, python]
requires: [BKB-GEO-L1-001]
conflicts_with: []
superseded_by: ""
tags: [attributes, store-named-attribute, data_type, domain, colisiones]
verification: [V-GEO, V-NODE]
sources:
  - https://docs.blender.org/api/current/bpy.types.GeometryNodeStoreNamedAttribute.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/attribute/store_named_attribute.html
  - https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/attributes_reference.html
  - https://docs.blender.org/api/current/bpy_types_enum_items/attribute_type_items.html
  - https://docs.blender.org/api/current/bpy_types_enum_items/attribute_domain_items.html
---

# `Store Named Attribute`: tipo, dominio y nombre bajo control

## Norma

Al crear un `GeometryNodeStoreNamedAttribute`, fija siempre `data_type` y `domain` de forma
explícita antes de enlazar el socket `Value`, y usa un nombre con prefijo propio (`gn_`) que no
coincida con un atributo integrado, un nombre reservado, un vertex group o un UV map existente.

## Motivo

El nodo nace con `data_type = 'FLOAT'` y `domain = 'POINT'`; el socket `Value` cambia de tipo cuando
cambias `data_type`, por lo que un link creado antes queda descartado y el atributo se escribe con
ceros. Los identificadores del enum son los de
[attribute_type_items](https://docs.blender.org/api/current/bpy_types_enum_items/attribute_type_items.html):
`FLOAT_VECTOR` y `FLOAT_COLOR`, no `VECTOR` ni `COLOR` (esos pertenecen al enum de sockets, que es
otro), y `BOOLEAN`, no `BOOL`. En cuanto al nombre, un atributo y un vertex group homónimos son la
**misma** entidad, así que escribir el atributo modifica el grupo; y si además le cambias el tipo a
algo distinto de `Float` deja de funcionar como vertex group. Cuando dos datos distintos comparten
nombre (por ejemplo un vertex group y un UV map) solo uno queda accesible
([attributes reference](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/attributes_reference.html)).
Los atributos de tipo cadena figuran en el enum pero **no** están soportados en Geometry Nodes.

## Procedimiento

```python
import bpy

RESERVED = {
    "position", "radius", "id", "material_index", "sharp_edge", "sharp_face",
    "resolution", "cyclic", "handle_left", "handle_right", "rest_position",
    "crease_edge", "crease_vert", "custom_normal", "velocity", "sculpt_mask",
    "sculpt_face_set", "uv_seam", "surface_uv_coordinate",
    "bevel_weight_vert", "bevel_weight_edge", "freestyle_edge", "freestyle_face",
}

def safe_attribute_name(obj, name: str) -> str:
    if name in RESERVED or name.startswith("."):
        raise ValueError(f"{name!r} es un nombre integrado o reservado")
    existing = {a.name for a in obj.data.attributes} | {g.name for g in obj.vertex_groups}
    if name in existing:
        raise ValueError(f"{name!r} ya existe en {obj.name} y sería sobrescrito")
    return name

tree = bpy.data.node_groups["GN_Demo"]
store = tree.nodes.new("GeometryNodeStoreNamedAttribute")
store.data_type = 'FLOAT_VECTOR'     # 1. primero el tipo
store.domain = 'POINT'               # 2. y el dominio
store.inputs["Name"].default_value = safe_attribute_name(bpy.data.objects["Suelo"], "gn_offset")
# 3. y solo después se enlaza Value, que ya es un socket de vector
normal = tree.nodes.new("GeometryNodeInputNormal")
tree.links.new(normal.outputs["Normal"], store.inputs["Value"])
```

## Verificación

```python
import bpy

dg = bpy.context.evaluated_depsgraph_get()
ev = bpy.data.objects["Suelo"].evaluated_get(dg)
attrs = ev.data.attributes          # atributos del dato EVALUADO, no del original
a = attrs.get("gn_offset")
assert a is not None, [x.name for x in attrs]
assert a.data_type == 'FLOAT_VECTOR', a.data_type
assert a.domain == 'POINT', a.domain
# El atributo original del objeto no se creó: el efecto vive en el evaluado.
assert "gn_offset" not in {x.name for x in bpy.data.objects["Suelo"].data.attributes}
```
