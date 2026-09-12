---
id: BKB-MOD-L2-002
title: Impón el orden del stack explícitamente tras crear los modificadores
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: [BKB-MOD-L2-001]
conflicts_with: []
superseded_by: ""
tags: [modificadores, stack, orden, bevel, solidify, mirror, subsurf, boolean]
verification: [V-MOD]
sources:
  - https://docs.blender.org/manual/en/latest/modeling/modifiers/introduction.html
  - https://docs.blender.org/api/current/bpy.types.ObjectModifiers.html
  - https://docs.blender.org/api/current/bpy.types.BevelModifier.html
  - https://docs.blender.org/api/current/bpy.types.SolidifyModifier.html
  - https://docs.blender.org/api/current/bpy.types.MirrorModifier.html
  - https://docs.blender.org/api/current/bpy.types.SubsurfModifier.html
---

# Orden del stack de modificadores

## Norma

Después de crear los modificadores, impón el orden con `obj.modifiers.move(from_index, to_index)` hasta
que la secuencia coincida con el orden declarado en el PLAN; para hard surface el orden verificado es
`MIRROR → ARRAY → BOOLEAN → BEVEL → WELD → SUBSURF → TRIANGULATE`.

## Motivo

El stack se evalúa del índice 0 hacia abajo y `obj.modifiers.new()` **siempre añade al final**, tal como
dice el manual ("New modifiers are always added at the bottom of the stack"). Por tanto el orden depende
del orden de creación, no de la intención, y basta reordenar una línea del script para cambiar el
resultado geométrico. Las dependencias no son arbitrarias: `BOOLEAN` degrada su solver cuando recibe las
caras casi coplanares que introduce un `BEVEL`, por lo que el bisel debe ir después; `SOLIDIFY` debe ir
antes de `BEVEL` para que el bisel afecte también al rim generado; `MIRROR` debe ir antes de `BOOLEAN`
para que el solver vea el objeto completo; `SUBSURF` por encima de un boolean multiplica el coste
alrededor de ×4 por nivel sin ningún beneficio; y `TRIANGULATE` en cualquier posición que no sea la
última destruye el edge flow de todo lo que venga después.

## Procedimiento

```python
import bpy

HARD_SURFACE = ["BKB_Mirror", "BKB_Array", "BKB_Boolean",
                "BKB_Bevel", "BKB_Weld", "BKB_Subsurf", "BKB_Triangulate"]


def bkb_enforce_order(obj, wanted_names):
    """Coloca los modificadores nombrados, en ese orden, al principio del stack.
    Ignora los nombres que no existen. Idempotente."""
    present = [n for n in wanted_names if obj.modifiers.get(n) is not None]
    for target, name in enumerate(present):
        current = next(i for i, m in enumerate(obj.modifiers) if m.name == name)
        if current != target:
            obj.modifiers.move(current, target)   # API de datos, no bpy.ops
    return [m.name for m in obj.modifiers]


order = bkb_enforce_order(obj, HARD_SURFACE)
```

## Verificación

```python
# 1. El orden relativo declarado se cumple sobre el stack real.
names = [m.name for m in obj.modifiers]
declared = [n for n in HARD_SURFACE if n in names]
positions = [names.index(n) for n in declared]
assert positions == sorted(positions), f"orden incorrecto: {names}"

# 2. Invariantes duros del dominio, comprobados por tipo y no por nombre.
types = [m.type for m in obj.modifiers]
if "BOOLEAN" in types and "BEVEL" in types:
    assert types.index("BOOLEAN") < types.index("BEVEL"), "BEVEL antes de BOOLEAN"
if "BOOLEAN" in types and "SUBSURF" in types:
    assert types.index("BOOLEAN") < types.index("SUBSURF"), "SUBSURF antes de BOOLEAN"
if "SOLIDIFY" in types and "BEVEL" in types:
    assert types.index("SOLIDIFY") < types.index("BEVEL"), "BEVEL antes de SOLIDIFY"
if "TRIANGULATE" in types:
    assert types.index("TRIANGULATE") == len(types) - 1, "TRIANGULATE no es el último"

# 3. Idempotencia: una segunda pasada no mueve nada.
assert bkb_enforce_order(obj, HARD_SURFACE) == names
```
