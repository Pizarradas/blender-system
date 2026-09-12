---
id: RCP-CORE-003
kind: recipe
title: Transformación aplicada a los datos sin operador ni romper hijos
pack: CORE
level: L3
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
inputs: [objeto_mesh, canales_a_aplicar]
outputs: [objeto_con_matrix_basis_identidad]
idempotent: false
destructive: true
cost: medium
requires: [BKB-CORE-L2-006, BKB-CORE-L2-008, BKB-CORE-L3-009, BKB-CORE-L3-017]
tags: [transform, apply, parenting, multiuser, destructive]
verification: [V-GEO]
sources:
  - https://docs.blender.org/manual/en/latest/scene_layout/object/editing/apply.html
  - https://docs.blender.org/api/current/bpy.types.Mesh.html
  - https://docs.blender.org/api/current/bpy.types.Object.html
  - https://docs.blender.org/api/current/bpy.ops.object.html
---

# Aplicar transformación por API de datos

## Objetivo
Trasladar la transformación de un objeto mesh a su geometría dejando `matrix_basis` en identidad, sin
mover los hijos, sin afectar a objetos que comparten la data y sin depender de contexto de operador.

## Criterio de aceptación
- La `matrix_world` de la geometría resultante es visualmente equivalente: el bounding box en mundo antes
  y después coincide con tolerancia `1e-5`.
- `obj.matrix_basis` es la identidad al terminar.
- Cada hijo conserva su `matrix_world` original con tolerancia `1e-5`.
- Si la data era multiusuario, los demás usuarios quedan intactos.

## Precondiciones
- `obj.type == 'MESH'`, Object Mode, objeto local (`obj.library is None`).
- Deltas conocidos: la receta los incorpora vía `matrix_basis`, que ya incluye los deltas.
- Operación **destructiva**: requiere snapshot previo (`RCP-CORE-005` §snapshot) y confirmación.

## Procedimiento
```python
import bpy
from mathutils import Matrix, Vector

def world_bbox(obj):
    """Ocho esquinas del bounding box del evaluado, en espacio mundo."""
    dg = bpy.context.evaluated_depsgraph_get()
    oe = obj.evaluated_get(dg)
    mw = oe.matrix_world.copy()
    return [tuple(mw @ Vector(corner)) for corner in oe.bound_box]

def apply_transform(obj, location=True, rotation=True, scale=True):
    assert obj.type == 'MESH' and obj.library is None
    assert bpy.context.mode == 'OBJECT', f"must run in Object Mode, got {bpy.context.mode}"

    # 1. PROBE
    bpy.context.view_layer.update()
    before_bbox = world_bbox(obj)
    children = [(c, c.matrix_world.copy()) for c in obj.children]
    basis = obj.matrix_basis.copy()

    loc, rot, scl = basis.decompose()
    M = Matrix.Identity(4)
    if location:
        M = Matrix.Translation(loc) @ M
    if rotation:
        M = M @ rot.to_matrix().to_4x4()
    if scale:
        M = M @ Matrix.Diagonal(scl.to_4d())

    # 2. ACT
    if obj.data.users > 1:
        obj.data = obj.data.copy()                  # aislar antes de mutar (BKB-CORE-L3-017)
    obj.data.transform(M, shape_keys=bool(obj.data.shape_keys))
    obj.matrix_basis = M.inverted_safe() @ basis    # lo aplicado sale de la base
    for c, world in children:
        c.matrix_parent_inverse = obj.matrix_world.inverted_safe()
        c.matrix_world = world
    obj.data.update()
    bpy.context.view_layer.update()

    # 3. VERIFY
    after_bbox = world_bbox(obj)
    drift = max(abs(a - b) for pa, pb in zip(before_bbox, after_bbox) for a, b in zip(pa, pb))
    assert drift < 1e-5, f"geometry moved in world space (drift={drift})"
    for c, world in children:
        d = max(abs(a - b) for ra, rb in zip(c.matrix_world, world) for a, b in zip(ra, rb))
        assert d < 1e-5, f"child {c.name} moved (delta={d})"
    return {"drift": drift, "children": [c.name for c, _ in children]}

report = apply_transform(bpy.data.objects["BKB_Plate"], location=False, rotation=True, scale=True)
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| Geometría en el sitio | V-GEO | `drift < 1e-5` sobre el bounding box en mundo |
| Canales consumidos | V-GEO | `scale ≈ (1,1,1)` y/o `rotation ≈ 0` según los canales aplicados |
| Hijos intactos | V-GEO | Delta de `matrix_world` de cada hijo `< 1e-5` |
| Sin propagación | V-GEO | `obj.data.users == 1` |

```python
obj = bpy.data.objects["BKB_Plate"]
assert (Vector(obj.scale) - Vector((1.0, 1.0, 1.0))).length < 1e-6
assert obj.data.users == 1
```

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|
| Otros objetos se deforman | Data multiusuario (PIT-CORE-025) | La receta copia la data; si usas el operador, `isolate_users=True` |
| Los hijos saltan | `matrix_parent_inverse` sin recomponer (PIT-CORE-009) | La receta lo recalcula por hijo |
| Normales invertidas | Escala negativa | Corregir normales aparte; el operador ofrece `corrective_flip_normals` |
| Shape keys desalineadas | `shape_keys=False` en `Mesh.transform` | La receta pasa `shape_keys=True` si existen |
| `ValueError` al invertir | Escala 0 en un eje (PIT-CORE-027) | `inverted_safe()`, ya usado |

## Reversión
Restaurar desde el snapshot previo (`bpy.ops.wm.open_mainfile`) o, si la sesión sigue viva,
`obj.data.transform(M.inverted_safe())` y devolver `obj.matrix_basis` al valor guardado en `basis`. La
vía fiable es el snapshot: `Mesh.transform` pierde precisión al deshacerse.
