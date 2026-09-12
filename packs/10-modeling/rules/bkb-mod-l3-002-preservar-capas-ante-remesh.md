---
id: BKB-MOD-L3-002
title: Haz snapshot y reporta las capas de datos antes de cualquier remesh destructivo
pack: MOD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: [BKB-MOD-L3-001]
conflicts_with: []
superseded_by: ""
tags: [remesh, retopologia, atributos, snapshot, multires, reversibilidad]
verification: [V-GEO, V-PERF]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.MultiresModifier.html
---

# Snapshot y capas de datos ante un remesh

## Norma

Antes de `bpy.ops.object.voxel_remesh()` o `bpy.ops.object.quadriflow_remesh()`, comprueba que el objeto
no tiene un modificador `MULTIRES`, guarda un snapshot del data-block con `use_fake_user = True`, y
registra el inventario de UV maps, atributos y `has_custom_normals` para compararlo después.

## Motivo

La documentación de `voxel_remesh` advierte de que "All data layers will be lost", y el manual de
retopología añade dos restricciones duras: "Remeshing only works on the original mesh data – it ignores
modifiers, shape keys and so on. Remeshing is not possible on objects with a Multiresolution Modifier".
Es decir: la operación no es reversible, no respeta el stack, y falla o se comporta de forma inesperada
si hay Multires. `quadriflow_remesh` sí tiene `preserve_attributes` (default `False`), pero
`voxel_remesh` no ofrece esa opción y lee su configuración de `mesh.remesh_voxel_size`,
`mesh.remesh_voxel_adaptivity` y `mesh.use_remesh_preserve_*`. Como no hay undo fiable en headless,
`INV-06` obliga a un snapshot explícito; y como un UV map puede sobrevivir en nombre pero quedar
inservible, la verificación tiene que comparar inventarios y no solo contar capas.

## Procedimiento

```python
import bpy


def bkb_layers_report(me):
    return {
        "uv": sorted(layer.name for layer in me.uv_layers),
        "color": sorted(layer.name for layer in me.color_attributes),
        "attrs": sorted((a.name, a.domain, a.data_type) for a in me.attributes),
        "custom_normals": me.has_custom_normals,
        "verts": len(me.vertices),
        "faces": len(me.polygons),
    }


def bkb_snapshot(obj, tag="pre"):
    snap = obj.data.copy()
    snap.name = f"BKB_snap_{tag}_{obj.data.name}"
    snap.use_fake_user = True          # INV-11: sobrevive al guardado
    return snap


def bkb_restore(obj, snap):
    old = obj.data
    obj.data = snap
    if old.users == 0 and not old.use_fake_user:
        bpy.data.meshes.remove(old)


def bkb_voxel_remesh(obj, voxel_size, adaptivity=0.0, preserve_attributes=True):
    assert obj.type == "MESH"
    if any(m.type == "MULTIRES" for m in obj.modifiers):
        raise RuntimeError(f"{obj.name}: Remesh no es posible con un modificador MULTIRES")

    before = bkb_layers_report(obj.data)
    snap = bkb_snapshot(obj, "remesh")

    me = obj.data
    me.remesh_mode = "VOXEL"                       # VOXEL | QUAD
    me.remesh_voxel_size = voxel_size
    me.remesh_voxel_adaptivity = adaptivity
    me.use_remesh_preserve_volume = True
    me.use_remesh_preserve_attributes = preserve_attributes
    me.use_remesh_fix_poles = True

    with bpy.context.temp_override(object=obj, active_object=obj,
                                   selected_objects=[obj],
                                   selected_editable_objects=[obj]):
        bpy.ops.object.voxel_remesh()

    after = bkb_layers_report(obj.data)
    return {"snapshot": snap.name, "before": before, "after": after,
            "lost_uv": sorted(set(before["uv"]) - set(after["uv"]))}
```

## Verificación

```python
# 1. Precondición: no había Multires.
assert not any(m.type == "MULTIRES" for m in obj.modifiers)

# 2. El snapshot existe, es un data-block distinto y sobrevive al guardado.
snap = bpy.data.meshes[result["snapshot"]]
assert snap is not obj.data
assert snap.use_fake_user is True
assert snap.polygons and len(snap.polygons) == result["before"]["faces"]

# 3. El remesh produjo topología nueva y no vacía.
assert result["after"]["faces"] > 0
assert result["after"]["faces"] != result["before"]["faces"]

# 4. Las pérdidas de capas están reportadas, no silenciadas.
assert isinstance(result["lost_uv"], list)
if result["lost_uv"]:
    print(f"AVISO: UV maps perdidos en el remesh: {result['lost_uv']}")

# 5. Reversibilidad comprobada: restaurar devuelve el conteo original.
bkb_restore(obj, snap)
assert len(obj.data.polygons) == result["before"]["faces"]
```
