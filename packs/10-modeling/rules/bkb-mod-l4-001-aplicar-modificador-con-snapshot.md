---
id: BKB-MOD-L4-001
title: Aplica modificadores solo con snapshot previo, temp_override y control de multiusuario
pack: MOD
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: [BKB-MOD-L2-006]
conflicts_with: []
superseded_by: ""
tags: [modifier_apply, destructivo, snapshot, temp_override, multiusuario]
verification: [V-MOD, V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.Object.html
---

# Aplicar un modificador

## Norma

Aplica un modificador solo con snapshot previo del data-block, dentro de un
`bpy.context.temp_override` que declare `object`, `active_object` y `selected_editable_objects`, en
Object Mode, y tras comprobar `obj.data.users == 1` o pasar `single_user=True` de forma deliberada.

## Motivo

`bpy.ops.object.modifier_apply(*, modifier='', report=False, merge_customdata=True, single_user=False, all_keyframes=False, use_selected_objects=False)`
es la única vía para aplicar: no existe equivalente en la API de datos. Es destructiva y no reversible
sin snapshot, porque en `--background` no hay pila de undo fiable y en un lote el undo no es granular por
objeto, lo que hace que `INV-06` exija el respaldo explícito. Depende además del contexto: sin override
actúa sobre el objeto activo, que en headless puede no ser el que se cree. Falla si el `Mesh` está
compartido por varios objetos, y `single_user=True` no resuelve el problema sino que **crea una copia
nueva del data-block**, subiendo el conteo y rompiendo el vínculo con los otros usuarios. Por último
`merge_customdata=True`, que es el default, fusiona los datos de loops que comparten vértice y puede
alterar las UVs sin avisar.

## Procedimiento

```python
import bpy


def bkb_snapshot(obj, tag="apply"):
    snap = obj.data.copy()
    snap.name = f"BKB_snap_{tag}_{obj.data.name}"
    snap.use_fake_user = True
    return snap


def bkb_apply_modifier(obj, mod, allow_single_user=False, merge_customdata=None):
    assert obj.type == "MESH"
    assert obj.mode == "OBJECT", f"se esperaba OBJECT, hay {obj.mode}"
    assert mod.name in obj.modifiers, "el modificador ya no está en el stack"

    if obj.data.users > 1 and not allow_single_user:
        raise RuntimeError(
            f"{obj.name}: mesh multiusuario (users={obj.data.users}); "
            f"aplicar requiere single_user=True, que duplica el data-block"
        )

    # Si hay UVs y no se decide explícitamente, no fusionar customdata.
    if merge_customdata is None:
        merge_customdata = len(obj.data.uv_layers) == 0

    snap = bkb_snapshot(obj, tag=mod.type.lower())
    before = {"faces": len(obj.data.polygons),
              "uv": sorted(l.name for l in obj.data.uv_layers),
              "mod_names": [m.name for m in obj.modifiers]}
    name = mod.name

    with bpy.context.temp_override(object=obj, active_object=obj,
                                   selected_objects=[obj],
                                   selected_editable_objects=[obj]):
        bpy.ops.object.modifier_apply(modifier=name,
                                      single_user=allow_single_user,
                                      merge_customdata=merge_customdata,
                                      use_selected_objects=False)

    return {"snapshot": snap.name, "applied": name, "before": before,
            "after": {"faces": len(obj.data.polygons),
                      "uv": sorted(l.name for l in obj.data.uv_layers),
                      "mod_names": [m.name for m in obj.modifiers]}}


def bkb_restore(obj, snap_name):
    snap = bpy.data.meshes[snap_name]
    old = obj.data
    obj.data = snap
    if old.users == 0 and not old.use_fake_user:
        bpy.data.meshes.remove(old)
```

## Verificación

```python
# 1. El modificador desapareció del stack y solo ese.
assert result["applied"] not in [m.name for m in obj.modifiers]
assert set(result["after"]["mod_names"]) == set(result["before"]["mod_names"]) - {result["applied"]}

# 2. Si el modificador era de tipo generate, el conteo del data-block cambió.
GENERATE = {"ARRAY", "BEVEL", "BOOLEAN", "MIRROR", "SOLIDIFY", "SUBSURF",
            "REMESH", "DECIMATE", "WELD", "TRIANGULATE", "SCREW", "SKIN", "WIREFRAME"}
if applied_type in GENERATE:
    assert result["after"]["faces"] != result["before"]["faces"], "aplicado sin efecto"

# 3. Las UV maps sobrevivieron con los mismos nombres.
assert result["after"]["uv"] == result["before"]["uv"], "merge_customdata alteró las UVs"

# 4. El snapshot existe y permite revertir.
snap = bpy.data.meshes[result["snapshot"]]
assert snap.use_fake_user and len(snap.polygons) == result["before"]["faces"]

# 5. La malla resultante es válida.
assert obj.data.validate(verbose=False) is False
assert obj.mode == "OBJECT"
```
