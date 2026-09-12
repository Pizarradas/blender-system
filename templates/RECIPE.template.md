---
id: RCP-<PACK>-<NNN>
kind: recipe
title: <resultado concreto que produce la receta>
pack: <CORE|MOD|GEO|SHD|ANM>
level: <L2|L3|L4>
authority: <normative|guidance|experimental>
version_min: "4.5"
version_max: ""
verified_on: "YYYY-MM-DD"
verified_against: []
# inputs/outputs admiten dos formas:
#   larga:      - {name: obj, type: Object, constraint: "type == MESH"}
#   abreviada:  - "obj: Object (MESH)"
inputs: []
outputs: []
idempotent: true
destructive: false
cost: low
requires: []
tags: []
verification: []
sources: []
---

# <Título>

## Objetivo
<Qué produce, en una frase, en términos del resultado.>

## Criterio de aceptación
- <Condición medible 1>
- <Condición medible 2>

## Precondiciones
- <Estado de escena, modo, tipo de objeto, versión>

## Procedimiento
```python
import bpy

# 1. PROBE — lectura, sin mutación

# 2. ACT — mutación mínima, API de datos antes que operadores, idempotente

# 3. VERIFY — aserciones sobre el resultado
```

## Verificación
| Check | Referencia | Esperado |
|---|---|---|
| | V-XXX | |

## Fallos conocidos
| Síntoma | Causa | Remedio |
|---|---|---|

## Reversión
<Cómo deshacer si VERIFY falla.>
