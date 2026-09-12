---
id: BKB-MOD-L2-007
title: Crea el UV map por API de datos y filtra los kwargs de uv.unwrap por versión
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: []
conflicts_with: []
superseded_by: ""
tags: [uv, unwrap, pack_islands, version-branch, texel-density]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.UVLoopLayers.html
  - https://docs.blender.org/api/current/bpy.types.MeshUVLoopLayer.html
  - https://docs.blender.org/api/current/bpy.ops.uv.html
  - https://docs.blender.org/api/4.5/bpy.ops.uv.html
---

# UV map y `uv.unwrap`

## Norma

Crea el UV map con `mesh.uv_layers.get(name) or mesh.uv_layers.new(name=name, do_init=True)`, asegura
`active` y `active_render`, y construye los kwargs de `bpy.ops.uv.unwrap` condicionalmente por versión
porque `use_original_bounds` existe en 5.x y **no** en 4.5; si necesitas texel density uniforme, pasa
`scale=False` a `bpy.ops.uv.pack_islands`.

## Motivo

Un UV map es un atributo de dominio `CORNER` y tipo `FLOAT2`, y su creación no necesita operador:
`UVLoopLayers.new(*, name='UVMap', do_init=True)` basta y es determinista. En cambio el desenvolvido sí
requiere operador, y su firma cambió entre ramas: la RNA de 5.2 incluye `use_original_bounds` y la de 4.5
no, de modo que pasarlo en 4.5 lanza `TypeError`. Dos defaults más causan fallos silenciosos:
`bpy.ops.uv.unwrap` actúa **solo sobre caras seleccionadas**, así que sin selección no hace nada y no
informa; y `bpy.ops.uv.pack_islands` tiene `scale=True`, lo que reescala cada isla y deshace la densidad
uniforme que acaba de conseguir `bpy.ops.uv.average_islands_scale`. Por último `active` y `active_render`
son propiedades independientes: se puede editar un UV map y renderizar otro sin ningún aviso.

## Procedimiento

```python
import bpy


def bkb_uv_layer(obj, name="UVMap"):
    me = obj.data
    layer = me.uv_layers.get(name)
    if layer is None:
        layer = me.uv_layers.new(name=name, do_init=True)
    layer.active = True
    layer.active_render = True
    return layer


def bkb_unwrap(obj, uv_name="UVMap", uniform_texel=True):
    layer = bkb_uv_layer(obj, uv_name)
    prev_mode = obj.mode

    kwargs = dict(method="CONFORMAL",          # ANGLE_BASED | CONFORMAL | MINIMUM_STRETCH
                  margin_method="SCALED",      # SCALED | ADD | FRACTION
                  margin=0.001,
                  correct_aspect=True,
                  fill_holes=False)
    if bpy.app.version >= (5, 0):
        kwargs["use_original_bounds"] = False   # no existe en 4.5

    with bpy.context.temp_override(object=obj, active_object=obj,
                                   selected_objects=[obj],
                                   selected_editable_objects=[obj]):
        bpy.ops.object.mode_set(mode="EDIT")
        try:
            bpy.ops.mesh.select_all(action="SELECT")   # el default es TOGGLE: nunca implícito
            bpy.ops.uv.unwrap(**kwargs)
            if uniform_texel:
                bpy.ops.uv.average_islands_scale(scale_uv=False, shear=False)
            bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True,
                                    rotate_method="ANY", scale=not uniform_texel,
                                    margin_method="SCALED", margin=0.001,
                                    shape_method="CONCAVE")
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")     # INV-12: restaurar contexto
    return layer


layer = bkb_unwrap(obj, "UVMap", uniform_texel=True)
```

## Verificación

```python
import bpy

me = obj.data

# 1. El UV map existe, es único con ese nombre y es el activo para edición y para render.
assert [l.name for l in me.uv_layers].count("UVMap") == 1
assert me.uv_layers["UVMap"].active and me.uv_layers["UVMap"].active_render

# 2. El kwarg de versión es correcto para esta build: se comprueba contra la RNA del operador.
props = bpy.ops.uv.unwrap.get_rna_type().properties.keys()
assert ("use_original_bounds" in props) == (bpy.app.version >= (5, 0))

# 3. El unwrap hizo algo: hay área UV no nula.
me.calc_loop_triangles()
uv = me.uv_layers["UVMap"].uv
area = 0.0
for t in me.loop_triangles:
    a, b, c = (uv[i].vector for i in t.loops)
    area += abs((b - a).cross(c - a)) * 0.5
assert area > 1e-9, "las UVs están colapsadas o no se desenvolvió nada"

# 4. Área UV mayor que 1.0 con todo dentro de [0,1] implica solape con certeza.
inside = all(0.0 <= uv[i].vector.x <= 1.0 and 0.0 <= uv[i].vector.y <= 1.0
             for i in range(len(uv)))
assert not (inside and area > 1.0), "solape de islas garantizado"

# 5. Modo restaurado.
assert obj.mode == "OBJECT"
```
