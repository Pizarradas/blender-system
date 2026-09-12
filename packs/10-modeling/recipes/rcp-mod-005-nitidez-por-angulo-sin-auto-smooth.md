---
id: RCP-MOD-005
kind: recipe
title: Nitidez por ángulo en 4.1+ sin auto_smooth, con rama destructiva y rama por modificador
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
inputs: ["objeto MESH", "ángulo en grados", "modo: 'attribute' o 'modifier'"]
outputs: ["atributo sharp_edge poblado, o modificador Smooth by Angle en el stack", "reporte de normales y stack"]
idempotent: true
destructive: false
cost: low
requires: [BKB-MOD-L1-004, BKB-MOD-L2-006]
tags: [normales, sharp_edge, smooth-by-angle, shade_smooth, breaking-change]
verification: [V-GEO, V-MOD]
sources:
  - https://developer.blender.org/docs/release_notes/4.1/python_api/
  - https://developer.blender.org/docs/release_notes/4.1/modeling/
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/normals/smooth_by_angle.html
---

# Nitidez por ángulo sin `auto_smooth`

## Objetivo

Conseguir el sombreado que antes daba "Auto Smooth" en versiones anteriores a 4.1, eligiendo de forma
consciente entre escribir el atributo `sharp_edge` (destructivo sobre la nitidez existente, sin tocar el
stack) o añadir el modificador "Smooth by Angle" (no destructivo, añade un modificador `NODES`).

## Criterio de aceptación

- No se referencia `Mesh.use_auto_smooth`, `Mesh.auto_smooth_angle` ni `calc_normals_split`.
- Con `mode='attribute'`: existe el atributo `sharp_edge` y `len(obj.modifiers)` no cambia.
- Con `mode='modifier'`: `len(obj.modifiers)` crece exactamente en 1 y el nuevo modificador es de tipo
  `NODES`.
- `mesh.normals_domain` está en `{'POINT', 'FACE', 'CORNER'}`.
- El atributo `sharp_face` no existe tras la receta: todas las caras quedan en smooth.
- Reejecutar con los mismos parámetros no cambia el número de modificadores.

## Precondiciones

- Blender 4.1 o superior; verificado en 4.5 LTS y 5.2. Por debajo de 4.1 esta receta no aplica.
- Objeto `MESH` en Object Mode.
- Con `mode='modifier'`: la biblioteca de assets Essentials debe estar disponible, porque
  `bpy.ops.object.shade_auto_smooth` inserta un node group de esa biblioteca.

## Procedimiento

```python
import bpy
import math

assert bpy.app.version >= (4, 1), "en <4.1 la API de normales es la antigua (use_auto_smooth)"


def rcp_mod_005(obj, angle_deg=30.0, mode="attribute"):
    # 1. PROBE
    assert obj.type == "MESH" and obj.mode == "OBJECT"
    me = obj.data
    angle = math.radians(angle_deg)
    before = {"modifiers": len(obj.modifiers),
              "mod_types": [m.type for m in obj.modifiers],
              "sharp_edge": "sharp_edge" in me.attributes,
              "sharp_face": "sharp_face" in me.attributes,
              "custom_normals": me.has_custom_normals,
              "normals_domain": me.normals_domain,
              "sharp_edges_marked": sum(1 for e in me.edges if e.use_edge_sharp)}

    if me.has_custom_normals:
        raise RuntimeError(
            f"{obj.name}: hay custom split normals; la nitidez por ángulo las contradice. "
            f"Límpialas con bpy.ops.mesh.customdata_custom_splitnormals_clear() de forma deliberada"
        )

    # 2. ACT
    me.shade_smooth()          # elimina el atributo sharp_face: todas las caras smooth

    if mode == "attribute":
        # Destructivo sobre la nitidez existente: "Reset and fill the 'sharp_edge' attribute".
        me.set_sharp_from_angle(angle=angle)
    elif mode == "modifier":
        existing = [m for m in obj.modifiers
                    if m.type == "NODES" and m.name.startswith("Smooth by Angle")]
        if not existing:
            with bpy.context.temp_override(object=obj, active_object=obj,
                                          selected_objects=[obj],
                                          selected_editable_objects=[obj]):
                bpy.ops.object.shade_auto_smooth(use_auto_smooth=True, angle=angle)
    else:
        raise ValueError(f"mode {mode!r} no válido: 'attribute' | 'modifier'")

    me.update()

    # 3. VERIFY
    after = {"modifiers": len(obj.modifiers),
             "mod_types": [m.type for m in obj.modifiers],
             "sharp_edge": "sharp_edge" in me.attributes,
             "sharp_face": "sharp_face" in me.attributes,
             "custom_normals": me.has_custom_normals,
             "normals_domain": me.normals_domain,
             "sharp_edges_marked": sum(1 for e in me.edges if e.use_edge_sharp)}

    assert after["sharp_face"] is False, "shade_smooth() no eliminó el atributo sharp_face"
    assert after["normals_domain"] in {"POINT", "FACE", "CORNER"}
    if mode == "attribute":
        assert after["sharp_edge"] is True, "set_sharp_from_angle no dejó el atributo sharp_edge"
        assert after["modifiers"] == before["modifiers"], "la vía por atributo no debe tocar el stack"
    else:
        assert after["modifiers"] in (before["modifiers"], before["modifiers"] + 1)
        assert "NODES" in after["mod_types"], "no se añadió el modificador Smooth by Angle"

    return {"mode": mode, "angle_deg": angle_deg, "before": before, "after": after}


report = rcp_mod_005(obj, angle_deg=30.0, mode="attribute")
```

## Verificación

| Check | Referencia | Esperado |
|---|---|---|
| `hasattr(mesh, "use_auto_smooth")` | V-GEO | `False` en 4.1+ |
| `"sharp_face" in mesh.attributes` | V-GEO | `False` |
| `"sharp_edge" in mesh.attributes` con `mode='attribute'` | V-GEO | `True` |
| `len(obj.modifiers)` con `mode='attribute'` | V-MOD | sin cambios |
| `len(obj.modifiers)` con `mode='modifier'` | V-MOD | `+1`, tipo `NODES` |
| `mesh.normals_domain` | V-GEO | `POINT`, `FACE` o `CORNER` |
| `mesh.has_custom_normals` | V-GEO | `False` (la receta aborta si las hay) |
| segunda ejecución | V-MOD | mismo número de modificadores |

## Fallos conocidos

| Síntoma | Causa | Remedio |
|---|---|---|
| `AttributeError: use_auto_smooth` | se copió código de un tutorial anterior a 4.1 | usar `set_sharp_from_angle` o `shade_auto_smooth` (`PIT-MOD-002`) |
| Se pierden las aristas marcadas Sharp a mano | `set_sharp_from_angle` **resetea** el atributo antes de rellenarlo | usar `mode='modifier'`, o guardar los índices de `use_edge_sharp` y reponerlos después |
| Aparece un modificador que no se esperaba | `bpy.ops.object.shade_auto_smooth` añade un node group, no una propiedad | usar `mode='attribute'` si el stack debe quedar intacto |
| `shade_auto_smooth` falla | la biblioteca de assets Essentials no está disponible | usar `mode='attribute'`, que no depende de assets externos |
| El sombreado sigue todo facetado | quedaba el atributo `sharp_face`, o el ángulo es demasiado pequeño | la receta llama a `shade_smooth()` primero; subir `angle_deg` |
| El sombreado no cambia nada | hay custom split normals que dominan sobre la nitidez por ángulo | la receta aborta; limpiarlas con `bpy.ops.mesh.customdata_custom_splitnormals_clear()` de forma deliberada |

## Reversión

Con `mode='modifier'`: eliminar el modificador `NODES` añadido devuelve el estado anterior.

Con `mode='attribute'` la operación es destructiva sobre la nitidez previa, así que la reversión exige
haber guardado los índices antes:

```python
sharp_before = [e.index for e in obj.data.edges if e.use_edge_sharp]   # antes de ejecutar
# ... reversión ...
for e in obj.data.edges:
    e.use_edge_sharp = e.index in set(sharp_before)
obj.data.update()
```

Si además se quiere volver al estado "todo flat": `obj.data.shade_flat()`.
