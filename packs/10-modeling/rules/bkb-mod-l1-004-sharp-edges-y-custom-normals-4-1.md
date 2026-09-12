---
id: BKB-MOD-L1-004
title: No uses auto_smooth; controla la nitidez con sharp_edge y las custom split normals por su API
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
tags: [normales, sharp_edge, auto_smooth, custom_split_normals, breaking-change]
verification: [V-GEO]
sources:
  - https://developer.blender.org/docs/release_notes/4.1/python_api/
  - https://developer.blender.org/docs/release_notes/4.1/modeling/
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/normals/smooth_by_angle.html
---

# Nitidez y normales desde 4.1

## Norma

No escribas `Mesh.use_auto_smooth` ni `Mesh.auto_smooth_angle` ni llames a `calc_normals_split`,
`create_normals_split` o `free_normals_split`: usa `Mesh.set_sharp_from_angle()` o
`MeshEdge.use_edge_sharp` para la nitidez, `Mesh.normals_split_custom_set*()` para las custom split
normals, y lee las normales de las colecciones readonly `corner_normals`, `vertex_normals` y
`polygon_normals`.

## Motivo

En 4.1 se eliminaron esas cinco entradas de la API. El estado base de una malla pasó a equivaler al
antiguo "Auto Smooth activado a 180°", `MeshLoop.normal` pasó a readonly, y las normales de corner se
exponen como una caché autoactualizada en `Mesh.corner_normals`. La nitidez por ángulo dejó de ser una
propiedad del mesh: es el atributo booleano `sharp_edge` en el dominio `EDGE`, que se puede rellenar de
forma destructiva (`Mesh.set_sharp_from_angle`, documentado como "Reset and fill the 'sharp_edge'
attribute based on the angle of faces neighboring manifold edges") o de forma no destructiva mediante el
modificador de node group "Smooth by Angle" que añade `bpy.ops.object.shade_auto_smooth()`. Como
`set_sharp_from_angle` **resetea** el atributo, borra los sharp marcados a mano; y como
`shade_auto_smooth` añade un modificador, cambia la longitud del stack y depende de que la biblioteca
Essentials esté disponible. Elegir sin saber esto produce o pérdida de datos o un stack inesperado.

## Procedimiento

```python
import bpy
import math

assert bpy.app.version >= (4, 1), "por debajo de 4.1 la API de normales es la antigua"
me = obj.data

# A) Nitidez por ángulo, destructiva, sin modificador: rellena el atributo sharp_edge.
me.shade_smooth()                               # elimina el atributo sharp_face
me.set_sharp_from_angle(angle=math.radians(30))  # RESETEA y rellena sharp_edge

# B) Nitidez por ángulo, no destructiva: añade el modificador "Smooth by Angle" (node group).
#    Usar solo si se acepta un modificador extra en el stack.
# with bpy.context.temp_override(object=obj, active_object=obj,
#                                selected_editable_objects=[obj]):
#     bpy.ops.object.shade_auto_smooth(use_auto_smooth=True, angle=math.radians(30))

# C) Marcado manual de aristas concretas, respetando lo ya marcado.
for e in me.edges:
    if e.index in sharp_edge_indices:
        e.use_edge_sharp = True

# D) Custom split normals: una normal por vértice (el vector cero mantiene la automática).
# me.normals_split_custom_set_from_vertices(vecs)
```

## Verificación

```python
import bpy

# La API antigua no existe en 4.1+: comprobarlo evita reintroducirla.
assert not hasattr(me, "use_auto_smooth")
assert not hasattr(me, "auto_smooth_angle")
assert not hasattr(me, "calc_normals_split")

# El atributo de nitidez existe y Blender ha elegido el dominio de normales esperado.
assert "sharp_edge" in me.attributes, "set_sharp_from_angle no dejó el atributo sharp_edge"
assert me.normals_domain in {"POINT", "FACE", "CORNER"}

# Si se usó la vía A, el stack NO debe haber crecido.
assert len(obj.modifiers) == modifiers_before

# Si se usaron custom split normals, tienen que estar registradas.
# assert me.has_custom_normals is True
```
