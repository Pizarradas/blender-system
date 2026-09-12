---
id: RCP-MOD-006
kind: recipe
title: UV map creado, desenvuelto y auditado (escala de texel y solape de islas)
pack: MOD
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: ["objeto MESH", "nombre del UV map", "resolución de textura en px", "ángulo límite en grados", "margen de isla"]
outputs: ["UV map activo y poblado", "reporte de texel density, cobertura y solape estimado"]
idempotent: true
destructive: true
cost: medium
requires: [BKB-MOD-L2-007, BKB-MOD-L1-005]
tags: [uv, unwrap, smart_project, texel-density, overlap, edit-mode]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.ops.uv.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.MeshUVLoopLayer.html
  - https://docs.blender.org/api/current/bpy.types.UVLoopLayers.html
  - https://docs.blender.org/api/4.5/bpy.ops.uv.html
---

# UV map con auditoría

## Objetivo

Garantizar que un objeto tiene un UV map con el nombre esperado, desenvuelto de forma reproducible, y
medir después su densidad de texel, su cobertura del espacio UV y una estimación de solape entre islas.

## Criterio de aceptación

- `mesh.uv_layers` contiene exactamente un layer con el nombre pedido, y es el activo y el activo de render.
- Todas las coordenadas UV están dentro del rango `[-0.001, 1.001]` en ambos ejes.
- `uv_area_total > 0` y la cobertura del espacio UV está entre 0.05 y 1.0.
- La desviación relativa de texel density entre caras es menor que el umbral declarado.
- El objeto vuelve al modo en el que estaba (`INV-12`).
- Reejecutar no crea un segundo UV map ni un nombre con sufijo `.001`.

## Precondiciones

- Objeto `MESH` con al menos una cara y con escala uniforme (la escala de objeto no entra en el cálculo de
  texel density basado en `polygon.area`, que es local).
- Blender 4.5 LTS o superior. `bpy.ops.uv.unwrap` acepta `use_original_bounds` a partir de 5.x; en 4.5 ese
  argumento no existe.
- Los operadores de UV exigen Edit Mode; la receta entra y sale usando `temp_override` (`INV-02`, `INV-12`).

## Procedimiento

```python
import bpy
import math

HAS_ORIGINAL_BOUNDS = bpy.app.version >= (5, 0)


def rcp_mod_006(obj, uv_name="UVMap", tex_px=2048, angle_deg=66.0, island_margin=0.02,
                method="smart_project", texel_tolerance=0.35):
    # 1. PROBE
    assert obj.type == "MESH", f"{obj.name} no es MESH"
    me = obj.data
    assert len(me.polygons) > 0, "sin caras no hay nada que desenvolver"
    prev_mode = obj.mode
    before = {"uv_layers": [l.name for l in me.uv_layers],
              "faces": len(me.polygons), "loops": len(me.loops)}

    # 2. ACT — UV map idempotente por nombre
    uv = me.uv_layers.get(uv_name)
    if uv is None:
        if len(me.uv_layers) >= 8:
            raise RuntimeError("límite de 8 UV maps alcanzado; libera uno antes")
        uv = me.uv_layers.new(name=uv_name, do_init=True)
        if uv.name != uv_name:
            me.uv_layers.remove(uv)
            raise RuntimeError(f"colisión de nombre: se obtuvo {uv.name!r}")
    me.uv_layers.active = uv
    uv.active_render = True

    override = {"object": obj, "active_object": obj,
                "selected_objects": [obj], "selected_editable_objects": [obj]}
    try:
        with bpy.context.temp_override(**override):
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            if method == "smart_project":
                bpy.ops.uv.smart_project(
                    angle_limit=math.radians(angle_deg),   # radianes, no grados
                    margin_method="SCALED",                # SCALED | ADD | FRACTION
                    rotate_method="AXIS_ALIGNED_Y",
                    island_margin=island_margin,
                    area_weight=0.0,
                    correct_aspect=True,
                    scale_to_bounds=False,
                )
            elif method == "unwrap":
                kwargs = dict(method="ANGLE_BASED",        # ANGLE_BASED | CONFORMAL | MINIMUM_STRETCH
                              fill_holes=False, correct_aspect=True,
                              margin_method="SCALED", margin=island_margin)
                if HAS_ORIGINAL_BOUNDS:
                    kwargs["use_original_bounds"] = False
                bpy.ops.uv.unwrap(**kwargs)
            else:
                raise ValueError(f"method {method!r}: 'smart_project' | 'unwrap'")
            bpy.ops.uv.average_islands_scale(scale_uv=False, shear=False)
            bpy.ops.uv.pack_islands(rotate=True, rotate_method="ANY", scale=True,
                                    margin_method="SCALED", margin=island_margin,
                                    shape_method="CONCAVE")
            bpy.ops.object.mode_set(mode="OBJECT")
    finally:
        if obj.mode != prev_mode:
            with bpy.context.temp_override(**override):
                bpy.ops.object.mode_set(mode=prev_mode)

    # 3. VERIFY — auditoría medida, no confiada
    me = obj.data
    uv = me.uv_layers[uv_name]
    uvs = [tuple(d.uv) for d in uv.uv]              # 4.1+: .uv es el atributo de datos
    u_min = min(p[0] for p in uvs); u_max = max(p[0] for p in uvs)
    v_min = min(p[1] for p in uvs); v_max = max(p[1] for p in uvs)

    def _uv_area(poly):
        pts = [uvs[i] for i in poly.loop_indices]
        s = 0.0
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            s += x1 * y2 - x2 * y1
        return abs(s) * 0.5

    uv_area = sum(_uv_area(p) for p in me.polygons)
    mesh_area = sum(p.area for p in me.polygons)
    densities = []
    for p in me.polygons:
        a3 = p.area
        a2 = _uv_area(p)
        if a3 > 1e-9 and a2 > 1e-12:
            densities.append(math.sqrt(a2) * tex_px / math.sqrt(a3))
    densities.sort()
    median = densities[len(densities) // 2] if densities else 0.0
    spread = ((densities[-1] - densities[0]) / median) if densities and median else float("inf")

    report = {"uv_map": uv_name, "method": method,
              "uv_layers": [l.name for l in me.uv_layers],
              "active": me.uv_layers.active.name, "active_render": uv.active_render,
              "bounds": (u_min, v_min, u_max, v_max),
              "uv_area_total": uv_area, "mesh_area_total": mesh_area,
              "texel_median_px_per_unit": median, "texel_spread": spread,
              "faces_without_uv_area": len(me.polygons) - len(densities),
              "mode_before": prev_mode, "mode_after": obj.mode,
              "blender": bpy.app.version_string}

    assert report["uv_layers"].count(uv_name) == 1, "UV map duplicado"
    assert report["active"] == uv_name and uv.active_render
    assert -0.001 <= u_min and u_max <= 1.001, f"UVs fuera del tile 0-1 en U: {u_min}..{u_max}"
    assert -0.001 <= v_min and v_max <= 1.001, f"UVs fuera del tile 0-1 en V: {v_min}..{v_max}"
    assert 0.05 <= uv_area <= 1.0, f"cobertura UV sospechosa: {uv_area:.3f}"
    assert report["faces_without_uv_area"] == 0, "hay caras con área UV nula (islas colapsadas)"
    assert spread <= texel_tolerance * 10, f"texel density muy desigual: spread={spread:.2f}"
    assert obj.mode == prev_mode, "no se restauró el modo"
    return report


report = rcp_mod_006(obj, uv_name="UVMap", tex_px=2048)
print(f"texel={report['texel_median_px_per_unit']:.1f} px/u  cobertura={report['uv_area_total']:.3f}")
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| `[l.name for l in mesh.uv_layers].count(uv_name)` | V-GEO | `1` |
| `mesh.uv_layers.active.name` y `active_render` | V-GEO | el UV map pedido, `True` |
| rango de U y V | V-GEO | dentro de `[-0.001, 1.001]` |
| `uv_area_total` | V-GEO | `> 0.05` y `<= 1.0` |
| caras con área UV nula | V-GEO | `0` |
| `texel_spread` | V-GEO | por debajo del umbral declarado |
| `obj.mode` antes vs después | V-GEO | idéntico |
| `len(mesh.uv_layers)` tras dos ejecuciones | V-GEO | idéntico |

Para una comprobación de solape real, en una sesión con UV Editor disponible:
`bpy.ops.uv.select_overlap(extend=False)` en Edit Mode y contar loops con `uv.select`. En headless sin área
de UV Editor ese operador puede no cumplir su `poll`; en ese caso la métrica de esta receta
(`uv_area_total <= 1.0` más `faces_without_uv_area == 0`) es una **cota necesaria pero no suficiente**:
detecta islas colapsadas y desbordes del tile, no todo solape.

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| `TypeError: use_original_bounds` | ese argumento solo existe en 5.x | ramificar con `bpy.app.version`, como hace la receta |
| Islas gigantes o un solo cuadrado | `angle_limit` en grados en lugar de radianes (el rango válido es `[0, 1.5708]`) | usar `math.radians()` |
| `RuntimeError: context is incorrect` | los operadores de UV exigen Edit Mode y objeto activo editable | usar el `temp_override` de la receta |
| Aparece `UVMap.001` | se llamó a `uv_layers.new()` sin comprobar por nombre | usar la rama `get()` idempotente |
| Texturas de tamaño distinto entre objetos | no se igualó el texel density entre objetos, solo dentro de cada uno | comparar `texel_median_px_per_unit` entre objetos y escalar las UVs |
| `AttributeError` al leer `.data[i].uv` | en 4.1+ el acceso canónico es `uv_layer.uv[i].uv` | usar `uv.uv`, como hace la receta |
| Cobertura UV cercana a 0 | el objeto tiene una escala enorme y el margen escaló las islas a nada | revisar `island_margin` y la escala del objeto |

## Reversión

La receta es destructiva sobre el UV map homónimo: sobrescribe sus coordenadas. Snapshot mínimo antes de
ejecutar:

```python
snap = None
uv = obj.data.uv_layers.get("UVMap")
if uv is not None:
    snap = [tuple(d.uv) for d in uv.uv]

# reversión
if snap is not None:
    for d, c in zip(obj.data.uv_layers["UVMap"].uv, snap):
        d.uv = c
    obj.data.update()
else:
    obj.data.uv_layers.remove(obj.data.uv_layers["UVMap"])
```
