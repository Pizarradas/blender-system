# AGENTS.md — Pack GEO: Geometry Nodes y procedural

> Fichero de **routing**, no de contenido. El detalle está en `L1..L4`.
> Blender 5.2 LTS de referencia, 4.5 LTS como suelo de compatibilidad.

## Cuándo cargar este pack
- Construir, modificar o depurar un `GeometryNodeTree` por Python (`nodes.new`, `links.new`,
  `tree.interface`).
- Asignar un árbol a un modifier `NODES` o escribir sus parámetros desde el modifier.
- Scatter, instanciación, atributos por elemento (named o anónimos), fields y dominios.
- Simulation Zone, Repeat Zone, Foreach Geometry Element, bake de geometría.
- "Mi árbol no hace nada", `bl_idname` que falla, resultado no determinista.

## Cuándo NO cargarlo
- **Shader nodes / materiales**: es `ShaderNodeTree`, otro dominio. Aquí solo lo que el árbol de
  geometría toca (`Set Material`, `Material Index`).
- **Compositor**: `CompositorNodeTree`.
- **Modificadores clásicos** (`SUBSURF`, `ARRAY`, `BOOLEAN`) sin árbol de nodos: pack de
  modificadores; aquí solo su interacción con el stack (`L3` §7).
- **Malla editada por `bmesh`** o edición destructiva directa.
- **Render, escena o exportación** salvo el bake del propio modifier.

## Modelo mental en cinco líneas
1. Un árbol es un data-block (`bpy.data.node_groups`) independiente del objeto; el modifier `NODES`
   solo lo apunta.
2. El árbol **nunca** modifica `obj.data`: todo su efecto vive en la geometría evaluada del
   depsgraph.
3. Una geometría es un contenedor de componentes (mesh, pointcloud, curve, instances, volume,
   grease pencil); cada nodo ignora en silencio lo que no entiende.
4. Un dato es un **valor único** o un **field** (función por elemento); el dominio en que se evalúa
   lo impone el socket consumidor, no quien lo produce.
5. Los nodos se crean por `bl_idname` exacto: es el punto donde más se inventa API.

## Routing interno

| Si la tarea… | Lee |
|---|---|
| necesita el modelo de datos, fields, dominios o componentes | `L1-fundamentos.md` |
| construye un árbol, lo enlaza, lo asigna a un modifier, escribe parámetros o atributos | `L2-operativo.md` |
| usa zonas, instanciación a escala, determinismo, anónimos, stack de modificadores o materiales | `L3-avanzado.md` |
| es headless, por lotes, bake, rendimiento, pipeline o aplicar el modifier | `L4-produccion.md` |
| falló algo y no sabes por qué | `pitfalls.md` |
| tiene un procedimiento repetible ya resuelto | `recipes/` |

## Reglas duras del dominio
1. **Nunca escribas un `bl_idname` de memoria.** Compruébalo contra `data/nodes-catalog.yaml` y
   `hasattr(bpy.types, idname)` antes de crear (`BKB-GEO-L1-001`).
2. **Verifica sobre el objeto evaluado**, nunca sobre `obj.data`, y libera con `to_mesh_clear()`.
3. **Parámetros del modifier por `identifier`** (`Socket_2`), con rama 4.5 / 5.2
   (`BKB-GEO-L2-006`).
4. **Fija `data_type` y `domain` antes de enlazar**: cambiarlos después descarta los links
   (`BKB-GEO-L2-007`).
5. **No realices instancias** sin justificación escrita; estima el coste antes
   (`BKB-GEO-L3-009`).
6. **Semilla explícita y versión registrada**: `Seed` es un socket, y los valores de `Random Value`
   cambiaron en 5.0 (`BKB-GEO-L3-011`).
7. **Datos API antes que `bpy.ops`** (`INV-02`). En modo `advisory`, el agente entrega scripts y
   comprobaciones sin afirmar que los ejecutó. En modo `connected`, ejecuta mediante un transporte
   registrado y solo afirma resultados presentes en un `BKB_REPORT` válido.

## Recetas disponibles
| ID | Produce | Coste |
|---|---|---|
| `RCP-GEO-001` | Node group mínimo pass-through + modifier idempotente | bajo |
| `RCP-GEO-002` | Scatter determinista con instancias sobre una malla | medio |
| `RCP-GEO-003` | Parámetros expuestos y escritos con rama 4.5 / 5.2 | bajo |
| `RCP-GEO-004` | Named attribute escrito y verificado en el evaluado | bajo |
| `RCP-GEO-005` | Repeat Zone construida por Python | medio |
| `RCP-GEO-006` | Simulation Zone recorrida en headless | alto |
| `RCP-GEO-007` | Diagnóstico completo de un árbol existente | bajo |

## Datos consultables
| Fichero | Contenido |
|---|---|
| `data/nodes-catalog.yaml` | `bl_idname` verificados con sockets, propiedades y URL de docs; registro completo GN/FN de 4.5 y 5.2; renombrados en 5.x; lista `non_existent_do_not_use` |
| `data/enums-and-sockets.yaml` | Valores de enum (tipos, dominios, tipos de socket, componentes), firmas del API de interface y patrones de escritura del modifier por versión |
| `data/builtin-attributes.yaml` | Atributos built-in, nombres reservados, convención de prefijo, reglas de colisión, tabla de interpolación entre dominios |
| `data/cost-thresholds.yaml` | `GOV-005` traducido al dominio: umbrales, nodos caros, alternativas baratas |

## Verificación obligatoria de este dominio
- **V-NODE** — el árbol es `GeometryNodeTree`, todos los links `is_valid`, ningún `NodeUndefined`,
  un único `NodeGroupOutput` activo.
- **V-MOD** — existe un modifier `NODES` con `node_group` asignado y `node_warnings` vacío tras
  `obj.update_tag()` + `view_layer.update()`.
- **V-GEO** — conteos sobre el objeto **evaluado** (`evaluated_get` → `to_mesh` → `to_mesh_clear`),
  con el resultado esperado y por debajo de los umbrales.
- **V-PERF** — si hay instanciación, subdivisión o zonas, estimación de coste declarada antes de
  ejecutar (`GOV-005`).
- **V-MAT** — si el árbol asigna materiales, comprobación en los slots del objeto evaluado.
- **V-ANIM** — si hay simulación, rango de frames recorrido explícitamente frame a frame.

## Dependencias con otros packs
- **Antes**: pack de fundamentos de `bpy` (data-blocks, depsgraph, contexto) si el agente no domina
  la distinción original / evaluado.
- **Después**: pack de shading para leer con el nodo `Attribute` los atributos que este árbol
  escribe; pack de render/export para materializar el resultado.
- **Coordinación**: pack de modificadores para el orden del stack (`L3` §7) y para
  `modifier_apply`, que es destructivo y exige snapshot.
