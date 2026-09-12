---
id: BKB-MOD-L2-001
title: Crea modificadores con nombre prefijado BKB_ y patrón get-antes-de-new
pack: MOD
level: L2
authority: normative
version_min: "4.5"
version_max: ""
verified_on: "2026-09-12"
verified_against: ["4.5", "5.2"]
applies_to: ["MESH"]
requires: []
conflicts_with: []
superseded_by: ""
tags: [modificadores, idempotencia, namespacing]
verification: [V-MOD]
sources:
  - https://docs.blender.org/api/current/bpy.types.ObjectModifiers.html
  - https://docs.blender.org/api/current/bpy.types.Modifier.html
---

# Alta idempotente de modificadores

## Norma

Nombra todo modificador creado por un agente con el prefijo `BKB_` y obtenlo con
`obj.modifiers.get(name) or obj.modifiers.new(name=name, type=mtype)`, comprobando además que el `type`
del existente coincide con el esperado; guarda la referencia al modificador, nunca su nombre.

## Motivo

`ObjectModifiers.new(name, type)` no es idempotente: si ya existe un modificador con ese nombre, Blender
**renombra el nuevo** (`BKB_Bevel.001`). Dos ejecuciones del mismo script dejan dos modificadores, el
stack duplica coste, y una verificación del tipo "existe un modificador cuyo nombre empieza por
BKB_Bevel" pasa por accidente mientras el resultado geométrico es el doble del pedido. El prefijo `BKB_`
delimita qué es propiedad del agente y qué puso el usuario, de modo que la limpieza y la auditoría son
posibles sin destruir trabajo ajeno. Y el nombre no es identidad estable: el usuario puede renombrar y
cualquier operación que cree colisión lo cambia, así que la referencia al objeto Python es lo único
fiable dentro de una misma ejecución.

## Procedimiento

```python
import bpy

BKB_PREFIX = "BKB_"


def bkb_modifier(obj, name, mtype):
    """Devuelve el modificador `name` de tipo `mtype`, creándolo si falta. Idempotente."""
    assert name.startswith(BKB_PREFIX), f"nombre sin prefijo {BKB_PREFIX}: {name}"
    mod = obj.modifiers.get(name)
    if mod is None:
        mod = obj.modifiers.new(name=name, type=mtype)
        # new() puede renombrar ante colisión: comprobarlo de inmediato.
        if mod.name != name:
            obj.modifiers.remove(mod)
            raise RuntimeError(f"colisión de nombre al crear {name}: resultó {mod.name!r}")
    elif mod.type != mtype:
        raise RuntimeError(f"{name} ya existe con type={mod.type!r}, se esperaba {mtype!r}")
    return mod


def bkb_clear_owned(obj):
    """Elimina solo los modificadores del agente. No toca los del usuario."""
    for mod in [m for m in obj.modifiers if m.name.startswith(BKB_PREFIX)]:
        obj.modifiers.remove(mod)


bev = bkb_modifier(obj, "BKB_Bevel", "BEVEL")
bev.segments = 3
bev.offset_type = "WIDTH"
bev.width = 0.01
```

## Verificación

```python
# 1. Exactamente uno, y sin sufijos .001 generados por colisión.
owned = [m.name for m in obj.modifiers if m.name.startswith("BKB_Bevel")]
assert owned == ["BKB_Bevel"], f"modificadores duplicados o renombrados: {owned}"

# 2. Tipo correcto y referencia viva.
mod = obj.modifiers.get("BKB_Bevel")
assert mod is not None and mod.type == "BEVEL"

# 3. Idempotencia real: una segunda llamada no cambia el conteo del stack.
n_before = len(obj.modifiers)
bkb_modifier(obj, "BKB_Bevel", "BEVEL")
assert len(obj.modifiers) == n_before, "la segunda llamada creó un modificador nuevo"

# 4. Los modificadores del usuario siguen intactos.
assert len([m for m in obj.modifiers if not m.name.startswith("BKB_")]) == user_mods_before
```
