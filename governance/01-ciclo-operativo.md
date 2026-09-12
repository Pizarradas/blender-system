---
id: GOV-001
title: Ciclo operativo PLAN → PROBE → ACT → VERIFY → REPORT
authority: normative
applies_to: all
verified_on: 2026-09-12
---

# Ciclo operativo

Toda tarea sobre una escena de Blender recorre estas cinco fases. Saltarse PROBE o VERIFY es la causa
raíz de la mayoría de los fallos documentados en los `pitfalls.md` de los packs.

## PLAN

Antes de ejecutar nada, produce un plan explícito con:

- **Objetivo** en una frase, en términos del resultado, no de los clics.
- **Criterio de aceptación** medible. "El bisel queda bien" no vale. "Todas las aristas marcadas
  tienen 3 segmentos y no hay caras con área < 1e-6" sí vale.
- **Packs y reglas aplicables**, por ID.
- **Alcance de mutación**: qué data-blocks se van a crear, modificar o borrar.
- **Riesgo**: reversible / destructivo / irreversible. Si no es reversible, ver
  `05-limites-y-seguridad.md`.
- **Huecos de conocimiento** detectados.

## PROBE

Lectura sin efectos secundarios. Nunca se muta en esta fase.

```python
import bpy, json

probe = {
    "blender": tuple(bpy.app.version),
    "file": bpy.data.filepath or "<unsaved>",
    "engine": bpy.context.scene.render.engine,
    "unit_system": bpy.context.scene.unit_settings.system,
    "scale_length": bpy.context.scene.unit_settings.scale_length,
    "fps": bpy.context.scene.render.fps,
    "frame_range": (bpy.context.scene.frame_start, bpy.context.scene.frame_end),
    "objects": {o.name: o.type for o in bpy.context.scene.objects},
    "active": getattr(bpy.context.view_layer.objects.active, "name", None),
    "selected": [o.name for o in bpy.context.selected_objects],
    "mode": bpy.context.mode,
    "collections": [c.name for c in bpy.data.collections],
    "orphans": {
        "meshes": [m.name for m in bpy.data.meshes if m.users == 0],
        "materials": [m.name for m in bpy.data.materials if m.users == 0],
    },
}
print(json.dumps(probe, indent=2, default=str))
```

Reglas de PROBE:

1. Resuelve la versión y compárala con `data/version-matrix.yaml` (`GOV-002`).
2. Comprueba que los objetos que la tarea menciona **existen y son del tipo esperado**.
3. Registra el modo actual. Muchos operadores solo funcionan en un modo concreto.
4. Registra el estado inicial de las métricas que VERIFY va a comparar.

## ACT

- Una operación conceptual por paso. Nada de bloques de cincuenta líneas que mutan seis cosas.
- **Prefiere la API de datos a los operadores.** Los operadores dependen del contexto de la interfaz
  y fallan de formas difíciles de diagnosticar.
- Cuando el operador es inevitable, usa override de contexto explícito en lugar de confiar en la
  selección actual:
  ```python
  with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
      bpy.ops.object.modifier_apply(modifier=mod.name)
  ```
- Agrupa lo que deba ser atómico y ten claro el punto de rollback.
- Fija toda semilla aleatoria. Sin semilla no hay reproducibilidad.

## VERIFY

Aserciones sobre datos leídos de la escena después del cambio. La intención no es evidencia.

```python
def assert_that(cond, msg, ctx=None):
    if not cond:
        raise AssertionError(f"VERIFY failed: {msg}" + (f" | ctx={ctx}" if ctx else ""))
```

Catálogo de comprobaciones por dominio en `04-verificacion.md`. Mínimo exigible:

- El data-block esperado existe y tiene el tipo esperado.
- El contador que debía cambiar cambió en la dirección y magnitud esperadas.
- No se crearon huérfanos nuevos respecto al PROBE.
- El modo y la selección quedan como estaban al empezar, salvo que la tarea pidiera otra cosa.
- Si hay render implicado: el fichero de salida existe y su tamaño es > 0.

Si una aserción falla: **no sigas adelante ni intentes lo mismo otra vez**. Revierte, diagnostica y
replantea. Repetir la misma operación fallida es el antipatrón más caro de este repo.

## REPORT

Formato mínimo, siempre:

```
Versión Blender: 5.2.1  · Perfil: stable-lts
Reglas aplicadas: BKB-CORE-L1-003, BKB-MOD-L2-011
Recetas: RCP-MOD-004
Cambios: +1 Object "Wall.001", +2 Modifier (Bevel, Solidify), 0 borrados
Verificación: 6/6 aserciones OK
Desviaciones: ninguna
No verificado: ninguno
```

Declara siempre:

- **Desviaciones** de una norma y su motivo.
- **Afirmaciones no verificadas** (procedentes de la capa 6 de la jerarquía de autoridad).
- **Deuda**: lo que quedó a medias y qué haría falta para cerrarlo.
