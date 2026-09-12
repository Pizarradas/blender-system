---
id: RCP-MOD-002
kind: recipe
title: Informe de salud topológica de una malla, sin mutar nada
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: ["objeto MESH", "fracción de tolerancia relativa (por defecto 1e-4)"]
outputs: ["dict con conteos, salud, capas de datos y avisos", "lista de avisos legibles"]
idempotent: true
destructive: false
cost: low
requires: [BKB-MOD-L1-001, BKB-MOD-L2-005, BKB-MOD-L2-006]
tags: [auditoria, probe, manifold, doubles, degenerate, escala]
verification: [V-GEO, V-MOD]
sources:
  - https://docs.blender.org/api/current/bmesh.types.html
  - https://docs.blender.org/api/current/bmesh.ops.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.Object.html
---

# Informe de salud topológica

## Objetivo

Producir un diagnóstico completo y reproducible del estado de una malla —topología, normales, capas de
datos, escala y coste— sin modificar absolutamente nada, para decidir con datos qué operación aplicar
después.

## Criterio de aceptación

- El informe incluye `non_manifold_edges`, `boundary_edges`, `wire_edges`, `loose_verts`,
  `degenerate_faces`, `doubles`, `poles`, `volume_signed` y la distribución quads/tris/ngons.
- El informe incluye conteos del data-block **y** del mesh evaluado.
- La tolerancia usada es relativa a la diagonal del bounding box y aparece en el informe.
- Ejecutar la receta dos veces produce el mismo informe y no cambia `len(bpy.data.meshes)`.
- Ningún conteo de la escena cambia: la receta es de solo lectura.

## Precondiciones

- Objeto de tipo `MESH`, en Object Mode (en Edit Mode los datos del data-block pueden estar desfasados).
- Blender 4.5 LTS o superior.

## Procedimiento

```python
import bpy
import bmesh
import mathutils


def _bbox_diag(obj):
    pts = [obj.matrix_world @ mathutils.Vector(c) for c in obj.bound_box]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
    hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    return (hi - lo).length


def _counts(me):
    me.calc_loop_triangles()
    ngons = sum(1 for p in me.polygons if p.loop_total > 4)
    tris = sum(1 for p in me.polygons if p.loop_total == 3)
    return {"verts": len(me.vertices), "edges": len(me.edges), "faces": len(me.polygons),
            "loops": len(me.loops), "tris_render": len(me.loop_triangles),
            "ngons": ngons, "tris": tris, "quads": len(me.polygons) - ngons - tris}


def rcp_mod_002(obj, frac=1e-4):
    # 1. PROBE — todo es lectura
    assert obj.type == "MESH", f"{obj.name} no es MESH"
    assert obj.mode == "OBJECT", f"se esperaba OBJECT, hay {obj.mode}"
    meshes_before = len(bpy.data.meshes)

    diag = _bbox_diag(obj)
    dist = max(diag * frac, 1e-6)
    me = obj.data

    info = {"object": obj.name, "mesh": me.name, "blender": bpy.app.version_string,
            "bbox_diag": diag, "tolerance": dist,
            "scale": tuple(obj.scale),
            "base": _counts(me),
            "layers": {"uv": sorted(l.name for l in me.uv_layers),
                       "color": sorted(l.name for l in me.color_attributes),
                       "attrs": sorted((a.name, a.domain, a.data_type) for a in me.attributes)},
            "normals": {"domain": me.normals_domain,
                        "custom": me.has_custom_normals,
                        "sharp_edge_attr": "sharp_edge" in me.attributes,
                        "sharp_face_attr": "sharp_face" in me.attributes},
            "modifiers": [(i, m.name, m.type, m.show_viewport, m.show_render)
                          for i, m in enumerate(obj.modifiers)]}

    bm = bmesh.new()
    try:
        bm.from_mesh(me)
        doubles = bmesh.ops.find_doubles(bm, verts=bm.verts, keep_verts=[], dist=dist)
        info["health"] = {
            "non_manifold_edges": sum(1 for e in bm.edges if not e.is_manifold),
            "boundary_edges": sum(1 for e in bm.edges if e.is_boundary),
            "wire_edges": sum(1 for e in bm.edges if e.is_wire),
            "loose_verts": sum(1 for v in bm.verts if not v.link_edges),
            "degenerate_faces": sum(1 for f in bm.faces if f.calc_area() < 1e-8),
            "doubles": len(doubles["targetmap"]),
            "poles": sum(1 for v in bm.verts if len(v.link_edges) not in (0, 3, 4)),
            "volume_signed": bm.calc_volume(signed=True),
        }
    finally:
        bm.free()
    info["health"]["closed"] = (info["health"]["non_manifold_edges"] == 0
                                and info["health"]["boundary_edges"] == 0)

    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj.evaluated_get(dg)
    me_eval = obj_eval.to_mesh()
    try:
        info["evaluated"] = _counts(me_eval)
    finally:
        obj_eval.to_mesh_clear()

    # Avisos derivados, no juicios de valor
    warn = []
    sx, sy, sz = obj.scale
    if not (abs(sx - sy) < 1e-4 and abs(sy - sz) < 1e-4):
        warn.append(f"escala no uniforme {tuple(obj.scale)}: Bevel/Solidify/Shrinkwrap darán resultados desiguales")
    if info["health"]["non_manifold_edges"]:
        warn.append(f"{info['health']['non_manifold_edges']} aristas non-manifold: Boolean MANIFOLD no funcionará")
    if info["health"]["doubles"]:
        warn.append(f"{info['health']['doubles']} vértices duplicados con dist={dist:.3g}")
    if info["health"]["degenerate_faces"]:
        warn.append(f"{info['health']['degenerate_faces']} caras de área ~0")
    if info["health"]["closed"] and info["health"]["volume_signed"] < 0:
        warn.append("volumen firmado negativo: winding invertido global")
    if info["base"]["ngons"]:
        warn.append(f"{info['base']['ngons']} n-gons: problemático si se va a subdividir o deformar")
    if me.has_custom_normals:
        warn.append("hay custom split normals: cualquier cambio de topología las invalida")
    for i, name, mtype, vp, rn in info["modifiers"]:
        if vp != rn:
            warn.append(f"{name}: show_viewport={vp} distinto de show_render={rn}")
    info["warnings"] = warn

    # 3. VERIFY — la receta no ha mutado nada
    assert len(bpy.data.meshes) == meshes_before, "to_mesh_clear() no se ejecutó"
    return info


info = rcp_mod_002(obj)
for w in info["warnings"]:
    print("AVISO:", w)
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| `len(bpy.data.meshes)` antes vs después | V-GEO | idéntico |
| claves de `info["health"]` | V-GEO | las 9 métricas presentes |
| `info["tolerance"]` | V-GEO | `>= 1e-6` y `<= bbox_diag * 1e-3` |
| `info["base"]` vs `info["evaluated"]` | V-MOD | difieren si y solo si hay modificadores activos |
| segunda ejecución | V-GEO | informe idéntico (determinismo) |
| `obj.mode` | V-MOD | `OBJECT`, sin cambios |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| `doubles` sale 0 en una malla claramente sucia | `dist` demasiado pequeño para la escala del objeto | subir `frac`; recordar que el default de `dist` en `bmesh.ops` es 0 (`PIT-MOD-007`) |
| `base` y `evaluated` idénticos con modificadores presentes | los modificadores tienen `show_viewport = False`, o son de tipo deform y no cambian conteos | mirar `info["modifiers"]`; para deform comparar posiciones, no conteos |
| Los datos no reflejan lo que se ve en pantalla | el objeto está en Edit Mode y el data-block está desfasado | salir a Object Mode antes, o leer con `bmesh.from_edit_mesh` |
| `poles` altísimo en una malla de triángulos | en una malla triangulada la valencia 6 es normal, no un defecto | interpretar `poles` solo en mallas de quads |
| `volume_signed` sin sentido | la malla no es cerrada; el volumen solo es interpretable si `closed` es `True` | comprobar `info["health"]["closed"]` antes de usarlo |

## Reversión

No aplica: la receta es de solo lectura. Si `len(bpy.data.meshes)` creció, hubo una fuga en la ruta de
`to_mesh()`; eliminar el mesh temporal con
`[bpy.data.meshes.remove(m) for m in bpy.data.meshes if m.users == 0 and not m.use_fake_user]`.
