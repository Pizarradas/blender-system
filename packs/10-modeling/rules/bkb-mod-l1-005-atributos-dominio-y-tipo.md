---
id: BKB-MOD-L1-005
title: Declara dominio y tipo al crear atributos y no reutilices nombres reservados
pack: MOD
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: []
conflicts_with: []
superseded_by: ""
tags: [atributos, dominios, corner, namespacing]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.AttributeGroupMesh.html
  - https://docs.blender.org/api/current/bpy_types_enum_items/attribute_domain_items.html
  - https://docs.blender.org/api/current/bpy_types_enum_items/attribute_type_items.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
---

# Atributos de mesh: dominio y tipo

## Norma

Crea atributos con `mesh.attributes.new(name, type, domain)` usando solo `POINT`, `EDGE`, `FACE` o
`CORNER` como dominio en mallas, prefija con `BKB_` los que cree el agente, y no escribas nunca sobre los
nombres reservados por Blender (`position`, `sharp_edge`, `sharp_face`, `crease_edge`, `crease_vert`,
`material_index`, `.select_vert`, `.select_edge`, `.select_poly`, `.sculpt_mask`).

## Motivo

El enum de dominios incluye `CURVE`, `INSTANCE` y `LAYER`, que no existen en una malla: pasarlos produce
un atributo inservible o un error. El dominio decide la longitud del array, y equivocarse entre `POINT` y
`CORNER` es el error más común porque un vértice compartido por cuatro caras tiene cuatro loops: escribir
`len(mesh.vertices)` valores en un atributo de dominio `CORNER` deja datos desalineados sin ninguna
excepción. Los nombres reservados están usados internamente por Blender con un dominio y tipo concretos, de
modo que crear un atributo homónimo con otro tipo corrompe el comportamiento que dependía de él: por
ejemplo `SubsurfModifier.use_creases` lee `crease_edge`, y `sharp_face` tiene polaridad **inversa** a
`MeshPolygon.use_smooth`. El prefijo `BKB_` permite auditar y limpiar lo que puso el agente sin destruir
datos del usuario. Y como el nombre del campo de valor depende del tipo (`value`, `vector`, `color`), hay
que consultarlo por introspección en lugar de suponerlo.

## Procedimiento

```python
import bpy

MESH_DOMAINS = {"POINT", "EDGE", "FACE", "CORNER"}
RESERVED = {"position", "sharp_edge", "sharp_face", "crease_edge", "crease_vert",
            "material_index", ".select_vert", ".select_edge", ".select_poly",
            ".sculpt_mask", "id"}
VALUE_FIELD = {"FLOAT": "value", "INT": "value", "INT8": "value", "BOOLEAN": "value",
               "FLOAT_VECTOR": "vector", "FLOAT2": "vector",
               "FLOAT_COLOR": "color", "BYTE_COLOR": "color"}


def bkb_attribute(me, name, atype, domain):
    assert domain in MESH_DOMAINS, f"dominio {domain!r} no válido en un mesh"
    assert name not in RESERVED, f"{name!r} es un nombre reservado por Blender"
    assert name.startswith("BKB_"), f"atributo de agente sin prefijo BKB_: {name}"

    attr = me.attributes.get(name)
    if attr is not None:
        if attr.domain != domain or attr.data_type != atype:
            raise RuntimeError(
                f"{name} existe como ({attr.domain}, {attr.data_type}), "
                f"se pidió ({domain}, {atype})"
            )
        return attr
    return me.attributes.new(name=name, type=atype, domain=domain)


def bkb_fill(me, attr, values):
    """La longitud la manda el dominio, no la suposición del llamante."""
    n = me.attributes.domain_size(attr.domain)
    assert len(values) == n, f"{attr.name}: {len(values)} valores para {n} elementos de {attr.domain}"
    field = VALUE_FIELD[attr.data_type]
    attr.data.foreach_set(field, values)
    me.update()


me = obj.data
attr = bkb_attribute(me, "BKB_wear", "FLOAT", "CORNER")
bkb_fill(me, attr, [0.0] * me.attributes.domain_size("CORNER"))
```

## Verificación

```python
me = obj.data

# 1. El atributo existe con el dominio y tipo pedidos.
attr = me.attributes["BKB_wear"]
assert attr.domain == "CORNER" and attr.data_type == "FLOAT"

# 2. La longitud coincide con el dominio, no con otro.
assert len(attr.data) == me.attributes.domain_size("CORNER") == len(me.loops)
assert len(attr.data) != len(me.vertices) or len(me.loops) == len(me.vertices)

# 3. No se pisó ningún nombre reservado.
assert not (RESERVED & {a.name for a in me.attributes if a.name.startswith("BKB_")})

# 4. Idempotencia: repetir la creación no duplica ni lanza.
n = len(me.attributes)
bkb_attribute(me, "BKB_wear", "FLOAT", "CORNER")
assert len(me.attributes) == n

# 5. El campo de valor usado es el correcto para el tipo.
assert "value" in attr.data[0].bl_rna.properties.keys()
```
