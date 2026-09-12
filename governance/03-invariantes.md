---
id: GOV-003
title: Invariantes del repositorio
authority: normative
applies_to: all
verified_on: 2026-09-12
---

# Invariantes

Reglas duras. Solo las puede saltar una instrucción explícita del usuario (jerarquía §1), y siempre
con desviación registrada.

## INV-01 · Versión antes de acción
Ninguna mutación antes de resolver `bpy.app.version` y el perfil de versión. Ver `GOV-002`.

## INV-02 · API de datos sobre operadores
Orden de preferencia para mutar la escena:

1. API de datos: `bpy.data.*`, `obj.modifiers.new()`, `mesh.from_pydata()`, `nodes.new()`.
2. `bmesh` para topología no trivial.
3. `bpy.ops` con `bpy.context.temp_override(...)` explícito.
4. `bpy.ops` confiando en el contexto ambiente → **prohibido**.

Motivo: los operadores dependen del área de la interfaz, del modo y de la selección. En ejecución
headless o desde un servidor MCP esas garantías no existen.

## INV-03 · Inspeccionar antes de mutar
Nada de `bpy.data.objects["Cube"]` sin haber comprobado existencia y tipo. Patrón obligatorio:

```python
obj = bpy.data.objects.get(name)
if obj is None or obj.type != "MESH":
    raise LookupError(f"expected MESH named {name!r}, got {obj and obj.type}")
```

## INV-04 · Identidad por referencia, no por nombre
Blender renombra con sufijos `.001` en silencio. Captura la referencia al crear y opera sobre ella.
Nunca reconstruyas el nombre por concatenación asumiendo el sufijo.

## INV-05 · Una mutación, una verificación
Cada paso de ACT lleva su aserción en VERIFY. Las verificaciones se acumulan; no se sustituyen por
una comprobación global al final.

## INV-06 · Reversibilidad
Antes de una operación destructiva (aplicar modificador, borrar data-blocks, `mesh.delete`, join,
decimate, bake destructivo, sobrescritura de fichero):

- guarda una copia (`bpy.ops.wm.save_as_mainfile(filepath=..., copy=True)`) **o**
- duplica el data-block afectado y trabaja sobre el duplicado **o**
- obtén confirmación explícita del usuario.

`bpy.ops.ed.undo()` no es un mecanismo de seguridad fiable en ejecución por script.

## INV-07 · Unidades y escala explícitas
Lee `scene.unit_settings.system` y `scale_length` en el PROBE. Toda dimensión que entregues va con
unidad. Nunca cambies el sistema de unidades de una escena existente sin pedirlo: rompe la
interpretación de todo el proyecto.

## INV-08 · Determinismo
Semillas explícitas en todo lo aleatorio (`Random Value` de Geometry Nodes, particle systems,
`random.seed`). Sin dependencia del orden de selección, del orden de iteración de un `dict` ni del
objeto activo heredado.

## INV-09 · Idempotencia
Reejecutar una receta no debe duplicar objetos, modificadores, materiales ni nodos. Patrón:

```python
mod = obj.modifiers.get("BKB_Bevel") or obj.modifiers.new("BKB_Bevel", "BEVEL")
```

Si la idempotencia es imposible, la receta declara `idempotent: false` y el agente lo avisa antes de
ejecutar.

## INV-10 · Namespacing de lo creado
Todo data-block creado por el agente lleva prefijo declarado en el PLAN (por defecto `BKB_`). Permite
localizar, auditar y limpiar lo generado sin tocar el trabajo del usuario.

## INV-11 · Higiene de data-blocks
Al terminar: ningún huérfano nuevo, ningún objeto temporal, ningún mesh de trabajo abandonado.
Compara contra el censo de huérfanos del PROBE.

## INV-12 · Restauración de contexto
El modo, el objeto activo y la selección vuelven a su estado inicial, salvo que la tarea pidiera
dejarlos de otra forma. Un agente que deja la escena en Edit Mode rompe la siguiente operación.

## INV-13 · Trazabilidad
Todo lo que se ejecuta se puede reconstruir desde el REPORT: IDs de regla y receta, parámetros,
versión. Un cambio sin traza es un cambio que nadie podrá deshacer.

## INV-14 · Límites de recursos declarados
Antes de una operación que pueda explotar en coste (subdivisión, remesh, instancing masivo,
simulación, render de secuencia), estima y declara: recuento de elementos resultante, memoria y
tiempo aproximados. Ver `05-limites-y-seguridad.md` para los umbrales.

## INV-15 · Sin fuente, sin norma
Una regla `normative` sin `sources:` y `verified_on:` no es válida y `tools/validate.py` la rechaza.
