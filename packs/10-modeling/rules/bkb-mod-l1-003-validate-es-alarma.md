---
id: BKB-MOD-L1-003
title: Trata un True de mesh.validate como alarma, no como éxito
pack: MOD
level: L1
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: [BKB-MOD-L1-002]
conflicts_with: []
superseded_by: ""
tags: [validate, construccion, integridad]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
---

# `mesh.validate()` y `validate_material_indices()`

## Norma

Ejecuta `mesh.validate(verbose=False)` y `mesh.validate_material_indices()` sobre toda malla construida
por código, y trata cualquier retorno `True` como fallo del generador que hay que reportar; no pases el
argumento `clean_customdata`.

## Motivo

La semántica del retorno es contraintuitiva: `validate()` devuelve `True` cuando **encontró geometría
inválida y la corrigió o eliminó**, y `False` cuando no había nada que corregir. Un `True` significa que
el generador produjo caras duplicadas, índices fuera de rango, aristas repetidas o loops inconsistentes,
y que Blender ha borrado geometría en silencio para dejar la malla utilizable: el conteo posterior ya no
coincide con lo que el algoritmo pretendía producir. `validate_material_indices()` es independiente y
devuelve `True` si tuvo que reasignar índices de material fuera de rango. El parámetro
`clean_customdata` está documentado en RNA como *Deprecated* y sin efecto, así que pasarlo solo añade
ruido y falsa sensación de control.

## Procedimiento

```python
import bpy


def bkb_validate_mesh(me, strict=True):
    """Valida y devuelve un reporte. `strict=True` aborta ante cualquier corrección."""
    report = {
        "name": me.name,
        "verts_before": len(me.vertices),
        "faces_before": len(me.polygons),
    }
    # Firma: validate(*, verbose=False, clean_customdata=True) — clean_customdata sin efecto.
    report["geometry_fixed"] = me.validate(verbose=False)
    report["material_indices_fixed"] = me.validate_material_indices()
    me.update()
    report["verts_after"] = len(me.vertices)
    report["faces_after"] = len(me.polygons)
    report["verts_lost"] = report["verts_before"] - report["verts_after"]
    report["faces_lost"] = report["faces_before"] - report["faces_after"]

    if strict and (report["geometry_fixed"] or report["material_indices_fixed"]):
        raise RuntimeError(
            f"{me.name}: validate() corrigió la malla "
            f"(geometry_fixed={report['geometry_fixed']}, "
            f"material_indices_fixed={report['material_indices_fixed']}, "
            f"verts_lost={report['verts_lost']}, faces_lost={report['faces_lost']})"
        )
    return report


report = bkb_validate_mesh(obj.data, strict=False)
```

## Verificación

```python
# La malla está limpia cuando una segunda pasada no encuentra nada que corregir.
assert obj.data.validate(verbose=False) is False, "quedan problemas tras la primera validación"
assert obj.data.validate_material_indices() is False

# Y no se perdió geometría por el camino.
assert report["verts_lost"] == 0, f"validate() eliminó {report['verts_lost']} vértices"
assert report["faces_lost"] == 0, f"validate() eliminó {report['faces_lost']} caras"
```
