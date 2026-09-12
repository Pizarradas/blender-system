---
id: BKB-CORE-L2-005
title: Si un operador es inevitable, invócalo con temp_override explícito y verifica el efecto
pack: CORE
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: []
applies_to: [bpy.ops, bpy.types.Context]
requires: [BKB-CORE-L1-001]
conflicts_with: []
superseded_by: ""
tags: [operators, context, headless]
verification: [V-GEO]
sources:
  - https://docs.blender.org/api/current/bpy.ops.html
  - https://docs.blender.org/api/current/bpy.types.Context.html
  - https://docs.blender.org/api/current/info_gotchas_operators.html
---

# Operadores solo con `temp_override` y verificación

## Norma
Usa la API de datos siempre que exista equivalente; si no existe, comprueba `poll()`, invoca dentro de
`bpy.context.temp_override(...)` declarando todos los miembros que el operador consulta, captura
`RuntimeError` y verifica el resultado leyendo la escena.

## Motivo
Llamar a un operador en el contexto equivocado lanza
`RuntimeError: Operator bpy.ops.action.clean.poll() failed, context is incorrect`. Los operadores
consultan el tipo de área activa, la selección y el objeto activo, y los overrides son argumentos con
nombre que coinciden con miembros de `bpy.context` — la documentación recomienda basarse en
`context.copy()`. `temp_override` restaura los miembros al salir y admite anidamiento. Y aunque el
operador devuelva `{'FINISHED'}`, si emite informes de error se lanza `RuntimeError`: el valor de
retorno no es prueba de éxito.

## Procedimiento
```python
import bpy

def run_op(op, *, ctx=None, exec_ctx='EXEC_DEFAULT', **kwargs):
    ctx = ctx or {}
    with bpy.context.temp_override(**ctx):
        if not op.poll():
            raise RuntimeError(f"poll failed for {op.idname()} with ctx keys {sorted(ctx)}")
        return op(exec_ctx, **kwargs)

obj = bpy.data.objects["BKB_Plate"]
view_layer = bpy.context.view_layer
result = run_op(
    bpy.ops.object.transform_apply,
    ctx={"object": obj, "active_object": obj, "selected_objects": [obj],
         "selected_editable_objects": [obj], "view_layer": view_layer},
    location=False, rotation=False, scale=True, isolate_users=True,
)
```

## Verificación
```python
from mathutils import Vector
assert result == {'FINISHED'}
assert (Vector(obj.scale) - Vector((1.0, 1.0, 1.0))).length < 1e-6, "scale not applied"
```
