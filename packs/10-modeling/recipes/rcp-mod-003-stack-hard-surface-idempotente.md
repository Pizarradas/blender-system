---
id: RCP-MOD-003
kind: recipe
title: Stack de hard surface idempotente en orden verificado (Mirror, Array, Boolean, Bevel, Weld)
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: ["objeto MESH", "ejes de simetría", "objeto cortador opcional", "anchura y segmentos de bisel"]
outputs: ["stack de modificadores BKB_* en orden verificado", "reporte de conteos evaluados y orden final"]
idempotent: true
destructive: false
cost: medium
requires: [BKB-MOD-L2-001, BKB-MOD-L2-002, BKB-MOD-L2-003, BKB-MOD-L2-006]
tags: [hard-surface, stack, bevel, mirror, boolean, weld, idempotencia]
verification: [V-MOD, V-GEO, V-PERF]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/introduction.html
  - https://docs.blender.org/api/current/bpy.types.BevelModifier.html
  - https://docs.blender.org/api/current/bpy.types.MirrorModifier.html
  - https://docs.blender.org/api/current/bpy.types.WeldModifier.html
  - https://docs.blender.org/api/current/bpy.types.ObjectModifiers.html
---

# Stack de hard surface

## Objetivo

Dejar sobre un objeto un stack no destructivo de hard surface con los modificadores en el orden que el
dominio exige, con nombres prefijados y con parámetros explícitos, de forma que reejecutar el script no
duplique nada.

## Criterio de aceptación

- El orden relativo en el stack es `BKB_Mirror` → `BKB_Array` → `BKB_Boolean` → `BKB_Bevel` → `BKB_Weld`.
- `BOOLEAN` precede a `BEVEL` y `TRIANGULATE`, si existe, es el último del stack.
- `obj.data` no cambia: el conteo base es idéntico antes y después.
- El conteo del mesh evaluado cambia respecto al base.
- Dos ejecuciones seguidas dejan el mismo número de modificadores y ningún nombre con sufijo `.001`.
- `obj.scale` es uniforme antes de crear el `BEVEL`.

## Precondiciones

- Objeto `MESH` en Object Mode, con escala uniforme y no nula.
- Si se pasa cortador, debe ser un objeto `MESH` cuyo bounding box solape con el del objeto base.
- Blender 4.5 LTS o superior.

## Procedimiento

```python
import bpy

ORDER = ["BKB_Mirror", "BKB_Array", "BKB_Boolean", "BKB_Bevel", "BKB_Weld"]


def _mod(obj, name, mtype):
    mod = obj.modifiers.get(name)
    if mod is None:
        mod = obj.modifiers.new(name=name, type=mtype)
        if mod.name != name:
            obj.modifiers.remove(mod)
            raise RuntimeError(f"colisión de nombre al crear {name}")
    elif mod.type != mtype:
        raise RuntimeError(f"{name} existe con type={mod.type}, se esperaba {mtype}")
    return mod


def _enforce_order(obj, wanted):
    present = [n for n in wanted if obj.modifiers.get(n) is not None]
    for target, name in enumerate(present):
        cur = next(i for i, m in enumerate(obj.modifiers) if m.name == name)
        if cur != target:
            obj.modifiers.move(cur, target)
    return [m.name for m in obj.modifiers]


def _scale_uniform(obj, tol=1e-4):
    sx, sy, sz = obj.scale
    return min(abs(sx), abs(sy), abs(sz)) > tol and abs(sx - sy) < tol and abs(sy - sz) < tol


def rcp_mod_003(obj, axes=(True, False, False), cutter=None, array_count=0,
                bevel_width=0.01, bevel_segments=3, weld_mode="CONNECTED"):
    # 1. PROBE
    assert obj.type == "MESH" and obj.mode == "OBJECT"
    if not _scale_uniform(obj):
        raise RuntimeError(f"{obj.name}: escala no uniforme {tuple(obj.scale)}; "
                           f"BEVEL interpreta width en espacio local")
    base_before = (len(obj.data.vertices), len(obj.data.polygons))

    # 2. ACT — API de datos, idempotente
    if any(axes):
        mir = _mod(obj, "BKB_Mirror", "MIRROR")
        for i, on in enumerate(axes):
            mir.use_axis[i] = bool(on)          # array de 3 bools, NO un enum
        mir.use_mirror_merge = True
        mir.merge_threshold = 0.001
        mir.use_clip = True

    if array_count and array_count > 1:
        arr = _mod(obj, "BKB_Array", "ARRAY")
        arr.fit_type = "FIXED_COUNT"            # FIXED_COUNT | FIT_LENGTH | FIT_CURVE
        arr.count = int(array_count)
        arr.use_relative_offset = True
        arr.use_constant_offset = False         # los dos offsets se SUMAN si ambos están activos
        arr.relative_offset_displace = (1.0, 0.0, 0.0)
        arr.use_merge_vertices = True
        arr.merge_threshold = 0.01

    if cutter is not None:
        boo = _mod(obj, "BKB_Boolean", "BOOLEAN")
        boo.operand_type = "OBJECT"
        boo.object = cutter
        boo.operation = "DIFFERENCE"            # INTERSECT | UNION | DIFFERENCE
        boo.solver = "EXACT"                    # 'EXACT' existe en 4.5 y en 5.x

    bev = _mod(obj, "BKB_Bevel", "BEVEL")
    bev.affect = "EDGES"                        # VERTICES | EDGES
    bev.offset_type = "WIDTH"                   # OFFSET | WIDTH | DEPTH | PERCENT | ABSOLUTE
    bev.width = bevel_width
    bev.segments = bevel_segments               # el default 1 es un chaflán, no un redondeo
    bev.limit_method = "ANGLE"                  # NONE | ANGLE | WEIGHT | VGROUP
    bev.angle_limit = 0.523599                  # 30° en radianes
    bev.miter_outer = "MITER_ARC"               # con prefijo MITER_ en el modificador
    bev.harden_normals = False
    bev.use_clamp_overlap = True

    wel = _mod(obj, "BKB_Weld", "WELD")
    wel.mode = weld_mode                        # ALL | CONNECTED
    wel.merge_threshold = 0.0005

    final_order = _enforce_order(obj, ORDER)

    # 3. VERIFY
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj.evaluated_get(dg)
    me_eval = obj_eval.to_mesh()
    try:
        evaluated = (len(me_eval.vertices), len(me_eval.polygons))
        degenerate = sum(1 for p in me_eval.polygons if p.area < 1e-8)
    finally:
        obj_eval.to_mesh_clear()

    assert (len(obj.data.vertices), len(obj.data.polygons)) == base_before, "el stack mutó obj.data"
    assert evaluated != base_before, "el stack no produjo ningún cambio"
    assert degenerate == 0, f"{degenerate} caras degeneradas en el evaluado"

    types = [m.type for m in obj.modifiers]
    if "BOOLEAN" in types:
        assert types.index("BOOLEAN") < types.index("BEVEL")
    if "TRIANGULATE" in types:
        assert types.index("TRIANGULATE") == len(types) - 1

    return {"order": final_order, "base": base_before, "evaluated": evaluated,
            "modifiers": [(m.name, m.type) for m in obj.modifiers]}


result = rcp_mod_003(obj, axes=(True, False, False), cutter=cutter,
                     array_count=0, bevel_width=0.01, bevel_segments=3)
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| orden relativo de `BKB_*` | V-MOD | coincide con `ORDER` |
| `types.index("BOOLEAN") < types.index("BEVEL")` | V-MOD | `True` |
| `TRIANGULATE` si existe | V-MOD | último índice del stack |
| conteo de `obj.data` antes vs después | V-GEO | idéntico (no destructivo) |
| conteo del mesh evaluado | V-MOD | distinto del base |
| caras con `area < 1e-8` en el evaluado | V-GEO | `0` |
| nombres con sufijo `.001` | V-MOD | ninguno tras dos ejecuciones |
| `len(obj.modifiers)` tras dos ejecuciones | V-MOD | idéntico |
| `bkb_estimate_faces(obj)` frente al presupuesto | V-PERF | por debajo del límite declarado |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| El bisel casi no se ve | `segments = 1` por defecto, o `offset_type = 'OFFSET'` en lugar de `'WIDTH'` | fijar ambos explícitamente, como hace la receta |
| El bisel es irregular según la orientación | escala no uniforme del objeto | la receta aborta antes; aplicar escala con snapshot o compensar (`BKB-MOD-L2-003`) |
| El Mirror no espeja nada | `use_axis` es un array de booleanos con default `(False, False, False)` | `mir.use_axis[0] = True`; no existe un enum `'X'` (`PIT-MOD-...` en `pitfalls.md`) |
| El boolean produce artefactos donde hay bisel | el `BEVEL` quedó por encima del `BOOLEAN` | `_enforce_order` lo corrige; comprobar el assert de orden |
| Desaparecen partes del modelo | `BKB_Weld` con `mode='ALL'` soldó geometría no conectada | usar `mode='CONNECTED'`, que es el default de la receta |
| El array duplica el desplazamiento | `use_relative_offset` y `use_constant_offset` activos a la vez: se suman | dejar solo uno activo |

## Reversión

Todos los modificadores creados llevan prefijo `BKB_` y el stack es no destructivo, así que basta:

```python
for mod in [m for m in obj.modifiers if m.name.startswith("BKB_")]:
    obj.modifiers.remove(mod)
```

Esto devuelve el objeto exactamente a su estado previo, porque `obj.data` nunca se tocó. Los
modificadores del usuario, sin prefijo, quedan intactos.
