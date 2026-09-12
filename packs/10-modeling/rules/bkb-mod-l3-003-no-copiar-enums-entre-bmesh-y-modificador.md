---
id: BKB-MOD-L3-003
title: No copies identificadores de enum entre bmesh.ops y el modificador equivalente
pack: MOD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: []
conflicts_with: []
superseded_by: ""
tags: [enums, bmesh, triangulate, bevel, introspeccion]
verification: [V-MOD, V-GEO]
sources:
  - https://docs.blender.org/api/current/bmesh.ops.html
  - https://docs.blender.org/api/current/bpy.types.TriangulateModifier.html
  - https://docs.blender.org/api/current/bpy.types.BevelModifier.html
  - https://docs.blender.org/api/current/bpy_types_enum_items/modifier_triangulate_quad_method_items.html
  - https://docs.blender.org/api/current/bpy_types_enum_items/modifier_triangulate_ngon_method_items.html
---

# Vocabularios de enum separados

## Norma

Antes de asignar cualquier enum, valida el identificador contra la fuente correcta: la RNA del
modificador (`mod.bl_rna.properties[name].enum_items.keys()`) para los modificadores, y la página de
`bmesh.ops` para las operaciones de `bmesh`; nunca reutilices un valor de un subsistema en el otro.

## Motivo

`bmesh.ops` y los modificadores implementan operaciones equivalentes con **vocabularios de enum
distintos**, y el error no se detecta hasta la ejecución. `bmesh.ops.triangulate` acepta
`quad_method ∈ {BEAUTY, FIXED, ALTERNATE, SHORT_EDGE, LONG_EDGE}` y
`ngon_method ∈ {BEAUTY, EAR_CLIP}`, mientras que `TriangulateModifier` usa
`quad_method ∈ {BEAUTY, FIXED, FIXED_ALTERNATE, SHORTEST_DIAGONAL, LONGEST_DIAGONAL}` y
`ngon_method ∈ {BEAUTY, CLIP}`. Lo mismo ocurre con el bisel: en `bmesh.ops.bevel` los miter son
`'SHARP'` / `'ARC'` / `'PATCH'` y el default de `affect` es `'VERTICES'`, mientras que en
`BevelModifier` los miter llevan prefijo (`'MITER_SHARP'`, `'MITER_ARC'`, `'MITER_PATCH'`) y el default
de `affect` es `'EDGES'`. Y `bmesh.ops.symmetrize` usa direcciones con signo del estilo `'-X'`, que no
tienen nada que ver con el array de booleanos `use_axis` de `MirrorModifier`. Como la RNA expone los
valores válidos en tiempo de ejecución, validar por introspección es siempre posible y elimina la
categoría entera de error.

## Procedimiento

```python
import bpy
import bmesh

# Tabla de equivalencia, para no traducir de memoria.
TRIANGULATE_QUAD = {
    # intención          modificador               bmesh.ops
    "beauty":            ("BEAUTY",                "BEAUTY"),
    "fixed":             ("FIXED",                 "FIXED"),
    "fixed_alternate":   ("FIXED_ALTERNATE",       "ALTERNATE"),
    "shortest_diagonal": ("SHORTEST_DIAGONAL",     "SHORT_EDGE"),
    "longest_diagonal":  ("LONGEST_DIAGONAL",      "LONG_EDGE"),
}
TRIANGULATE_NGON = {
    "beauty": ("BEAUTY", "BEAUTY"),
    "clip":   ("CLIP",   "EAR_CLIP"),
}


def bkb_set_enum(owner, prop, value):
    """Asigna un enum validando contra la RNA del propio datablock."""
    valid = set(owner.bl_rna.properties[prop].enum_items.keys())
    if value not in valid:
        raise ValueError(f"{owner.bl_rna.identifier}.{prop}: {value!r} no está en {sorted(valid)}")
    setattr(owner, prop, value)
    return value


def bkb_triangulate_modifier(obj, intent="shortest_diagonal", ngon="beauty"):
    mod = obj.modifiers.get("BKB_Triangulate") or obj.modifiers.new("BKB_Triangulate", "TRIANGULATE")
    bkb_set_enum(mod, "quad_method", TRIANGULATE_QUAD[intent][0])
    bkb_set_enum(mod, "ngon_method", TRIANGULATE_NGON[ngon][0])
    mod.min_vertices = 5          # 4 triangula también los quads; 5 solo n-gons
    mod.keep_custom_normals = obj.data.has_custom_normals
    return mod


def bkb_triangulate_bmesh(obj, intent="shortest_diagonal", ngon="beauty"):
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces,
                              quad_method=TRIANGULATE_QUAD[intent][1],   # vocabulario bmesh
                              ngon_method=TRIANGULATE_NGON[ngon][1])
        bm.to_mesh(obj.data)
    finally:
        bm.free()
    obj.data.update()
```

## Verificación

```python
# 1. Los identificadores del modificador existen en esta build.
mod = obj.modifiers["BKB_Triangulate"]
assert mod.quad_method in mod.bl_rna.properties["quad_method"].enum_items.keys()
assert mod.ngon_method in mod.bl_rna.properties["ngon_method"].enum_items.keys()

# 2. Los vocabularios son efectivamente distintos: la tabla no es redundante.
mod_vocab = set(mod.bl_rna.properties["quad_method"].enum_items.keys())
assert "SHORTEST_DIAGONAL" in mod_vocab
assert "SHORT_EDGE" not in mod_vocab, "el vocabulario del modificador cambió: revisar la tabla"

# 3. El valor de bmesh.ops nunca se asignó al modificador ni al revés.
for intent, (mod_id, bm_id) in TRIANGULATE_QUAD.items():
    assert mod.quad_method != bm_id or mod_id == bm_id

# 4. Comportamiento: con min_vertices=5 los quads siguen siendo quads en el evaluado.
after = bkb_counts(obj, evaluated=True)
assert after["ngons"] == 0, "quedan n-gons tras triangular"
```
