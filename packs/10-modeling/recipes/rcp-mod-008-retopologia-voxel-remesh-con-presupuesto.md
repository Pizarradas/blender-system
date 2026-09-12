---
id: RCP-MOD-008
kind: recipe
title: Retopología por voxel remesh con presupuesto declarado y capas de datos inventariadas
pack: MOD
level: L4
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: ["objeto MESH", "número de vóxeles a lo largo de la diagonal", "presupuesto máximo de caras", "modo destructivo o modificador"]
outputs: ["malla remallada o modificador BKB_Remesh", "reporte con estimación previa, resultado real y capas perdidas"]
idempotent: false
destructive: true
cost: high
requires: [BKB-MOD-L3-001, BKB-MOD-L3-002, BKB-MOD-L4-001]
tags: [remesh, retopologia, voxel, presupuesto, perdida-de-datos, snapshot]
verification: [V-GEO, V-PERF, V-MOD]
sources:
  - https://docs.blender.org/api/current/bpy.types.RemeshModifier.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html
---

# Voxel remesh con presupuesto

## Objetivo

Remallar una superficie por vóxeles después de estimar el coste, con el tamaño de vóxel derivado del tamaño
real del objeto, con snapshot obligatorio y con inventario explícito de las capas de datos que la operación
destruye.

## Criterio de aceptación

- La estimación previa de caras se calcula y se compara con el presupuesto **antes** de mutar nada.
- `voxel_size` es mayor que `bbox_diag / 1000` (umbral de bloqueo de `GOV-005`).
- Existe un snapshot con `use_fake_user = True` antes de cualquier mutación destructiva.
- El reporte enumera las UV maps, color attributes y vertex groups presentes antes, y su estado después.
- La malla resultante tiene `faces > 0`, `degenerate_faces == 0` y `validate() == False`.
- El conteo final está dentro del presupuesto declarado.
- `idempotent: false`: la receta declara que reejecutar remalla sobre lo ya remallado y degrada.

## Precondiciones

- Objeto `MESH` en Object Mode, con volumen cerrado o casi cerrado: el voxel remesh reconstruye una
  superficie a partir de un campo, y sobre superficies abiertas o con doble cara produce resultados extraños.
- El objeto no debe tener un modificador `MULTIRES`: el manual advierte de que Remesh no funciona sobre
  objetos con Multires.
- Presupuesto de caras y de tiempo acordado con el usuario. Coste `high` por definición.
- Blender 4.5 LTS o superior.

## Procedimiento

```python
import bpy
import bmesh
import mathutils

FACE_WARN, FACE_BLOCK = 1_000_000, 10_000_000    # GOV-005


def _diag_local(obj):
    lo = mathutils.Vector([min(c[i] for c in obj.bound_box) for i in range(3)])
    hi = mathutils.Vector([max(c[i] for c in obj.bound_box) for i in range(3)])
    return (hi - lo).length


def _layers(me):
    return {"uv": [l.name for l in me.uv_layers],
            "color": [l.name for l in me.color_attributes],
            "attrs": sorted(a.name for a in me.attributes if not a.name.startswith("."))}


def _health(me):
    bm = bmesh.new()
    try:
        bm.from_mesh(me)
        return {"verts": len(me.vertices), "faces": len(me.polygons),
                "degenerate": sum(1 for f in bm.faces if f.calc_area() < 1e-8),
                "non_manifold": sum(1 for e in bm.edges if not e.is_manifold),
                "volume": bm.calc_volume(signed=True)}
    finally:
        bm.free()


def rcp_mod_008(obj, voxels_across=200, face_budget=200_000, mode="modifier",
                adaptivity=0.0, confirmed=False):
    # 1. PROBE — estimación y presupuesto antes de tocar nada
    assert obj.type == "MESH" and obj.mode == "OBJECT"
    if any(m.type == "MULTIRES" for m in obj.modifiers):
        raise RuntimeError(f"{obj.name}: Remesh no funciona sobre objetos con Multires")

    diag = _diag_local(obj)
    assert diag > 0, "bounding box degenerado"
    voxel_size = diag / max(voxels_across, 1)
    if voxel_size <= diag / 1000:
        raise RuntimeError(f"voxel_size={voxel_size:.5g} por debajo de diag/1000: bloqueado por GOV-005")

    # Estimación superficial: el remesh reparte la superficie en celdas de voxel_size².
    surface = sum(p.area for p in obj.data.polygons)
    est_faces = int(surface / (voxel_size ** 2)) if voxel_size > 0 else 0
    before = _health(obj.data)
    layers_before = _layers(obj.data)

    plan = {"object": obj.name, "bbox_diag": diag, "voxel_size": voxel_size,
            "voxels_across": voxels_across, "surface_area": surface,
            "estimated_faces": est_faces, "face_budget": face_budget,
            "warn_threshold": FACE_WARN, "block_threshold": FACE_BLOCK,
            "layers_at_risk": layers_before, "mode": mode,
            "blender": bpy.app.version_string}
    if est_faces > min(face_budget, FACE_BLOCK):
        raise RuntimeError(f"estimación {est_faces} caras supera el presupuesto {face_budget}; "
                           f"sube voxel_size o baja voxels_across. Plan: {plan}")
    if est_faces > FACE_WARN and not confirmed:
        raise RuntimeError(f"estimación {est_faces} caras > umbral de aviso {FACE_WARN}; "
                           f"reejecuta con confirmed=True si el usuario lo acepta. Plan: {plan}")

    # 2. ACT
    snapshot = obj.data.copy()
    snapshot.name = f"BKB_snapshot_{obj.data.name}"
    snapshot.use_fake_user = True

    if mode == "modifier":
        # No destructivo: el data-block y sus capas quedan intactos.
        mod = obj.modifiers.get("BKB_Remesh") or obj.modifiers.new("BKB_Remesh", "REMESH")
        assert mod.type == "REMESH"
        mod.mode = "VOXEL"                 # BLOCKS | SMOOTH | SHARP | VOXEL
        mod.voxel_size = voxel_size        # solo aplica en mode='VOXEL'
        mod.adaptivity = adaptivity
        mod.use_smooth_shade = False
        mod.use_remove_disconnected = True
        mod.show_viewport = True
        mod.show_render = True
        idx = next(i for i, m in enumerate(obj.modifiers) if m.name == "BKB_Remesh")
        while idx > 0:                     # el remesh va lo antes posible en el stack
            obj.modifiers.move(idx, idx - 1)
            idx -= 1
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        obj_eval = obj.evaluated_get(dg)
        me_eval = obj_eval.to_mesh()
        try:
            after = _health(me_eval)
            layers_after = _layers(me_eval)
        finally:
            obj_eval.to_mesh_clear()
    elif mode == "destructive":
        me = obj.data
        me.remesh_voxel_size = voxel_size
        me.remesh_voxel_adaptivity = adaptivity
        with bpy.context.temp_override(object=obj, active_object=obj,
                                      selected_objects=[obj], selected_editable_objects=[obj]):
            bpy.ops.object.voxel_remesh()
        after = _health(obj.data)
        layers_after = _layers(obj.data)
    else:
        raise ValueError(f"mode {mode!r}: 'modifier' | 'destructive'")

    # 3. VERIFY
    report = dict(plan, before=before, after=after, snapshot=snapshot.name,
                  layers_before=layers_before, layers_after=layers_after,
                  layers_lost={k: sorted(set(layers_before[k]) - set(layers_after[k]))
                               for k in layers_before},
                  estimate_error=(after["faces"] - est_faces) / max(est_faces, 1))

    assert after["faces"] > 0, "el remesh dejó una malla vacía"
    assert after["faces"] <= face_budget, f"{after['faces']} caras supera el presupuesto {face_budget}"
    assert after["degenerate"] == 0, f"{after['degenerate']} caras degeneradas tras el remesh"
    if mode == "destructive":
        assert obj.data.validate(verbose=False) is False
        assert obj.data.name != snapshot.name
    else:
        assert (len(obj.data.vertices), len(obj.data.polygons)) == (before["verts"], before["faces"]), \
            "la vía por modificador no debe mutar obj.data"
    if before["volume"] > 0:
        assert after["volume"] > 0, "el remesh invirtió el winding"
    return report


report = rcp_mod_008(obj, voxels_across=200, face_budget=200_000, mode="modifier")
print(f"estimadas={report['estimated_faces']} reales={report['after']['faces']} "
      f"perdidas={report['layers_lost']}")
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| `voxel_size > bbox_diag / 1000` | V-PERF | `True` (GOV-005) |
| `estimated_faces` calculado antes de mutar | V-PERF | presente en el reporte |
| `after["faces"] <= face_budget` | V-PERF | `True` |
| `after["faces"] > 0` | V-GEO | `True` |
| `after["degenerate"]` | V-GEO | `0` |
| signo de `volume` antes vs después | V-GEO | igual |
| `mesh.validate()` en modo destructivo | V-GEO | `False` |
| conteo de `obj.data` en modo modificador | V-MOD | sin cambios |
| `report["layers_lost"]` | V-GEO | enumerado explícitamente, no asumido vacío |
| snapshot con `use_fake_user` | V-GEO | existe antes de mutar |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| Blender se cuelga o agota la memoria | `voxel_size` demasiado pequeño: el coste crece con \(1/\text{voxel\_size}^3\) | la receta bloquea por debajo de `diag/1000`; subir `voxel_size` |
| `voxel_size` no tiene efecto | `mode` no es `'VOXEL'`; en `BLOCKS`/`SMOOTH`/`SHARP` manda `octree_depth` | fijar `mode='VOXEL'` explícitamente |
| Se pierden UVs, colores y vertex groups | `bpy.ops.object.voxel_remesh` destruye todas las capas de datos | usar `mode='modifier'`, o transferir datos desde el snapshot con Data Transfer |
| La malla resultante es un bloque hinchado o hueco | la superficie de partida no era cerrada, o tenía doble cara | cerrar la malla antes, o usar Decimate/Quadriflow en su lugar |
| Nada cambia | hay un `MULTIRES` en el stack | el manual excluye ese caso; la receta aborta |
| El resultado varía entre ejecuciones | se remalló sobre una malla ya remallada | `idempotent: false`; restaurar del snapshot y remallar desde el original |
| La estimación se desvía mucho del resultado real | la fórmula `surface / voxel_size²` ignora curvatura y huecos | usar `estimate_error` del reporte para calibrar; es una cota, no una predicción |

## Reversión

```python
snap = bpy.data.meshes["BKB_snapshot_<nombre>"]
old, obj.data = obj.data, snap
snap.use_fake_user = False
if old.users == 0 and not old.use_fake_user:
    bpy.data.meshes.remove(old)
```

En `mode='modifier'` basta con `obj.modifiers.remove(obj.modifiers["BKB_Remesh"])`; el snapshot puede
descartarse poniendo `use_fake_user = False` y eliminándolo. En `mode='destructive'` el snapshot es la
**única** vía de retorno, y las capas de datos listadas en `report["layers_lost"]` solo existen ahí.
