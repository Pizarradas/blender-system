---
id: RCP-CORE-001
kind: recipe
title: Censo JSON completo de la escena para la fase PROBE
pack: CORE
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5.1", "5.2.0"]
inputs: [scene_activa]
outputs: [census_dict]
idempotent: true
destructive: false
cost: low
requires: [BKB-CORE-L1-001, BKB-CORE-L1-002, BKB-CORE-L2-016]
tags: [probe, census, versioning, bootstrap]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.app.html
  - https://docs.blender.org/api/current/bpy.types.Context.html
  - https://docs.blender.org/api/current/bpy.types.ViewLayer.html
  - https://docs.blender.org/api/current/bpy.types.UnitSettings.html
  - https://docs.blender.org/api/current/bpy.types.ID.html
---

# Censo PROBE de sesión

Probado en: Blender 4.5.1 LTS y 5.2.0 LTS (2026-09-12), mediante `bkb_runtime` en modo headless.

## Objetivo
Producir un diccionario serializable con versión, perfil de contexto, inventario de data-blocks,
huérfanos, unidades y estado de selección, para usarlo como línea base de la tarea y como término de
comparación en el cierre.

## Criterio de aceptación
- El censo incluye `bpy.app.version`, `version_file` y `background`.
- Incluye conteo por cada colección relevante de `bpy.data` y el número de huérfanos sin fake user.
- Incluye `unit_settings` completos y el modo, activo y selección actuales.
- Es serializable con `json.dumps` sin `default=` adicional para tipos de Blender.
- Ejecutarlo dos veces seguidas sin mutar nada devuelve el mismo resultado salvo `timestamp`.

## Precondiciones
- Blender >= 4.5. Ninguna mutación previa. Funciona en headless y con interfaz.

## Procedimiento
```python
import bpy, json, time

ID_COLLECTIONS = ("objects", "meshes", "curves", "materials", "images", "actions",
                  "node_groups", "collections", "scenes", "worlds", "cameras",
                  "lights", "armatures", "texts", "libraries")

def census(scene=None, view_layer=None):
    scene = scene or bpy.context.scene
    view_layer = view_layer or bpy.context.view_layer
    u = scene.unit_settings

    # 1. PROBE — solo lectura
    counts, orphans = {}, {}
    for attr in ID_COLLECTIONS:
        coll = getattr(bpy.data, attr, None)
        if coll is None:
            continue
        counts[attr] = len(coll)
        if attr != "libraries":
            orphans[attr] = sum(1 for i in coll if i.users == 0 and not i.use_fake_user)

    active = view_layer.objects.active
    return {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "blender": {"version": list(bpy.app.version), "version_string": bpy.app.version_string,
                    "version_file": list(bpy.app.version_file), "background": bpy.app.background},
        "filepath": bpy.data.filepath, "is_dirty": bpy.data.is_dirty,
        "scene": scene.name, "view_layer": view_layer.name,
        "frame": {"current": scene.frame_current, "start": scene.frame_start, "end": scene.frame_end},
        "mode": bpy.context.mode,
        "active_object": active.name if active else None,
        "selected": sorted(o.name for o in view_layer.objects if o.select_get(view_layer=view_layer)),
        "units": {"system": u.system, "scale_length": u.scale_length,
                  "length_unit": u.length_unit, "system_rotation": u.system_rotation},
        "counts": counts,
        "orphans": orphans,
        "orphans_total": sum(orphans.values()),
        "linked_libraries": sorted(l.filepath for l in bpy.data.libraries),
        "agent_owned": sorted(o.name for o in bpy.data.objects
                             if o.get("BKB_created_by") == "bkb-agent"),
    }

BASELINE = census()
print("BKB_CENSUS " + json.dumps(BASELINE))
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Serialización | V-GEO | `json.dumps(BASELINE)` no lanza |
| Versión soportada | V-GEO | `tuple(BASELINE["blender"]["version"])[:2] >= (4, 5)` |
| Idempotencia | V-GEO | Segunda llamada idéntica salvo `timestamp` |
| Base de `INV-11` | V-GEO | `BASELINE["orphans_total"]` disponible para el cierre |

```python
a = census(); b = census()
a.pop("timestamp"); b.pop("timestamp")
assert a == b, "census is not read-only or not deterministic"
assert tuple(BASELINE["blender"]["version"])[:2] >= (4, 5)
```

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| `AttributeError` en una colección de `bpy.data` | El nombre no existe en esta versión | `getattr(bpy.data, attr, None)`, ya contemplado |
| `select_get()` devuelve todo `False` en headless | Sin interfaz no hay selección previa | Es correcto; no lo fuerces |
| `bpy.context.mode` no coincide con lo esperado | Otro script dejó la escena en Edit Mode | Restaurar modo antes de actuar (`INV-12`) |
| El censo cambia entre dos llamadas | Hay un handler mutando la escena | Localizar y retirar el handler (`L3` §4) |

## Reversión
No aplica: la receta no muta nada.
