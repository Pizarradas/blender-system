---
id: GOV-006
title: Taxonomía, IDs y front-matter
authority: normative
applies_to: all
verified_on: 2026-09-12
---

# Taxonomía

## 1. Códigos de pack

| Código | Pack | Directorio |
|---|---|---|
| `CORE` | Fundamentos: data-blocks, escena, contexto, transformaciones, colecciones | `packs/00-core/` |
| `MOD` | Modelado y topología | `packs/10-modeling/` |
| `GEO` | Geometry Nodes y procedural | `packs/20-geometry-nodes/` |
| `SHD` | Materiales, luces, cámara y render | `packs/30-shading-render/` |
| `ANM` | Animación, rigging y física | `packs/40-animation-rigging-physics/` |
| `GOV` | Gobernanza | `governance/` |

## 2. Niveles

Los niveles ordenan el conocimiento **de lo más básico a lo más complejo** y también controlan la
carga de contexto: un agente empieza por L1 del pack y baja solo si la tarea lo exige.

| Nivel | Fichero | Contenido | Criterio de entrada |
|---|---|---|---|
| **L1** | `L1-fundamentos.md` | Modelo mental mínimo, vocabulario, estructura de datos, los 5 errores que lo rompen todo | Siempre que se cargue el pack |
| **L2** | `L2-operativo.md` | Las tareas del 80 % de los casos, con procedimiento y verificación | La tarea es una operación habitual del dominio |
| **L3** | `L3-avanzado.md` | Casos con trampa, interacciones entre sistemas, precisión numérica, orden de evaluación | L2 no cubre el caso o hay conflicto entre subsistemas |
| **L4** | `L4-produccion.md` | Escala, rendimiento, pipeline, intercambio, automatización, headless | Hay volumen, repetición, pipeline o restricción de rendimiento |

## 3. Formato de IDs

```
Reglas:   BKB-<PACK>-<NIVEL>-<NNN>     → BKB-MOD-L2-007
Recetas:  RCP-<PACK>-<NNN>             → RCP-GEO-012
Pitfalls: PIT-<PACK>-<NNN>             → PIT-ANM-003
Gobern.:  GOV-<NNN>                    → GOV-003
Invar.:   INV-<NN>                     → INV-06
```

- `NNN` es secuencial dentro de su ámbito y **nunca se reutiliza ni se renumera**.
- Un ID retirado queda con `authority: deprecated` y `superseded_by`.
- Los IDs son la moneda de la trazabilidad: el REPORT los cita y un humano puede auditarlos.

## 4. Front-matter

### Regla

```yaml
---
id: BKB-MOD-L2-007
title: Bisel no destructivo sobre aristas marcadas
pack: MOD
level: L2
authority: normative        # normative | guidance | experimental | deprecated
version_min: "4.5"
version_max: ""             # vacío = sin límite superior conocido
verified_on: "2026-09-12"
verified_against: ["4.5.13", "5.2.1"]
applies_to: [mesh, modifier]
requires: [BKB-CORE-L1-002]
conflicts_with: []
superseded_by: ""
tags: [bevel, non-destructive, topology]
verification: [V-MOD, V-GEO]
sources:
  - https://docs.blender.org/manual/en/latest/...
---
```

### Receta

Igual, más:

```yaml
kind: recipe
inputs:  [{name: obj, type: Object, constraint: "type == MESH"}]
outputs: [{name: modifier, type: BevelModifier}]
idempotent: true
destructive: false
cost: low                   # low | medium | high | blocking
```

`inputs` y `outputs` admiten forma larga (objeto con `name` y `type`) o forma abreviada
(`"obj: Object (MESH)"`). Ambas validan; usa la larga cuando necesites `constraint` o `default`.

`verification:` solo acepta códigos `V-*` de `04-verificacion.md`. Las dependencias de invariantes o
de gobernanza van en `requires:` (`INV-06`, `GOV-005`), nunca en `verification:`.

Campos obligatorios en toda regla: `id`, `title`, `pack`, `level`, `authority`, `version_min`,
`verified_on`, `verification`. Si `authority: normative`, además `sources` no vacío (`INV-15`).

### Semántica exacta de los campos de verificación

| Campo | Significa |
|---|---|
| `verified_on` | Fecha de la última comprobación de la afirmación contra la documentación oficial. |
| `verified_against` | Versiones de Blender para las que la afirmación se ha comprobado. **Comprobación documental salvo que la regla diga explícitamente que se ejecutó.** |
| `verification` | Códigos `V-*` que el agente debe aplicar al usar la regla. No es prueba de nada: es la instrucción de cómo probarlo en caliente. |

No escribas `verified_against` sugiriendo una ejecución que no ha ocurrido. Si una regla se prueba en
una instalación real, añade en el cuerpo una línea `Probado en: <versión> (<fecha>)`.

## 5. Cuerpo canónico de una regla

Cuatro secciones, siempre en este orden y sin añadir más:

1. **Norma** — una frase imperativa. Qué hacer o qué no hacer.
2. **Motivo** — por qué, en términos del comportamiento real de Blender.
3. **Procedimiento** — código mínimo, en inglés para los identificadores.
4. **Verificación** — la aserción concreta que demuestra el cumplimiento.

Si una regla necesita cinco secciones, son dos reglas.

## 6. Estilo

- Imperativo, dirigido al agente. "Captura la referencia", no "se recomienda capturar la referencia".
- Sin repetir conocimiento general del modelo. Si un LLM competente ya lo sabe, sobra.
- Un bloque de código por punto, ejecutable tal cual, sin pseudocódigo.
- Prosa en español; identificadores, nodos, operadores y enums en inglés literal.
- Tablas para lo enumerable, prosa solo para lo que exige matiz.
