---
id: BKB-MOD-L4-002
title: Procesa lotes con aislamiento por objeto, escritura por bloque y auditoría de data-blocks
pack: MOD
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: [BKB-MOD-L2-006, BKB-MOD-L3-001]
conflicts_with: []
superseded_by: ""
tags: [lote, produccion, foreach, datablocks, reporte, headless]
verification: [V-PERF, V-GEO, V-MOD]
sources:
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.Object.html
  - https://docs.blender.org/api/current/bpy.types.bpy_prop_collection.html
---

# Lotes de modelado

## Norma

En un lote, captura la excepción de cada objeto por separado y sigue con el siguiente, usa
`foreach_get` / `foreach_set` en lugar de bucles por elemento cuando escribas un campo en todo un
dominio, y audita el número de data-blocks al principio y al final del script.

## Motivo

Un lote sin aislamiento muere en el primer objeto problemático y deja la escena a medio procesar, sin
información sobre qué se hizo y qué no: el reporte final es lo único que el usuario tiene y debe decir
cuántos objetos fallaron y por qué. La escritura elemento a elemento sobre `mesh.vertices` cruza el puente
Python–C una vez por vértice, lo que es órdenes de magnitud más lento que `foreach_get`/`foreach_set`
sobre un array plano; con cientos de miles de vértices la diferencia decide si el script termina. Y estas
funciones no validan la longitud del buffer con mensajes útiles, así que el tamaño debe derivarse del
propio mesh. Por último, cada `to_mesh()`, cada `bmesh.new()` y cada `obj.data.copy()` crea estado que
sobrevive si no se libera: en un lote de 500 objetos eso son 500 fugas, y `INV-11` lo prohíbe.

## Procedimiento

```python
import bpy
import numpy as np


def bkb_offset_z(me, factor):
    """Escritura por bloque: una sola travesía Python–C por dominio."""
    n = len(me.vertices)                       # longitud derivada del mesh, no supuesta
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3)
    co[:, 2] *= factor
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def bkb_batch(targets, process):
    meshes_before = len(bpy.data.meshes)
    orphans_before = {m.name for m in bpy.data.meshes
                      if m.users == 0 and not m.use_fake_user}
    prev_mode = bpy.context.mode
    report = []

    for obj in targets:
        entry = {"name": obj.name, "status": "ok"}
        try:
            if obj.type != "MESH":
                raise TypeError(f"tipo {obj.type}, se esperaba MESH")
            entry["before"] = bkb_counts(obj, evaluated=True)
            process(obj)
            entry["after"] = bkb_counts(obj, evaluated=True)
            entry["delta_faces"] = entry["after"]["faces"] - entry["before"]["faces"]
        except Exception as exc:               # aislamiento deliberado por objeto
            entry["status"] = "error"
            entry["error"] = f"{type(exc).__name__}: {exc}"
        report.append(entry)

    summary = {
        "total": len(report),
        "ok": sum(1 for e in report if e["status"] == "ok"),
        "errors": [(e["name"], e["error"]) for e in report if e["status"] == "error"],
        "meshes_delta": len(bpy.data.meshes) - meshes_before,
        "new_orphans": sorted({m.name for m in bpy.data.meshes
                               if m.users == 0 and not m.use_fake_user} - orphans_before),
        "mode_before": prev_mode,
        "mode_after": bpy.context.mode,
        "blender": bpy.app.version_string,
    }
    return report, summary


report, summary = bkb_batch(targets, lambda o: bkb_offset_z(o.data, 0.5))
print(f"{summary['ok']}/{summary['total']} procesados; errores: {len(summary['errors'])}")
```

## Verificación

```python
# 1. El lote terminó y el reporte cubre todos los objetos.
assert summary["total"] == len(targets)
assert len(report) == len(targets)

# 2. Los fallos están enumerados con causa, no silenciados.
for name, err in summary["errors"]:
    assert err and ":" in err, f"error sin causa para {name}"

# 3. Higiene de data-blocks: ningún huérfano nuevo sin justificar.
assert summary["new_orphans"] == [], f"data-blocks huérfanos: {summary['new_orphans']}"

# 4. Contexto restaurado (INV-12).
assert summary["mode_after"] == summary["mode_before"]

# 5. Cada objeto correcto tiene delta medido sobre el evaluado.
for e in report:
    if e["status"] == "ok":
        assert "delta_faces" in e and isinstance(e["delta_faces"], int)
```
