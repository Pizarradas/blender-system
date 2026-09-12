---
id: BKB-MOD-L2-006
title: Verifica el efecto de los modificadores sobre el mesh evaluado y libera con to_mesh_clear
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
tags: [depsgraph, evaluado, to_mesh, verificacion, datablocks]
verification: [V-MOD, V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.Object.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bmesh.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/introduction.html
---

# Verificación sobre el mesh evaluado

## Norma

Mide el efecto de cualquier modificador sobre `obj.evaluated_get(depsgraph).to_mesh()`, nunca sobre
`obj.data`, y libera siempre el mesh temporal con `to_mesh_clear()` dentro de un `finally`.

## Motivo

Un modificador no altera el data-block: el stack se evalúa para producir un mesh derivado y el `Mesh`
original queda intacto. Por eso `len(obj.data.polygons)` es idéntico antes y después de añadir un
`SUBSURF`, y quien mide ahí concluye que el modificador falló cuando en realidad funciona. El mesh
evaluado se obtiene del depsgraph, y `Object.to_mesh(*, preserve_all_data_layers=False, depsgraph=None)`
crea un data-block temporal que permanece vivo mientras no se llame a `to_mesh_clear()`: sin ese cierre
el fichero acumula meshes en cada ejecución, lo que `INV-11` prohíbe. Además, tras escribir propiedades
el depsgraph no se ha reevaluado necesariamente, así que hay que forzar
`bpy.context.view_layer.update()` antes de medir.

## Procedimiento

```python
import bpy
import contextlib


@contextlib.contextmanager
def bkb_evaluated_mesh(obj, preserve_layers=False):
    """Cede el mesh evaluado del objeto y lo libera siempre."""
    bpy.context.view_layer.update()          # el depsgraph no se reevalúa solo
    dg = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj.evaluated_get(dg)
    me = obj_eval.to_mesh(preserve_all_data_layers=preserve_layers, depsgraph=dg)
    try:
        yield me
    finally:
        obj_eval.to_mesh_clear()


def bkb_counts(obj, evaluated=True):
    if not evaluated:
        return _counts(obj.data)
    with bkb_evaluated_mesh(obj) as me:
        return _counts(me)


def _counts(me):
    me.calc_loop_triangles()
    ngons = sum(1 for p in me.polygons if p.loop_total > 4)
    tris = sum(1 for p in me.polygons if p.loop_total == 3)
    return {
        "verts": len(me.vertices),
        "faces": len(me.polygons),
        "loops": len(me.loops),
        "tris_render": len(me.loop_triangles),
        "ngons": ngons,
        "tris": tris,
        "quads": len(me.polygons) - ngons - tris,
        "uv_layers": [layer.name for layer in me.uv_layers],
        "custom_normals": me.has_custom_normals,
        "normals_domain": me.normals_domain,
    }


meshes_before = len(bpy.data.meshes)
base = bkb_counts(obj, evaluated=False)
before = bkb_counts(obj, evaluated=True)
# ... MUTATE: añadir o configurar modificadores ...
after = bkb_counts(obj, evaluated=True)
```

## Verificación

```python
# 1. El data-block NO cambió: los modificadores no son destructivos.
assert bkb_counts(obj, evaluated=False) == base, "algo mutó obj.data; se esperaba no destructivo"

# 2. El evaluado SÍ cambió, y con delta declarado.
delta = after["faces"] - before["faces"]
assert delta != 0, "el stack no produjo ningún cambio en el mesh evaluado"

# 3. No se filtraron data-blocks temporales.
assert len(bpy.data.meshes) == meshes_before, "to_mesh_clear() no se ejecutó en algún camino"
orphans = [m.name for m in bpy.data.meshes if m.users == 0 and not m.use_fake_user]
assert orphans == [], f"meshes huérfanos: {orphans}"

# 4. El presupuesto de render se mide sobre el evaluado, no sobre el original.
assert after["tris_render"] <= tri_budget, f"{after['tris_render']} > {tri_budget}"
```
