---
id: RCP-MOD-001
kind: recipe
title: Mesh construido desde listas de vértices y caras, validado y con normales coherentes
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: ["nombre del objeto", "lista de vértices (x,y,z)", "lista de caras (índices)", "sombreado smooth/flat"]
outputs: ["Object de tipo MESH enlazado a la colección activa", "reporte de conteos y validación"]
idempotent: true
destructive: false
cost: low
requires: [BKB-MOD-L1-002, BKB-MOD-L1-003, BKB-MOD-L1-001]
tags: [from_pydata, construccion, validate, normales]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bmesh.ops.html
  - https://docs.blender.org/api/current/bpy.types.Object.html
---

# Mesh desde listas

## Objetivo

Crear un objeto de malla a partir de listas Python, con aristas derivadas, geometría validada y winding
coherente, sin depender de operadores ni del contexto.

## Criterio de aceptación

- `len(mesh.vertices)` y `len(mesh.polygons)` coinciden exactamente con las listas de entrada.
- `len(mesh.edges) > 0`: las aristas se derivaron con `mesh.update(calc_edges=True)`.
- `mesh.validate(verbose=False)` devuelve `False` en una segunda pasada.
- Si la malla es cerrada, `bm.calc_volume(signed=True) > 0`.
- Ninguna cara con área menor que `1e-8`.
- Volver a ejecutar la receta con el mismo nombre no crea un objeto duplicado.

## Precondiciones

- Blender 4.5 LTS o superior; verificado también en 5.2.
- Object Mode. No requiere objeto activo ni selección.
- Las caras se declaran con índices en sentido antihorario visto desde el exterior.

## Procedimiento

```python
import bpy
import bmesh


def rcp_mod_001(name, verts, faces, smooth=False, collection=None):
    # 1. PROBE — lectura, sin mutación
    existing = bpy.data.objects.get(name)
    report = {"name": name, "reused": existing is not None,
              "verts_in": len(verts), "faces_in": len(faces)}
    if existing is not None and existing.type != "MESH":
        raise TypeError(f"{name} ya existe y no es MESH: {existing.type}")

    # 2. ACT — API de datos, sin operadores, idempotente
    me = bpy.data.meshes.new(f"{name}_mesh")
    me.from_pydata(verts, [], faces, shade_flat=not smooth)
    me.update(calc_edges=True)

    report["geometry_fixed"] = me.validate(verbose=False)
    report["material_indices_fixed"] = me.validate_material_indices()

    bm = bmesh.new()
    try:
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        report["non_manifold_edges"] = sum(1 for e in bm.edges if not e.is_manifold)
        report["boundary_edges"] = sum(1 for e in bm.edges if e.is_boundary)
        report["degenerate_faces"] = sum(1 for f in bm.faces if f.calc_area() < 1e-8)
        bm.to_mesh(me)
        report["volume_signed"] = bm.calc_volume(signed=True)
    finally:
        bm.free()
    me.update()

    if existing is not None:
        old = existing.data
        existing.data = me
        obj = existing
        if old.users == 0 and not old.use_fake_user:
            bpy.data.meshes.remove(old)
    else:
        obj = bpy.data.objects.new(name, me)
        (collection or bpy.context.collection).objects.link(obj)

    # 3. VERIFY — aserciones sobre el resultado
    report.update(verts=len(me.vertices), edges=len(me.edges), faces=len(me.polygons))
    assert report["verts"] == len(verts), f"{report['verts']} != {len(verts)}"
    assert report["faces"] == len(faces), f"{report['faces']} != {len(faces)}"
    assert report["edges"] > 0, "mesh.update(calc_edges=True) no derivó aristas"
    assert report["degenerate_faces"] == 0
    assert me.validate(verbose=False) is False
    report["closed"] = report["non_manifold_edges"] == 0 and report["boundary_edges"] == 0
    if report["closed"]:
        assert report["volume_signed"] > 0.0, "winding invertido en una malla cerrada"
    return obj, report


V = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
     (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
     (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
obj, report = rcp_mod_001("BKB_cube", V, F, smooth=False)
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| `len(mesh.vertices)` / `len(mesh.polygons)` | V-GEO | igual a las listas de entrada |
| `len(mesh.edges)` | V-GEO | `> 0` (aristas derivadas) |
| `mesh.validate(verbose=False)` en 2ª pasada | V-GEO | `False` |
| `mesh.validate_material_indices()` | V-GEO | `False` |
| caras con `calc_area() < 1e-8` | V-GEO | `0` |
| `bm.calc_volume(signed=True)` si es cerrada | V-GEO | `> 0` |
| objetos con ese nombre | V-GEO | exactamente `1` tras dos ejecuciones |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| `len(mesh.edges) == 0` | no se llamó a `mesh.update(calc_edges=True)` tras pasar `edges=[]` | añadir la llamada; `from_pydata` no deriva aristas por sí mismo |
| Todas las caras salen flat aunque se pidió smooth | `from_pydata` tiene `shade_flat=True` por defecto | pasar `shade_flat=False` o llamar a `mesh.shade_smooth()` |
| `validate()` devuelve `True` y el conteo baja | el generador produjo caras duplicadas o índices fuera de rango | corregir el generador; un `True` es alarma, no éxito (`PIT-MOD-025`) |
| Volumen firmado negativo | winding invertido en la lista de caras | `bmesh.ops.recalc_face_normals`, ya incluido; si persiste, revisar el orden declarado |
| Aparece `BKB_cube.001` | se creó un objeto nuevo en lugar de reemplazar el data-block | usar la rama `existing` de la receta |

## Reversión

La receta no muta nada preexistente salvo el data-block del objeto homónimo. Si VERIFY falla:
`bpy.data.objects.remove(obj, do_unlink=True)` y `bpy.data.meshes.remove(me)` si quedó con
`users == 0`. Si se reutilizó un objeto existente, el `Mesh` anterior ya se eliminó, por lo que en
escenas con datos valiosos hay que hacer `snap = obj.data.copy(); snap.use_fake_user = True` antes de
ejecutar.
