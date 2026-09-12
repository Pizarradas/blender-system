---
id: RCP-MOD-007
kind: recipe
title: Limpieza de mesh con bmesh (doubles, geometría suelta, caras degeneradas) con conteos antes y después
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: ["objeto MESH", "fracción de tolerancia relativa", "flags: doubles / loose / degenerate / normals"]
outputs: ["mesh limpio en su data-block", "reporte con deltas por fase y validación"]
idempotent: true
destructive: true
cost: low
requires: [BKB-MOD-L1-001, BKB-MOD-L2-005, BKB-MOD-L1-003]
tags: [bmesh, limpieza, doubles, degenerate, loose, normales, orden]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bmesh.ops.html
  - https://docs.blender.org/api/current/bmesh.html
  - https://docs.blender.org/api/current/bmesh.types.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
---

# Limpieza con `bmesh`

## Objetivo

Eliminar duplicados, geometría suelta y caras degeneradas de una malla en un único ciclo de `bmesh`, en el
orden correcto, con la tolerancia derivada del tamaño real del objeto y con evidencia numérica de qué
eliminó cada fase.

## Criterio de aceptación

- El reporte tiene un delta por fase, no solo un total.
- Tras la limpieza: `doubles == 0`, `loose_verts == 0`, `wire_edges == 0`, `degenerate_faces == 0`.
- `mesh.validate(verbose=False)` devuelve `False`.
- La segunda ejecución consecutiva no elimina nada: todos los deltas son `0` (idempotencia real).
- El bounding box no cambia más de la tolerancia usada: la limpieza no deforma el modelo.
- `len(bpy.data.meshes)` no cambia: el `BMesh` se liberó.

## Precondiciones

- Objeto `MESH` en Object Mode. En Edit Mode hay que usar `bmesh.from_edit_mesh` y
  `bmesh.update_edit_mesh`, no `from_mesh` / `to_mesh`.
- La malla no debe tener custom split normals que se quieran conservar: cambiar la topología las invalida.
- Blender 4.5 LTS o superior.

## Procedimiento

```python
import bpy
import bmesh
import mathutils


def _diag(me):
    if not me.vertices:
        return 0.0
    xs = [v.co for v in me.vertices]
    lo = mathutils.Vector([min(c[i] for c in xs) for i in range(3)])
    hi = mathutils.Vector([max(c[i] for c in xs) for i in range(3)])
    return (hi - lo).length


def _snapshot_bounds(me):
    """(min_x, min_y, min_z, max_x, max_y, max_z) en espacio local."""
    if not me.vertices:
        return (0.0,) * 6
    co = [v.co for v in me.vertices]
    return (tuple(min(c[i] for c in co) for i in range(3))
            + tuple(max(c[i] for c in co) for i in range(3)))


def rcp_mod_007(obj, frac=1e-4, doubles=True, loose=True, degenerate=True, normals=True):
    # 1. PROBE
    assert obj.type == "MESH" and obj.mode == "OBJECT"
    me = obj.data
    if me.has_custom_normals:
        raise RuntimeError(f"{obj.name}: custom split normals presentes; limpiar topología las invalida")

    dist = max(_diag(me) * frac, 1e-6)
    meshes_before = len(bpy.data.meshes)
    bounds_before = _snapshot_bounds(me)
    phases = {}

    # 2. ACT — un solo ciclo bmesh, orden: doubles -> loose -> degenerate -> normales
    bm = bmesh.new()
    try:
        bm.from_mesh(me)
        start = (len(bm.verts), len(bm.edges), len(bm.faces))

        if doubles:
            n0 = len(bm.verts)
            found = bmesh.ops.find_doubles(bm, verts=bm.verts[:], keep_verts=[], dist=dist)
            if found["targetmap"]:
                bmesh.ops.weld_verts(bm, targetmap=found["targetmap"])
            phases["doubles_removed"] = n0 - len(bm.verts)

        if loose:
            stray_v = [v for v in bm.verts if not v.link_edges]
            stray_e = [e for e in bm.edges if e.is_wire]
            phases["loose_verts_removed"] = len(stray_v)
            phases["wire_edges_removed"] = len(stray_e)
            if stray_e:
                bmesh.ops.delete(bm, geom=stray_e, context="EDGES")
            if stray_v:
                bmesh.ops.delete(bm, geom=stray_v, context="VERTS")

        if degenerate:
            n0 = len(bm.faces)
            bmesh.ops.dissolve_degenerate(bm, dist=dist, edges=bm.edges[:])
            phases["degenerate_faces_removed"] = n0 - len(bm.faces)

        if normals:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            phases["normals_recalculated"] = len(bm.faces)

        end = (len(bm.verts), len(bm.edges), len(bm.faces))
        residual = {
            "doubles": len(bmesh.ops.find_doubles(bm, verts=bm.verts[:], keep_verts=[],
                                                  dist=dist)["targetmap"]),
            "loose_verts": sum(1 for v in bm.verts if not v.link_edges),
            "wire_edges": sum(1 for e in bm.edges if e.is_wire),
            "degenerate_faces": sum(1 for f in bm.faces if f.calc_area() < 1e-8),
            "non_manifold_edges": sum(1 for e in bm.edges if not e.is_manifold),
        }
        bm.to_mesh(me)
    finally:
        bm.free()                     # obligatorio: bmesh.new() no lo gestiona Blender
    me.update()

    # 3. VERIFY
    report = {"object": obj.name, "tolerance": dist, "phases": phases,
              "before": {"verts": start[0], "edges": start[1], "faces": start[2]},
              "after": {"verts": end[0], "edges": end[1], "faces": end[2]},
              "residual": residual,
              "validate_fixed": me.validate(verbose=False),
              "meshes_delta": len(bpy.data.meshes) - meshes_before,
              "blender": bpy.app.version_string}

    assert residual["doubles"] == 0, f"quedan {residual['doubles']} duplicados"
    assert residual["loose_verts"] == 0 and residual["wire_edges"] == 0
    assert residual["degenerate_faces"] == 0
    assert report["validate_fixed"] is False, "validate() tuvo que corregir: la limpieza dejó basura"
    assert report["meshes_delta"] == 0, "fuga de data-blocks"
    bounds_after = _snapshot_bounds(me)
    assert all(abs(a - b) <= dist * 2 for a, b in zip(bounds_before, bounds_after)), \
        "el bounding box se movió más que la tolerancia: la limpieza deformó el modelo"
    return report


report = rcp_mod_007(obj, frac=1e-4)
print(report["phases"], "->", report["after"])
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| `residual["doubles"]` | V-GEO | `0` |
| `residual["loose_verts"]`, `residual["wire_edges"]` | V-GEO | `0` |
| `residual["degenerate_faces"]` | V-GEO | `0` |
| `mesh.validate(verbose=False)` | V-GEO | `False` |
| `len(bpy.data.meshes)` antes vs después | V-GEO | idéntico |
| bounding box antes vs después | V-GEO | diferencia `<= 2 * tolerance` |
| segunda ejecución | V-GEO | todos los deltas de `phases` a `0` |
| `report["tolerance"]` | V-GEO | `>= 1e-6`, relativa a la diagonal |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| No elimina nada | `dist` por defecto en `bmesh.ops` es `0` | pasar `dist` explícito, derivado de la diagonal (`PIT-MOD-007`) |
| Desaparecen partes enteras del modelo | `dist` demasiado grande para la escala | bajar `frac`; el assert de bounding box lo detecta |
| `ReferenceError: BMesh data of type BMVert has been removed` | se guardaron referencias a elementos y luego se borró geometría | recolectar índices, no elementos; o rehacer la lista tras cada `bmesh.ops` |
| El sombreado se rompe tras limpiar | había custom split normals; la topología cambió | la receta aborta antes; limpiarlas de forma deliberada o usar `mode` sin cambios topológicos |
| Blender consume memoria tras muchas llamadas | falta `bm.free()` | el `try/finally` de la receta lo garantiza |
| `dissolve_degenerate` no borra caras claramente finas | su criterio es la longitud de arista, no el área de cara | limpiar los duplicados primero, que es lo que hace la receta, y subir `dist` |
| Normales aún invertidas | `recalc_face_normals` calcula "exterior" y falla en mallas abiertas | verificar `calc_volume(signed=True) > 0` solo si la malla es cerrada |

## Reversión

La receta muta el data-block, así que la reversión exige snapshot previo:

```python
snap = obj.data.copy()
snap.name = f"BKB_snapshot_{obj.data.name}"
snap.use_fake_user = True

# reversión
old, obj.data = obj.data, snap
snap.use_fake_user = False
if old.users == 0 and not old.use_fake_user:
    bpy.data.meshes.remove(old)
```

Si VERIFY falla, restaurar y reportar el motivo en lugar de reintentar con otra tolerancia a ciegas.
