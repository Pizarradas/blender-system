# AGENTS.md — Pack CORE: fundamentos transversales

> Fichero de **routing**, no de contenido. El conocimiento está en `L1..L4`.

## Cuándo cargar este pack

**Siempre.** Cualquier tarea sobre una escena de Blender pasa por data-blocks, contexto, colecciones,
transformaciones y depsgraph. Los otros cuatro packs asumen lo que aquí se define.

## Cuándo NO cargarlo

Nunca se omite. Lo que sí se omite son sus niveles altos: si la tarea es "añade un Bevel", lee
`L1-fundamentos.md` de este pack y ve al pack `MOD`; no cargues `L3`/`L4` de CORE.

Contenido que **no** está aquí y no se debe buscar aquí:

| Buscas | Pack |
|---|---|
| Topología, `bmesh`, modificadores de mesh, UV | `MOD` |
| Nodos (Geometry Nodes / Shader), atributos, instancing procedural | `GEO`, `SHD` |
| Materiales, luces, cámara, motores, salida de render | `SHD` |
| Keyframes, actions y slots, armatures, constraints, drivers, física | `ANM` |

## Modelo mental en cinco líneas

1. Un `.blend` es una base de datos de **data-blocks** (`bpy.types.ID`) agrupados por tipo en `bpy.data`; se borran solos cuando nadie los referencia.
2. `bpy.context` es una vista dependiente de la interfaz y del modo; `bpy.data` es la verdad. Escribe contra `bpy.data`.
3. Un `Object` **no está en la escena** hasta que alguna `Collection` de esa escena lo enlaza; la visibilidad depende además del `ViewLayer`.
4. La transformación real de un objeto es `matrix_world`, resultado de `matrix_basis`, deltas, parenting y constraints — y **la calcula el depsgraph**, no tú.
5. Lo que lees justo después de escribir puede estar obsoleto: los datos evaluados viven en el depsgraph, no en `bpy.data`.

## Routing interno

| Si la tarea… | Lee |
|---|---|
| toca cualquier escena (siempre) | `L1-fundamentos.md` |
| crea/borra/renombra data-blocks, mueve objetos entre colecciones, coloca o parenta objetos, lee dimensiones | `L2-operativo.md` |
| lee geometría evaluada, depende del orden de evaluación, mezcla parenting con aplicar transformaciones, usa datos multiusuario, precisión numérica o unidades no estándar | `L3-avanzado.md` |
| corre headless, procesa muchos ficheros, enlaza librerías, exporta, mide coste o define namespaces de proyecto | `L4-produccion.md` |
| falló algo y no sabes por qué | `pitfalls.md` |

## Reglas duras del dominio

Las que un agente competente se salta por defecto:

1. **Nunca `bpy.ops` sin `temp_override` explícito** con `object`, `active_object` y `selected_objects` (`BKB-CORE-L2-005`).
2. **Todo objeto creado con `bpy.data.objects.new()` hay que enlazarlo a una colección** o no existe para la escena (`BKB-CORE-L1-003`).
3. **Tras escribir `location`/`rotation`/`scale`, `matrix_world` está obsoleta** hasta `view_layer.update()` (`BKB-CORE-L3-009`).
4. **Geometría con modificadores solo se lee del objeto evaluado**, y se libera con `to_mesh_clear()` (`BKB-CORE-L3-010`).
5. **Ninguna referencia a datos evaluados sobrevive** a un `update()`, un operador o un cambio de fichero (`BKB-CORE-L3-011`).
6. **El nombre que pides no es el nombre que obtienes**: guarda la referencia, no la cadena (`BKB-CORE-L1-002`).
7. **En 5.0+ las propiedades de `bpy.props` no se leen con sintaxis de diccionario** (`BKB-CORE-L4-014`).

## Reglas del pack (17)

`rules/` contiene: `BKB-CORE-L1-001..004` (datos vs contexto, referencias no nombres, enlazar a
colección, borrado seguro), `BKB-CORE-L2-005..008` y `L2-016` (temp_override, matrices, rotation_mode,
parenting, unidades), `BKB-CORE-L3-009..012` y `L3-017` (actualizar antes de leer, evaluado y
`to_mesh_clear`, referencias efímeras, introspección, datos multiusuario), `BKB-CORE-L4-013..015`
(headless, custom props vs `bpy.props` en 5.0, librerías y overrides).

## Recetas disponibles

| ID | Produce | Coste |
|---|---|---|
| `RCP-CORE-001` | Censo JSON completo de la escena para la fase PROBE | low |
| `RCP-CORE-002` | Objeto namespaced, idempotente, en su colección `BKB_` | low |
| `RCP-CORE-003` | Transformación aplicada a los datos sin operador ni romper hijos | medium |
| `RCP-CORE-004` | Conteos y bounding box de la geometría **evaluada** | low |
| `RCP-CORE-005` | Borrado seguro de todo lo creado por el agente, con snapshot | medium |
| `RCP-CORE-006` | Ejecución headless con código de salida y REPORT en JSON | low |
| `RCP-CORE-007` | Colección enlazada de una librería y su library override | medium |

## Datos consultables

| Fichero | Contenido |
|---|---|
| `data/core-operators-context.yaml` | Operadores CORE: contexto y modo requeridos, y su equivalente en API de datos |
| `data/id-collections.yaml` | Colecciones de `bpy.data`: tipo ID, firma de `new`/`remove`, notas de huérfanos |
| `data/version-deltas-core.yaml` | Diferencias 4.5 ↔ 5.x que afectan a este pack, con URL de la nota oficial |

## Verificación obligatoria de este dominio

De `governance/04-verificacion.md`: `census()` y `orphans()` antes y después (`INV-11`), restauración de
modo/activo/selección (`INV-12`), y `V-GEO` cuando se toquen transformaciones o se lea geometría.

## Dependencias con otros packs

CORE va **primero** y no depende de nadie. Todo pack posterior asume `BKB-CORE-L1-001..004`. Si una
regla de otro pack contradice una de CORE, gana CORE salvo que declare `conflicts_with` explícito.
